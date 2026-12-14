"""短语解析卡渲染测试（PG3，offscreen）。"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from english_learner.gui.widgets.explanation_panel import (  # noqa: E402
    PHRASE_TYPE_LABELS,
    ExplanationPanel,
)
from english_learner.models.entities import SentenceNote, Word, now_iso  # noqa: E402

_APP: QApplication | None = None


def get_app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def make_phrase(**overrides) -> Word:
    values = {
        "lemma": "give up",
        "display_form": "give up",
        "phonetic": "/ɡɪv ʌp/",
        "pos": "phrase",
        "meaning_cn": "1. 放弃（本句义） 2. 让出",
        "meaning_en": "to stop trying",
        "example_en": "He gave up smoking.",
        "example_cn": "他戒烟了。",
        "cefr_band": "B1",
        "kind": "phrase",
        "extra": {
            "type": "phrasal_verb",
            "structure": "give + up",
            "usage": "后接名词或动名词",
            "confusables": ["give in 屈服", "give away 赠送"],
        },
        "context_sentence": "He gave up smoking.",
        "created_at": now_iso(),
        "updated_at": now_iso(),
    }
    values.update(overrides)
    return Word(**values)


def test_panel_renders_phrase_fields() -> None:
    get_app()
    panel = ExplanationPanel()
    panel.show_phrase(make_phrase())

    page = panel._phrase_page
    assert page._title.text() == "give up"
    assert page._type_badge.text() == PHRASE_TYPE_LABELS["phrasal_verb"]
    assert page._cefr_badge.text() == "B1"
    assert "放弃" in page._meaning.text()
    assert page._structure.text() == "结构：give + up"
    assert page._usage.text() == "用法：后接名词或动名词"
    assert page._example_en.text() == "He gave up smoking."
    assert page._confusables.text() == "易混：give in 屈服；give away 赠送"
    assert panel.current_word is not None
    assert panel.current_word.lemma == "give up"


def test_panel_shows_refresh_for_context_mismatch_and_mark_added() -> None:
    get_app()
    panel = ExplanationPanel()
    panel.show_phrase(make_phrase(), cached=True, context_mismatch=True)

    assert panel._phrase_page._refresh_button.isHidden() is False
    assert "当前语境可能不同" in panel._phrase_page._status.text()

    panel.mark_added(inserted=True)
    assert panel._phrase_page._add_button.text() == "已加入生词本"
    assert panel._phrase_page._add_button.isEnabled() is False
    assert "已高亮" in panel._phrase_page._status.text()


def test_panel_loading_and_error_states() -> None:
    get_app()
    panel = ExplanationPanel()
    panel.show_loading("phrase", "give up")
    assert "正在查询短语" in panel._message.text()

    panel.show_error("网络错误，请重试")
    assert panel._message.text() == "网络错误，请重试"
    assert panel.current_word is None


def test_panel_emits_add_and_refresh_signals() -> None:
    get_app()
    panel = ExplanationPanel()
    panel.show_phrase(make_phrase(), definition_stale=True)
    events: list[str] = []
    panel.add_requested.connect(lambda: events.append("add"))
    panel.refresh_requested.connect(lambda: events.append("refresh"))

    panel._phrase_page._add_button.click()
    panel._phrase_page._refresh_button.click()

    assert events == ["add", "refresh"]


def make_note(**overrides) -> SentenceNote:
    values = {
        "sentence": "The study found that sleep improves memory.",
        "article_id": 1,
        "sentence_hash": "digest",
        "version": 1,
        "created_at": now_iso(),
        "analysis": {
            "main_clause": "The study found that sleep improves memory.",
            "chunks": [
                {"text": "The study", "role": "主语"},
                {"text": "found", "role": "谓语"},
                {"text": "that sleep improves memory", "role": "宾语从句"},
            ],
            "grammar_points": [
                {
                    "name": "宾语从句",
                    "explanation": "that 引导从句作 found 的宾语。",
                    "pattern": "find that + 主语 + 谓语",
                    "example": "The study found that exercise helps mood.",
                }
            ],
            "literal_translation": "这项研究发现睡眠能改善记忆。",
            "natural_translation": "该研究表明，睡眠有助于提高记忆力。",
            "takeaway": "The study found that + 主语 + 谓语 + 其他.",
        },
    }
    values.update(overrides)
    return SentenceNote(**values)


def test_panel_renders_sentence_fields() -> None:
    get_app()
    panel = ExplanationPanel()
    panel.show_sentence(make_note())

    page = panel._sentence_page
    assert page._sentence_label.text() == "The study found that sleep improves memory."
    assert page._main_clause.text().startswith("主干：The study")
    assert "The study（主语）" in page._chunks.text()
    assert "found（谓语）" in page._chunks.text()
    assert "宾语从句" in page._grammar.text()
    assert "句型：find that" in page._grammar.text()
    assert page._literal.text().startswith("直译：")
    assert page._natural.text().startswith("自然翻译：")
    assert page._takeaway.text().startswith("可模仿句型：")
    assert page._takeaway.text().count("可模仿句型") == 1
    assert panel.current_note is not None
    assert panel.current_word is None


def test_panel_does_not_duplicate_takeaway_prefix_from_old_cache() -> None:
    """旧缓存（version=1）里的 takeaway 自带前缀时，渲染端也只显示一次。"""
    get_app()
    panel = ExplanationPanel()
    note = make_note(
        analysis={
            "main_clause": "Main clause.",
            "chunks": [{"text": "Main", "role": "主语"}],
            "grammar_points": [],
            "literal_translation": "直译。",
            "natural_translation": "自然翻译。",
            "takeaway": "可模仿句型：It is + adj + to do.",
        }
    )

    panel.show_sentence(note)

    assert panel._sentence_page._takeaway.text() == "可模仿句型：It is + adj + to do."
    assert panel._sentence_page._takeaway.text().count("可模仿句型") == 1


def test_panel_sentence_loading_and_hides_empty_fields() -> None:
    get_app()
    panel = ExplanationPanel()
    panel.show_loading("sentence", "A long sentence.")
    assert "正在解析句子" in panel._message.text()
    assert panel.current_note is None

    panel.show_sentence(
        make_note(
            analysis={
                "main_clause": "Main clause.",
                "chunks": [{"text": "Main", "role": "主语"}],
                "grammar_points": [],
                "literal_translation": "直译。",
                "natural_translation": "自然翻译。",
                "takeaway": "",
            }
        )
    )
    page = panel._sentence_page
    assert page._grammar.isHidden() is True
    assert page._takeaway.isHidden() is True
    assert page._chunks.isHidden() is False
