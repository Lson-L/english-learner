"""美式音标速查：数据完整性、弹窗点读与三处入口测试（offscreen，无网络）。"""

from __future__ import annotations

import os
import re
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from english_learner.gui.pages.reader import ReaderPage  # noqa: E402
from english_learner.gui.pages.review import ReviewPage  # noqa: E402
from english_learner.gui.pages.settings import SettingsPage  # noqa: E402
from english_learner.gui.pages.vocabulary import VocabularyPage  # noqa: E402
from english_learner.gui.phonetics_dialog import PhoneticsDialog  # noqa: E402
from english_learner.gui.widgets import WordPanel  # noqa: E402
from english_learner.gui.widgets.phonetics_button import PhoneticsChartButton  # noqa: E402
from english_learner.gui.widgets.speaker_button import SpeakerButton  # noqa: E402
from english_learner.models.entities import Word, now_iso, today_str  # noqa: E402
from english_learner.services.app_context import AppContext  # noqa: E402
from english_learner.services.config_store import AIConfig, ConfigStore  # noqa: E402
from english_learner.services.phonetic_style import to_american  # noqa: E402
from english_learner.services.phonetics_reference import (  # noqa: E402
    CONSONANTS,
    PHONETIC_GROUPS,
    PHONETIC_TIPS,
    VOWELS,
)
from english_learner.storage.db import Database  # noqa: E402

_APP: QApplication | None = None

EXPECTED_VOWELS = {
    "/i/",
    "/ɪ/",
    "/eɪ/",
    "/ɛ/",
    "/æ/",
    "/ɑ/",
    "/ɔ/",
    "/oʊ/",
    "/ʊ/",
    "/u/",
    "/ʌ/",
    "/ə/",
    "/ɝ/",
    "/ɚ/",
    "/aɪ/",
    "/aʊ/",
    "/ɔɪ/",
}

EXPECTED_CONSONANTS = {
    "/p/",
    "/b/",
    "/t/",
    "/d/",
    "/k/",
    "/g/",
    "/f/",
    "/v/",
    "/θ/",
    "/ð/",
    "/s/",
    "/z/",
    "/ʃ/",
    "/ʒ/",
    "/h/",
    "/tʃ/",
    "/dʒ/",
    "/m/",
    "/n/",
    "/ŋ/",
    "/l/",
    "/r/",
    "/j/",
    "/w/",
}


def get_app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


@pytest.fixture
def db(tmp_path: Path):
    database = Database(tmp_path / "data.db")
    yield database
    database.close()


def make_context(db: Database, tmp_path: Path) -> AppContext:
    return AppContext(
        AIConfig(base_url="https://api.example.com/v1", api_key="sk-test", model="test"),
        ConfigStore(tmp_path / "config.json"),
        db,
    )


def make_word(lemma: str) -> Word:
    return Word(
        lemma=lemma,
        display_form=lemma,
        phonetic="/test/",
        pos="n.",
        meaning_cn="测试词",
        meaning_en="test word",
        context_sentence=f"A sentence with {lemma}.",
        in_vocabulary=True,
        status="new",
        ease=2.5,
        interval_days=0,
        repetitions=0,
        due_date=today_str(),
        created_at=now_iso(),
        updated_at=now_iso(),
    )


class FakePlayer:
    def __init__(self, error: str | None = None) -> None:
        self.calls: list[str] = []
        self.error = error

    def speak(self, word: str, *, on_error=None) -> None:
        self.calls.append(word)
        if self.error is not None and on_error is not None:
            on_error(self.error)


class FakePhoneticsDialog:
    opened: list[object] = []

    def __init__(self, parent=None) -> None:
        self.parent = parent

    def exec(self) -> int:
        FakePhoneticsDialog.opened.append(self.parent)
        return 0


# ---------------------------------------------------------------- 数据
def test_reference_counts_and_symbols_are_complete() -> None:
    assert len(VOWELS) == 17
    assert len(CONSONANTS) == 24
    assert {entry.symbol for entry in VOWELS} == EXPECTED_VOWELS
    assert {entry.symbol for entry in CONSONANTS} == EXPECTED_CONSONANTS
    all_symbols = [entry.symbol for group in PHONETIC_GROUPS for entry in group.entries]
    assert len(all_symbols) == len(set(all_symbols)) == 41
    assert [group.title for group in PHONETIC_GROUPS] == ["元音", "辅音"]


def test_every_entry_has_hint_and_simple_example_word() -> None:
    for group in PHONETIC_GROUPS:
        for entry in group.entries:
            assert entry.symbol.startswith("/") and entry.symbol.endswith("/")
            assert entry.hint
            assert re.fullmatch(r"[a-z]+", entry.example), entry
            # 例词完整音标：斜杠包裹、非空，且包含该行符号本身
            # （比较时去掉斜杠与重音符，如 /i/ → see /si/）。
            assert entry.example_phonetic.startswith("/")
            assert entry.example_phonetic.endswith("/")
            bare_symbol = entry.symbol.strip("/")
            bare_phonetic = entry.example_phonetic.strip("/").replace("ˈ", "")
            assert bare_symbol in bare_phonetic, (entry.symbol, entry.example_phonetic)


def test_tips_cover_key_notes() -> None:
    joined = "\n".join(PHONETIC_TIPS)
    assert "/r/" in joined
    assert "/æ/" in joined
    assert "/ɝ/" in joined and "/ɚ/" in joined
    assert "KK" in joined


# ---------------------------------------------------------------- 弹窗
def test_dialog_renders_all_symbols_and_tips(monkeypatch: pytest.MonkeyPatch) -> None:
    get_app()
    dialog = PhoneticsDialog()
    texts = {label.text() for label in dialog.findChildren(QLabel)}

    assert "美式音标速查" in texts
    assert "元音（17 个）" in texts
    assert "辅音（24 个）" in texts
    assert "记忆小窍门" in texts
    for symbol in EXPECTED_VOWELS | EXPECTED_CONSONANTS:
        assert symbol in texts
    # 例词右侧标注完整音标：抽查明细与渲染结果。
    assert "/pɛn/" in texts
    assert "/ˈfɑðɚ/" in texts
    assert "/ˈmɛʒɚ/" in texts
    assert len(dialog.findChildren(SpeakerButton)) == 41


def test_dialog_example_button_plays_us_pronunciation(monkeypatch: pytest.MonkeyPatch) -> None:
    get_app()
    player = FakePlayer()
    monkeypatch.setattr(
        "english_learner.gui.phonetics_dialog.pronunciation_player",
        lambda: player,
    )
    dialog = PhoneticsDialog()

    button = dict(dialog._speak_buttons)["see"]
    button.click()

    assert player.calls == ["see"]
    assert dialog._status.text() == "正在播放：see"


def test_dialog_pronunciation_error_shows_status(monkeypatch: pytest.MonkeyPatch) -> None:
    get_app()
    player = FakePlayer(error="发音下载失败，请检查网络后重试。")
    monkeypatch.setattr(
        "english_learner.gui.phonetics_dialog.pronunciation_player",
        lambda: player,
    )
    dialog = PhoneticsDialog()

    dict(dialog._speak_buttons)["red"].click()

    assert player.calls == ["red"]
    assert dialog._status.text() == "发音下载失败，请检查网络后重试。"


# ---------------------------------------------------------------- 入口
def test_chart_button_is_icon_only() -> None:
    """入口按钮是图标按钮：无文字、带提示与无障碍名，不抢焦点。"""
    get_app()
    button = PhoneticsChartButton()

    assert button.text() == ""
    assert button.toolTip() == "查看美式音标速查表"
    assert button.accessibleName() == "音标表"
    assert button.focusPolicy() == Qt.FocusPolicy.NoFocus


def test_word_panel_emits_phonetics_request() -> None:
    get_app()
    panel = WordPanel()
    emitted: list[bool] = []
    panel.phonetics_help_requested.connect(lambda: emitted.append(True))

    panel._phonetics_button.click()

    assert emitted == [True]


def test_reader_opens_phonetics_dialog_from_word_panel(
    db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_app()
    FakePhoneticsDialog.opened = []
    monkeypatch.setattr(
        "english_learner.gui.pages.reader.PhoneticsDialog",
        FakePhoneticsDialog,
    )
    page = ReaderPage(make_context(db, tmp_path))

    page._panel._phonetics_button.click()

    assert FakePhoneticsDialog.opened == [page]


def test_vocabulary_page_opens_phonetics_dialog(
    db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_app()
    FakePhoneticsDialog.opened = []
    monkeypatch.setattr(
        "english_learner.gui.pages.vocabulary.PhoneticsDialog",
        FakePhoneticsDialog,
    )
    db.words.upsert(make_word("alpha"))
    page = VocabularyPage(make_context(db, tmp_path))
    page.on_activated()
    page._table.selectRow(0)

    page._phonetics_button.click()

    assert FakePhoneticsDialog.opened == [page]


def test_review_page_opens_phonetics_dialog(
    db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_app()
    FakePhoneticsDialog.opened = []
    monkeypatch.setattr(
        "english_learner.gui.pages.review.PhoneticsDialog",
        FakePhoneticsDialog,
    )
    db.words.upsert(make_word("alpha"))
    page = ReviewPage(make_context(db, tmp_path))
    page.on_activated()
    page._start_session()

    page._phonetics_button.click()

    assert FakePhoneticsDialog.opened == [page]


def test_settings_page_opens_phonetics_dialog(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_app()
    FakePhoneticsDialog.opened = []
    monkeypatch.setattr(
        "english_learner.gui.pages.settings.PhoneticsDialog",
        FakePhoneticsDialog,
    )
    config = AIConfig(
        base_url="https://api.example.com/v1",
        api_key="sk-test",
        model="test-model",
    )
    store = ConfigStore(tmp_path / "config.json")
    store.save(config)
    page = SettingsPage(config, store)

    page._phonetics_button.click()

    assert FakePhoneticsDialog.opened == [page]
    assert page.shutdown() is None


# ------------------------------------------------------------ 音标口径规范化
# to_american 是 AI 返回音标的兜底转换：prompt 已要求美式，这里防模型偶尔
# 带回英式记号。用例覆盖用户实际遇到的 loan（/ləʊn/）与速查表符号体系。


def test_to_american_converts_british_marks() -> None:
    cases = {
        "/ləʊn/": "/loʊn/",  # loan：用户报告的英式双元音
        "/ɡəʊ/": "/ɡoʊ/",  # go
        "/hɒt/": "/hɑt/",  # 英式短 o
        "/bɜːd/": "/bɝd/",  # 英式长音 + 儿化
        "/ˈtiːtʃə/": "/ˈtitʃə/",  # 长音符去掉（美式体系不用 /ː/）
        "/bed/": "/bɛd/",  # 独立 /e/ 写作 /ɛ/
        "/tʃeə/": "/tʃɛr/",  # 英式平滑音 eə
        "/fɔːt/": "/fɔt/",  # ɔ 长音符去掉
        "/əˈfɪsə(r)/": "/əˈfɪsɚ/",  # 牛津式双标：officer（复习页截图实例）
        "/ˈhɪə(r)/": "/ˈhɪr/",  # 牛津式：here
        "/kɑː(r)/": "/kɑr/",  # 牛津式：car
        "/ˈtiːtʃə(r)/": "/ˈtitʃɚ/",  # 牛津式 + 长音符：teacher
        "/ˈfeə(r)/": "/ˈfɛr/",  # 牛津式平滑音：fair
    }
    for british, american in cases.items():
        assert to_american(british) == american, british


def test_to_american_keeps_american_and_eɪ_untouched() -> None:
    cases = [
        "/loʊn/",  # 已是美式
        "/bɛd/",
        "/bɝd/",
        "/ˈfɑðɚ/",
        "/əˈfɪsɚ/",
        "/seɪ/",  # eɪ 里的 e 不能被改成 ɛ
        "/laɪ/",
        "/rɪˈzɪliənt/",
        "",  # 空串原样返回
    ]
    for phonetic in cases:
        assert to_american(phonetic) == phonetic, phonetic
