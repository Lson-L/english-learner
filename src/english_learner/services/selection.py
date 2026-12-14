"""阅读页选区识别：纯 Python，不依赖 PySide6，可直接单测。

职责只有三件事：
1. `normalize_phrase()`：把短语规范成查词缓存键（小写、压缩空白）；
2. `classify_selection()`：判断用户选中的文本是单词 / 短语 / 整句；
3. `sentence_digest()`：给句子解析缓存算稳定的 sha1。

判定顺序是**先句子、再单词、最后短语**：长句里可能包含逗号、从句，
先按单词规则判断会把整句误判成“非法选区”。所有规则都只做本地判断，
不调用 AI，也不依赖界面。
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

# 允许的单词形态：字母开头，可含内部连字符或撇号（well-known、don't）。
_WORD_RE = re.compile(r"^[A-Za-z][A-Za-z'\-]*$")
_TOKEN_RE = _WORD_RE
# 选区首尾需要剥掉的引号 / 标点；保留句子内部的逗号与连字符。
_STRIP_CHARS = "\"'“”‘’()[]{}<>.,;:!?…—–-"
_SENTENCE_ENDINGS = ".?!"
_CJK_RANGE = ("一", "鿿")

# 短语最多几个词、选区最长多少字符；放在模块级便于以后调整。
MAX_PHRASE_WORDS = 6
MAX_SELECTION_CHARS = 400
# 句子至少几个词：与服务层 `SentenceService` 的校验保持一致，
# 避免 2 个词的“Make it.”弹出「解析句子」后必然失败。
MIN_SENTENCE_WORDS = 3


@dataclass(frozen=True)
class Selection:
    """一次合法的选区。

    `kind`：word / phrase / sentence；
    `text`：去掉首尾引号与标点、压缩空白后的文本（保留原文大小写，给 prompt 与展示）；
    `raw`：界面传进来的原文（Qt 的段落分隔符已在 ArticleView 换成空格）。
    """

    kind: str
    text: str
    raw: str


def _has_cjk(text: str) -> bool:
    return any(_CJK_RANGE[0] <= char <= _CJK_RANGE[1] for char in text)


def _has_digit(text: str) -> bool:
    return any(char.isdigit() for char in text)


def _has_bracket(text: str) -> bool:
    return any(char in "()[]{}<>" for char in text)


def normalize_phrase(raw: str) -> str:
    """短语 → 查词缓存键：压缩空白、去掉首尾引号 / 标点、转小写。"""
    value = " ".join((raw or "").split())
    return value.strip(_STRIP_CHARS).strip().lower()


def classify_selection(
    raw: str,
    *,
    max_phrase_words: int = MAX_PHRASE_WORDS,
    max_chars: int = MAX_SELECTION_CHARS,
) -> Selection | None:
    """把选区分类成 word / phrase / sentence；不合法返回 None。

    不合法包括：空选区、含中文 / 数字 / 括号、超长、以及既不是完整句子、
    也不是 2~6 个英文词的文本（例如单个标点、混合符号）。
    """
    body = " ".join((raw or "").replace(" ", " ").split())
    if not body or len(body) > max_chars:
        return None
    if _has_cjk(body) or _has_digit(body) or _has_bracket(body):
        return None

    text = body.strip(_STRIP_CHARS).strip()
    if not text:
        return None
    tokens = text.split()

    # 1. 整句：达到 7 个词，或以 .?! 结尾且至少 3 个词。
    ends_sentence = body.endswith(tuple(_SENTENCE_ENDINGS))
    if len(tokens) >= 7 or (ends_sentence and len(tokens) >= MIN_SENTENCE_WORDS):
        if any(char.isalpha() for char in text):
            return Selection(kind="sentence", text=text, raw=raw)

    # 2. 单词：单个英文 token，不显示工具条，由双击查词处理。
    if len(tokens) == 1:
        if _TOKEN_RE.match(tokens[0]):
            return Selection(kind="word", text=tokens[0], raw=raw)
        return None

    # 3. 短语：2~6 个英文 token，每个 token 只含字母 / 撇号 / 连字符。
    if 2 <= len(tokens) <= max_phrase_words and all(_TOKEN_RE.match(token) for token in tokens):
        return Selection(kind="phrase", text=text, raw=raw)
    return None


def sentence_digest(sentence: str) -> str:
    """规范化句子的 sha1，用作 `sentence_notes` 的缓存键。

    只压缩空白、不做大小写折叠：句首大写属于原句信息，保留更直观。
    """
    normalized = " ".join((sentence or "").split())
    return hashlib.sha1(normalized.encode("utf-8")).hexdigest()
