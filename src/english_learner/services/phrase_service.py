"""短语查询与缓存（不依赖 PySide6）。

与 `DictionaryService.lookup()` 的关系：
- 共用 `words` 表与 `LookupResult`，用 `kind='phrase'` 区分单词与短语；
- 缓存键是 `normalize_phrase()`（小写、压缩空白），不做词形还原；
- 命中旧版缓存时只自动重查“还没加入生词本”的词条；已入本的短语保留
  用户可能改过的释义，由卡片提供「按本句重查」；
- **不写 `word_forms`**：词形缓存只服务单个单词。

所有 AI / 网络异常统一抛 `AIError`（中文 message + hint），由阅读页的
`TaskSlot` 失败回调展示。
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from ..models.entities import Word, normalize_cefr_level, now_iso, plain_sense_text, today_str
from ..storage.repositories import WordRepo
from .ai_client import AIError
from .ai_protocol import TextCompleter
from .dictionary_service import LookupResult
from .json_utils import JsonParseError, as_text, parse_json_object
from .learner_memory import LearnerMemory, load_memory
from .phonetic_style import to_american
from .prompts import (
    MEMORY_TASK_PHRASE,
    PHRASE_TYPES,
    PROMPT_VERSION,
    build_learner_memory_block,
    build_phrase_messages,
)
from .selection import normalize_phrase

logger = logging.getLogger(__name__)

# 短语释义结构版本：1 = 首版（类型 + 语境义 + 结构 / 用法 / 易混）；
# 2 = 音标口径改为美式（/oʊ/ /ɛ/ /ɝ/ /ɚ/，不用英式 /əʊ/ /e/ 与长音符）。
# 以后改 prompt 契约时递增，旧缓存按需重查。
PHRASE_DEFINITION_VERSION = 2

# 统一输出额度上限：只是上限，不生成不计费；给 thinking 模型留足推理余量。
PHRASE_MAX_TOKENS = 15000
_MAX_CONFUSABLES = 3


def _context_mismatch(cached_sentence: str, current_sentence: str) -> bool:
    """缓存释义是否来自另一句上下文（归一化后的精确比较）。"""
    cached = " ".join((cached_sentence or "").split()).lower()
    current = " ".join((current_sentence or "").split()).lower()
    return bool(cached and current and cached != current)


def _phrase_type(value: object) -> str:
    text = as_text(value).strip().lower()
    return text if text in PHRASE_TYPES else "collocation"


def _confusables(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    items = [as_text(item) for item in value]
    return [item for item in items if item][:_MAX_CONFUSABLES]


class PhraseService:
    """短语查询：缓存优先，未命中才调用 AI。同步阻塞，必须放在 TaskWorker 里。"""

    def __init__(
        self,
        client: TextCompleter,
        word_repo: WordRepo,
        *,
        memory_provider: Callable[[], LearnerMemory] | None = None,
        today: Callable[[], str] = today_str,
    ) -> None:
        self._client = client
        self._words = word_repo
        self._memory_provider = memory_provider
        self._today = today

    def lookup(
        self,
        raw_phrase: str,
        sentence: str = "",
        article_id: int | None = None,
        level: str = "B1",
        *,
        refresh: bool = False,
    ) -> LookupResult:
        """查询短语；`refresh=True` 跳过缓存，按当前句子重新请求 AI。"""
        key = normalize_phrase(raw_phrase)
        if not key or len(key.split()) < 2:
            raise AIError(
                "请选择一个英文短语",
                "拖选 2~6 个英文单词，或直接选中一个完整句子后再试。",
            )

        stale_cached: Word | None = None
        if not refresh:
            cached = self._words.get_by_lemma(key)
            if cached is not None and cached.is_phrase:
                stale = cached.definition_version < PHRASE_DEFINITION_VERSION
                # 只自动刷新“查词缓存”；已加入生词本的短语保留用户改过的释义。
                if stale and not cached.in_vocabulary:
                    stale_cached = cached
                    logger.info("短语缓存为旧版，重新查询：%s", cached.lemma)
                else:
                    logger.info("短语命中缓存：%s", key)
                    return LookupResult(
                        word=cached,
                        cached=True,
                        context_mismatch=_context_mismatch(cached.context_sentence, sentence),
                        definition_stale=stale,
                    )

        try:
            word = self._request_definition(
                raw_phrase,
                sentence,
                level,
                article_id=article_id,
                key=key,
            )
        except AIError:
            if stale_cached is None:
                raise
            logger.info("旧版短语缓存重查失败，回退原释义：%s", stale_cached.lemma)
            return LookupResult(
                word=stale_cached,
                cached=True,
                context_mismatch=_context_mismatch(stale_cached.context_sentence, sentence),
                definition_stale=True,
            )

        stored = self._words.upsert(word)
        logger.info("短语查询完成：%s", stored.lemma)
        return LookupResult(word=stored, cached=False)

    # ------------------------------------------------------------------ AI
    def _request_definition(
        self,
        raw_phrase: str,
        sentence: str,
        level: str,
        *,
        article_id: int | None,
        key: str,
    ) -> Word:
        memory = load_memory(self._memory_provider)
        messages = build_phrase_messages(
            raw_phrase.strip(),
            sentence.strip(),
            level,
            learner_memory=build_learner_memory_block(memory, MEMORY_TASK_PHRASE),
        )
        logger.info("短语查询调用 AI prompt=%s phrase=%s", PROMPT_VERSION, key)
        text = self._client.complete_json(
            messages,
            temperature=0.3,
            max_tokens=PHRASE_MAX_TOKENS,
            task="短语查询",
        )
        try:
            data = parse_json_object(text)
        except JsonParseError as exc:
            logger.warning("短语查询 JSON 解析失败：%s", exc)
            raise AIError(
                "短语查询结果无法解析",
                "模型可能没有按 JSON 格式返回，可以重试或换一个模型。",
            ) from exc

        meaning_cn = plain_sense_text(as_text(data.get("meaning_cn")))
        if not meaning_cn:
            raise AIError(
                "短语查询结果缺少释义",
                "AI 没有返回 meaning_cn，请重试或换一个模型。",
            )

        # 展示形态保留原文大小写；缓存键始终是小写规范形。
        display_form = " ".join(raw_phrase.split()).strip() or as_text(data.get("phrase")) or key
        extra = {
            "type": _phrase_type(data.get("type")),
            "base_form": as_text(data.get("base_form")) or key,
            "structure": as_text(data.get("structure")),
            "usage": as_text(data.get("usage")),
            "confusables": _confusables(data.get("confusables")),
        }
        timestamp = now_iso()
        return Word(
            lemma=key,
            display_form=display_form,
            phonetic=to_american(as_text(data.get("phonetic"))),
            pos="phrase",
            meaning_cn=meaning_cn,
            # m9-2a 起短语义项也不再存英文释义。
            example_en=as_text(data.get("example_en")),
            example_cn=as_text(data.get("example_cn")),
            cefr_band=normalize_cefr_level(data.get("cefr_band")),
            definition_version=PHRASE_DEFINITION_VERSION,
            kind="phrase",
            extra=extra,
            context_sentence=sentence.strip()[:500],
            article_id=article_id,
            status="new",
            due_date=self._today(),
            created_at=timestamp,
            updated_at=timestamp,
        )
