"""选区识别纯函数测试（PG2）：单词 / 短语 / 整句 / 非法选区。"""

from __future__ import annotations

import pytest

from english_learner.services.selection import (
    MAX_SELECTION_CHARS,
    classify_selection,
    normalize_phrase,
    sentence_digest,
)


def test_normalize_phrase_lowercases_and_compresses_spaces() -> None:
    assert normalize_phrase("  Give   Up. ") == "give up"
    assert normalize_phrase('"In Terms of"') == "in terms of"
    assert normalize_phrase("") == ""


@pytest.mark.parametrize(
    ("raw", "kind"),
    [
        ("resilient", "word"),
        ("don't", "word"),
        ("well-known", "word"),
        ("Hello.", "word"),
        ("give up", "phrase"),
        ("in terms of", "phrase"),
        ("be subject to", "phrase"),
        ("New York City", "phrase"),
        ("a b c d e f", "phrase"),
        ("a b c d e f g", "sentence"),
        ("Small habits are powerful. They add up.", "sentence"),
        ("Make it simple.", "sentence"),
        # 2 个词不够句子下限，按短语处理，不会再出现「解析句子」后必然失败。
        ("Make it.", "phrase"),
    ],
)
def test_classify_selection_kinds(raw: str, kind: str) -> None:
    selection = classify_selection(raw)
    assert selection is not None
    assert selection.kind == kind
    assert selection.raw == raw


def test_classify_selection_keeps_original_case_but_cleans_edges() -> None:
    selection = classify_selection('  "Give   Up."  ')
    assert selection is not None
    assert selection.kind == "phrase"
    assert selection.text == "Give   Up" or selection.text == "Give Up"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "123",
        "give up 2",
        "这是一个短语",
        "give (up)",
        "give, up",
        "!!!",
        "a" * (MAX_SELECTION_CHARS + 1),
    ],
)
def test_classify_selection_rejects_invalid(raw: str) -> None:
    assert classify_selection(raw) is None


def test_classify_selection_handles_paragraph_separator() -> None:
    """QTextCursor 用 U+2029 表示段落分隔，ArticleView 会换成空格。"""
    selection = classify_selection("give up")
    assert selection is not None
    assert selection.kind == "phrase"


def test_classify_selection_respects_custom_limits() -> None:
    assert classify_selection("a b c d", max_phrase_words=3) is None
    assert classify_selection("a b c", max_phrase_words=3) is not None


def test_sentence_digest_is_stable_and_whitespace_insensitive() -> None:
    first = sentence_digest("Small habits are   powerful.")
    second = sentence_digest("  Small habits are powerful.  ")
    third = sentence_digest("Small habits are powerful!")

    assert first == second
    assert first != third
    assert len(first) == 40
