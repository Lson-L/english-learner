"""句子解析与缓存（不依赖 PySide6）。

与短语查询的区别：
- 句子解析只做阅读页里的**按需笔记**，不进生词本、不进 SRS、不参与统计；
- 缓存键是 `(article_id, sha1(规范化句子))`，同一句第二次打开直接命中；
- 换文章时 `sentence_notes` 随 `article_id` 级联删除，旧解析不会残留。

超时：默认 90s。大于 `AIClient` 的 30s 自动重试阈值，超时后不会再自动
重发一次，避免同一句被计费两次；关闭窗口最多等这一个请求结束。

错误统一抛 `AIError`（中文 message + hint），由阅读页的 `TaskSlot`
失败回调展示。
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from ..models.entities import SentenceNote, now_iso
from ..storage.repositories import SentenceNoteRepo
from .ai_client import AIError
from .ai_protocol import TextCompleter
from .json_utils import JsonParseError, as_text, parse_json_object
from .learner_memory import LearnerMemory, load_memory
from .prompts import (
    MEMORY_TASK_SENTENCE,
    PROMPT_VERSION,
    build_learner_memory_block,
    build_sentence_messages,
)
from .selection import MAX_SELECTION_CHARS, MIN_SENTENCE_WORDS, sentence_digest

logger = logging.getLogger(__name__)

# 句子解析结构版本：1 = 首版（主干 + 成分 + 语法点 + 两种翻译 + 可模仿句型）。
# 以后改 prompt 契约时递增，旧缓存会在下次打开时按需重解析。
SENTENCE_ANALYSIS_VERSION = 1

# 输出额度上限：只是上限，不生成不计费；给 thinking 模型留足推理余量。
SENTENCE_MAX_TOKENS = 15000

# 句子解析比查词更慢：90s 大于自动重试阈值（30s），避免超时后二次计费。
SENTENCE_TIMEOUT_SECONDS = 90

_MAX_CHUNKS = 6
_MAX_GRAMMAR_POINTS = 3


def _has_cjk(text: str) -> bool:
    return any("一" <= char <= "鿿" for char in text)


def _normalize_sentence(sentence: str) -> str:
    """压缩空白并做本地长度 / 内容校验；不合法直接抛 AIError。"""
    normalized = " ".join((sentence or "").split())
    if not normalized:
        raise AIError(
            "请先选择一个英文句子",
            "拖选一个完整的英文句子后再试。",
        )
    if _has_cjk(normalized):
        raise AIError(
            "句子解析只支持英文",
            "请选择英文句子；中文内容不需要语法解析。",
        )
    if not any(char.isalpha() for char in normalized):
        raise AIError(
            "选中的内容不是英文句子",
            "请拖选一个英文句子后再试。",
        )
    if len(normalized) > MAX_SELECTION_CHARS:
        raise AIError(
            "选中的句子太长",
            f"一次最多解析 {MAX_SELECTION_CHARS} 个字符，请缩短选区后再试。",
        )
    if len(normalized.split()) < MIN_SENTENCE_WORDS:
        raise AIError(
            "选中的内容太短",
            f"请拖选至少 {MIN_SENTENCE_WORDS} 个英文单词的完整句子。",
        )
    return normalized


def _chunks(value: object) -> list[dict[str, str]]:
    """成分切分：只保留带 text + role 的条目，最多 6 段。"""
    if not isinstance(value, list):
        return []
    items: list[dict[str, str]] = []
    for raw in value[:_MAX_CHUNKS]:
        if not isinstance(raw, dict):
            continue
        text = as_text(raw.get("text"))
        role = as_text(raw.get("role"))
        if text and role:
            items.append({"text": text, "role": role})
    return items


def _grammar_points(value: object) -> list[dict[str, str]]:
    """语法点：name + explanation 必填，pattern / example 可空，最多 3 条。"""
    if not isinstance(value, list):
        return []
    items: list[dict[str, str]] = []
    for raw in value[:_MAX_GRAMMAR_POINTS]:
        if not isinstance(raw, dict):
            continue
        name = as_text(raw.get("name"))
        explanation = as_text(raw.get("explanation"))
        if not name or not explanation:
            continue
        items.append(
            {
                "name": name,
                "explanation": explanation,
                "pattern": as_text(raw.get("pattern")),
                "example": as_text(raw.get("example")),
            }
        )
    return items


def normalize_takeaway(value: object) -> str:
    """剥掉模型 / 旧缓存可能自带的「可模仿句型：」前缀。

    新数据在落库前就会清洗；旧缓存（`version=1` 且当时示例带前缀）在读取 /
    渲染时也走同一函数，避免“可模仿句型：可模仿句型：…”重复，
    同时不需要升版本触发一次重解析。
    """
    text = as_text(value)
    for prefix in ("可模仿句型：", "可模仿句型:", "可模仿句型"):
        if text.startswith(prefix):
            return text[len(prefix) :].strip()
    return text


def _clean_analysis(data: dict) -> dict:
    """校验并裁剪 AI 返回的句子解析；缺关键字段直接失败重试。"""
    main_clause = as_text(data.get("main_clause"))
    if not main_clause:
        raise AIError(
            "句子解析结果缺少主干",
            "AI 没有返回 main_clause，可以重试或换一个模型。",
        )

    chunks = _chunks(data.get("chunks"))
    if not chunks:
        raise AIError(
            "句子解析结果缺少成分切分",
            "AI 没有返回有效的 chunks，可以重试或换一个模型。",
        )

    literal = as_text(data.get("literal_translation"))
    natural = as_text(data.get("natural_translation"))
    if not literal or not natural:
        raise AIError(
            "句子解析结果缺少翻译",
            "AI 没有返回完整的直译与自然翻译，请重试或换一个模型。",
        )

    return {
        "main_clause": main_clause,
        "chunks": chunks,
        "grammar_points": _grammar_points(data.get("grammar_points")),
        "literal_translation": literal,
        "natural_translation": natural,
        "takeaway": normalize_takeaway(data.get("takeaway")),
    }


class SentenceService:
    """句子解析：缓存优先，未命中才调用 AI。同步阻塞，必须放在 TaskWorker 里。"""

    def __init__(
        self,
        client: TextCompleter,
        repo: SentenceNoteRepo,
        *,
        memory_provider: Callable[[], LearnerMemory] | None = None,
    ) -> None:
        self._client = client
        self._repo = repo
        self._memory_provider = memory_provider

    def explain(
        self,
        article_id: int | None,
        sentence: str,
        context: str = "",
        level: str = "B1",
        *,
        force: bool = False,
    ) -> SentenceNote:
        """解析句子；命中同版本缓存时 0 token，`force=True` 强制重解析。"""
        normalized = _normalize_sentence(sentence)
        digest = sentence_digest(normalized)

        cached = None if force else self._repo.get(article_id, digest)
        if cached is not None and cached.version >= SENTENCE_ANALYSIS_VERSION:
            logger.info("句子解析命中缓存：article=%s hash=%s", article_id, digest)
            return cached

        # 重解析时保留“这条笔记何时建立”，只更新内容与版本。
        created_at = cached.created_at if cached is not None and cached.created_at else now_iso()
        analysis = self._request_analysis(normalized, context, level)
        note = SentenceNote(
            sentence=normalized,
            analysis=analysis,
            article_id=article_id,
            sentence_hash=digest,
            version=SENTENCE_ANALYSIS_VERSION,
            created_at=created_at,
        )
        stored = self._repo.upsert(note)
        logger.info("句子解析完成：article=%s hash=%s", article_id, digest)
        return stored

    # ------------------------------------------------------------------ AI
    def _request_analysis(self, sentence: str, context: str, level: str) -> dict:
        memory = load_memory(self._memory_provider)
        messages = build_sentence_messages(
            sentence,
            context,
            level,
            learner_memory=build_learner_memory_block(memory, MEMORY_TASK_SENTENCE),
        )
        logger.info(
            "句子解析调用 AI prompt=%s hash=%s",
            PROMPT_VERSION,
            sentence_digest(sentence),
        )
        text = self._client.complete_json(
            messages,
            temperature=0.2,
            max_tokens=SENTENCE_MAX_TOKENS,
            timeout=SENTENCE_TIMEOUT_SECONDS,
            task="句子解析",
        )
        try:
            data = parse_json_object(text)
        except JsonParseError as exc:
            logger.warning("句子解析 JSON 解析失败：%s", exc)
            raise AIError(
                "句子解析结果无法解析",
                "模型可能没有按 JSON 格式返回，可以重试或换一个模型。",
            ) from exc
        return _clean_analysis(data)
