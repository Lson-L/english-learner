"""发音播放器与释义卡按钮测试（offscreen，无网络、无真实音频设备）。"""

from __future__ import annotations

import os
import threading
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtMultimedia import QMediaPlayer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from english_learner.gui.audio import PronunciationPlayer  # noqa: E402
from english_learner.gui.widgets.word_panel import WordPanel  # noqa: E402
from english_learner.models.entities import Word  # noqa: E402
from english_learner.services.pronunciation import PronunciationResult  # noqa: E402

_APP: QApplication | None = None


def get_app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


class FakeService:
    def __init__(
        self,
        *,
        cached: Path | None = None,
        result: PronunciationResult | None = None,
    ) -> None:
        self.cached = cached
        self.result = result or PronunciationResult(ok=False, error="未配置结果")
        self.cached_calls: list[str] = []
        self.fetch_calls: list[str] = []

    def cache_path(self, word: str) -> Path | None:
        return self.cached

    def cached_file(self, word: str) -> Path | None:
        self.cached_calls.append(word)
        if self.cached is None or not self.cached.exists():
            return None
        return self.cached

    def fetch(self, word: str) -> PronunciationResult:
        self.fetch_calls.append(word)
        return self.result


class FakeMedia:
    def __init__(self) -> None:
        self.sources: list[Path] = []
        self.played = 0
        self.stopped = 0

    def setSource(self, url) -> None:  # noqa: N802 - 模拟 Qt 接口
        self.sources.append(Path(url.toLocalFile()))

    def play(self) -> None:
        self.played += 1

    def stop(self) -> None:
        self.stopped += 1


def make_player(service: FakeService) -> tuple[PronunciationPlayer, FakeMedia]:
    player = PronunciationPlayer(service=service)
    media = FakeMedia()
    player._media = media  # 用假播放器，避免 offscreen 环境真的去开音频设备
    return player, media


def wait_for_slot(player: PronunciationPlayer) -> None:
    worker = player._slot.worker
    assert worker is not None
    assert worker.wait(3000) is True
    # succeeded / finished 都是排队到主线程的信号，跑两轮事件循环确保都处理完。
    get_app().processEvents()
    get_app().processEvents()


def test_cached_file_plays_without_network(tmp_path: Path) -> None:
    get_app()
    cached = tmp_path / "hello.mp3"
    cached.write_bytes(b"ID3audio")
    service = FakeService(cached=cached)
    player, media = make_player(service)

    player.speak("hello")

    assert service.fetch_calls == []
    assert media.sources == [cached]
    assert media.played == 1


def test_download_success_plays_downloaded_file(tmp_path: Path) -> None:
    get_app()
    downloaded = tmp_path / "hello.mp3"
    downloaded.write_bytes(b"ID3audio")
    service = FakeService(result=PronunciationResult(ok=True, path=downloaded))
    player, media = make_player(service)

    player.speak("hello", on_error=None)
    wait_for_slot(player)

    assert service.fetch_calls == ["hello"]
    assert media.sources == [downloaded]
    assert media.played == 1


def test_failure_notifies_only_initiating_callback() -> None:
    get_app()
    errors: list[str] = []
    service = FakeService(
        result=PronunciationResult(ok=False, error="发音下载失败，请检查网络后重试。")
    )
    player, media = make_player(service)

    player.speak("hello", on_error=errors.append)
    wait_for_slot(player)

    assert errors == ["发音下载失败，请检查网络后重试。"]
    assert media.played == 0


def test_stop_cancels_running_download() -> None:
    get_app()
    started = threading.Event()
    release = threading.Event()

    class SlowService(FakeService):
        def fetch(self, word: str) -> PronunciationResult:
            started.set()
            release.wait(3)
            return PronunciationResult(ok=False)

    player, media = make_player(SlowService())
    player.speak("hello")
    assert started.wait(2) is True
    worker = player._slot.worker
    assert worker is not None

    player.stop()

    assert player._slot.busy() is False
    assert media.stopped >= 1
    release.set()
    assert worker.wait(3000) is True


def test_speak_stops_previous_playback_before_starting_new(tmp_path: Path) -> None:
    get_app()
    first = tmp_path / "first.mp3"
    second = tmp_path / "second.mp3"
    first.write_bytes(b"ID3first")
    second.write_bytes(b"ID3second")
    service = FakeService()
    player, media = make_player(service)

    # 直接走缓存分支，避免产生后台线程。
    service.cached = first
    player.speak("first")
    service.cached = second
    player.speak("second")

    assert media.sources[-2:] == [first, second]
    assert media.stopped >= 1


def test_word_panel_emits_pronounce_request() -> None:
    get_app()
    panel = WordPanel()
    assert panel._speak_button.text() == ""
    assert panel._speak_button.objectName() == "speakerButton"
    assert panel._speak_button.focusPolicy() == Qt.FocusPolicy.NoFocus
    words: list[str] = []
    panel.pronounce_requested.connect(words.append)
    panel.show_definition(Word(lemma="go", display_form="went"))

    panel._speak_button.click()

    assert words == ["went"]


def test_cache_hit_cancels_previous_download(tmp_path: Path) -> None:
    """先点 A（未缓存、下载中）再点 B（已缓存）：A 的迟到结果不能盖掉 B。"""
    get_app()
    first = tmp_path / "first.mp3"
    first.write_bytes(b"ID3first")
    second = tmp_path / "second.mp3"
    second.write_bytes(b"ID3second")
    started = threading.Event()
    release = threading.Event()

    class SlowService(FakeService):
        def fetch(self, word: str) -> PronunciationResult:
            started.set()
            release.wait(3)
            return PronunciationResult(ok=True, path=first)

    service = SlowService()
    player, media = make_player(service)

    player.speak("first")
    assert started.wait(2) is True
    worker = player._slot.worker
    assert worker is not None

    service.cached = second
    player.speak("second")
    release.set()
    assert worker.wait(3000) is True
    get_app().processEvents()
    get_app().processEvents()

    assert media.sources[-1] == second
    assert first not in media.sources


def test_finished_worker_result_cannot_override_new_word(tmp_path: Path) -> None:
    """worker 已结束但 succeeded 还在事件队列时，旧结果必须被代次校验丢弃。"""
    get_app()
    alpha = tmp_path / "alpha.mp3"
    alpha.write_bytes(b"ID3alpha")
    beta = tmp_path / "beta.mp3"
    beta.write_bytes(b"ID3beta")
    service = FakeService(result=PronunciationResult(ok=True, path=alpha))
    player, media = make_player(service)

    player.speak("alpha")
    worker = player._slot.worker
    assert worker is not None
    assert worker.wait(3000) is True  # 线程结束，但不处理事件，让 succeeded 留在队列

    service.cached = beta
    player.speak("beta")
    get_app().processEvents()
    get_app().processEvents()

    assert media.sources == [beta]
    assert alpha not in media.sources


def test_same_word_repeated_click_reuses_running_download() -> None:
    get_app()
    started = threading.Event()
    release = threading.Event()

    class BlockingService(FakeService):
        def fetch(self, word: str) -> PronunciationResult:
            self.fetch_calls.append(word)
            started.set()
            release.wait(3)
            return PronunciationResult(ok=False, error="done")

    service = BlockingService()
    player, media = make_player(service)

    player.speak("hello")
    assert started.wait(2) is True
    player.speak("hello")  # 同一个词在途：不应再发一次请求

    assert service.fetch_calls == ["hello"]
    worker = player._slot.worker
    assert worker is not None
    release.set()
    assert worker.wait(3000) is True
    get_app().processEvents()
    get_app().processEvents()
    assert media.played == 0


def test_format_error_defers_bad_cache_cleanup_until_next_click(tmp_path: Path) -> None:
    """FormatError 只标记坏缓存；用户再次请求同一个词时才删除并重下。"""
    get_app()
    bad = tmp_path / "bad.mp3"
    bad.write_bytes(b"ID3broken")
    service = FakeService(cached=bad, result=PronunciationResult(ok=False, error="下载失败"))
    player, _media = make_player(service)
    errors: list[str] = []
    player._error_callback = errors.append
    player._media_path = bad
    player._media_request_id = player._request_id

    player._on_media_error(QMediaPlayer.Error.FormatError, "format error")

    assert bad.exists() is True
    assert player._bad_path == bad
    assert player._media_path is None
    assert errors == ["发音文件可能已损坏，下次点击会重新下载。"]

    player.speak("hello")
    assert bad.exists() is False
    assert player._bad_path is None
    wait_for_slot(player)
    assert service.fetch_calls == ["hello"]


def test_stale_format_error_does_not_touch_current_cache(tmp_path: Path) -> None:
    """旧请求迟到的 FormatError 不能删/标记当前新词的正常缓存。"""
    get_app()
    current = tmp_path / "current.mp3"
    current.write_bytes(b"ID3current")
    service = FakeService()
    player, _media = make_player(service)
    errors: list[str] = []
    player._error_callback = errors.append
    player._media_path = current
    player._request_id = 2
    player._media_request_id = 1  # 错误属于上一代请求

    player._on_media_error(QMediaPlayer.Error.FormatError, "stale")

    assert current.exists() is True
    assert player._bad_path is None
    assert errors == []


def test_media_error_without_path_is_ignored() -> None:
    """旧音源在新词下载期间迟到时 _media_path 为空，不应使用新词回调提示。"""
    get_app()
    service = FakeService()
    player, _media = make_player(service)
    errors: list[str] = []
    player._error_callback = errors.append
    player._media_path = None

    player._on_media_error(QMediaPlayer.Error.FormatError, "late")

    assert errors == []
    assert player._bad_path is None


def test_remove_bad_cache_falls_back_to_rename(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Windows 上文件被占用导致 unlink 失败时，改名成 .bad 也能让下次重新下载。"""
    get_app()
    bad = tmp_path / "bad.mp3"
    bad.write_bytes(b"ID3broken")
    service = FakeService()
    player, _media = make_player(service)

    monkeypatch.setattr(Path, "unlink", lambda self: (_ for _ in ()).throw(OSError("locked")))
    assert player._remove_bad_cache(bad) is True

    assert bad.exists() is False
    assert (tmp_path / "bad.bad").exists() is True
