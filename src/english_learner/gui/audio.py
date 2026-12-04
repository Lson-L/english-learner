"""单词发音播放器：缓存优先，未命中时后台下载。

约定：
- 全应用共享一个播放器，避免多个页面同时出声；
- 下载必须走 `TaskSlot`（QThread），绝不在 UI 线程联网；
- 播放本地文件是 Qt 的异步操作，不需要额外线程；
- 失败通过 `on_error` 回调只通知发起方页面，不弹窗、不阻塞其它操作；
  用户再次点击就是重试。

Java 对照：≈ 一个单例的 `AudioPlayer` 组件，内部组合了「缓存仓库」
（`services.pronunciation`）和「下载线程池」（`TaskSlot`）。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from ..services.config_store import config_dir
from ..services.pronunciation import (
    AUDIO_CACHE_SUBDIR,
    PronunciationResult,
    PronunciationService,
    normalize_pronunciation_word,
)
from .workers import TaskSlot, retire_worker

logger = logging.getLogger(__name__)

# 固定音量：不提供设置项，80% 既能听清又不至于突然吓人。
FIXED_VOLUME = 0.8


class PronunciationPlayer(QObject):
    """共享发音播放器。"""

    def __init__(
        self,
        service: PronunciationService | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = service or PronunciationService(config_dir() / AUDIO_CACHE_SUBDIR)
        self._slot = TaskSlot()
        self._error_callback: Callable[[str], None] | None = None
        # 请求代次：只依赖信号断连不够。worker 已经结束时 retire_worker() 会
        # 直接返回、不断连，队列里可能还留着上一次的 succeeded；这里用代次丢弃。
        self._request_id = 0
        # 正在下载的规范化单词：同一词连点时不重复发请求，也不共用同一个 .part。
        self._active_word = ""
        # 当前交给 QMediaPlayer 的缓存文件；格式错误时据此清理坏缓存。
        self._media_path: Path | None = None
        # 该文件属于哪一代请求：旧音源迟到的 FormatError 不能删掉新词的缓存。
        self._media_request_id = 0
        # 播放失败的可疑缓存：等用户下次真正请求这个词时再删，避免误删当前新词。
        self._bad_path: Path | None = None

        # QMediaPlayer / QAudioOutput 必须由本对象持有；否则 Python GC 后
        # 会出现“没有声音也不报错”的诡异现象。
        self._output = QAudioOutput(self)
        self._output.setVolume(FIXED_VOLUME)
        self._media = QMediaPlayer(self)
        self._media.setAudioOutput(self._output)
        self._media.errorOccurred.connect(self._on_media_error)

    # ------------------------------------------------------------------ 对外
    def speak(
        self,
        word: str,
        *,
        on_error: Callable[[str], None] | None = None,
    ) -> None:
        """播放一个单词的发音；失败时回调 `on_error(中文提示)`。"""
        normalized = normalize_pronunciation_word(word)
        if self._slot.busy() and normalized and normalized == self._active_word:
            # 同一个词正在下载：复用这次请求，避免重复下载和争用同一个 .part。
            self._error_callback = on_error
            return

        # 新请求让所有旧回调失效，然后停止旧播放、取消旧下载。
        self._request_id += 1
        request_id = self._request_id
        self._error_callback = on_error
        self._media.stop()
        self._media_path = None
        self._slot.cancel()
        self._active_word = ""

        # 上一次播放失败的可疑缓存：现在才删，能确认用户确实要重新请求这个词，
        # 不会因为旧音源迟到的错误误删当前正在播放的新词缓存。
        cache_path = self._service.cache_path(word)
        if cache_path is not None and cache_path == self._bad_path:
            self._bad_path = None
            if not self._remove_bad_cache(cache_path):
                self._notify_error("发音缓存损坏且无法清除，请检查缓存目录。")
                return

        cached = self._service.cached_file(word)
        if cached is not None:
            self._play(cached)
            return

        self._active_word = normalized
        started = self._slot.start(
            lambda: self._service.fetch(word),
            on_success=lambda result: self._on_fetched(result, request_id),
            on_failure=lambda message: self._on_fetch_failed(message, request_id),
        )
        if not started:
            self._active_word = ""
            self._notify_error("发音请求正在处理中，请稍后再试。")

    def stop(self) -> None:
        """停止播放并取消未完成的下载。"""
        self._request_id += 1
        self._active_word = ""
        self._media.stop()
        self._media_path = None
        self._slot.cancel()
        self._error_callback = None

    def shutdown(self, timeout_ms: int = 1000) -> None:
        """应用退出时收尾：停止播放，最多等待下载线程一小段时间。"""
        self._request_id += 1
        self._active_word = ""
        self._media.stop()
        self._media_path = None
        self._error_callback = None
        worker = self._slot.shutdown(timeout_ms)
        if worker is not None:
            # 请求自带 10s 超时：交给全局孤儿列表，由 MainWindow 退出前统一等待，
            # 避免 QThread 仍在运行时被 Python 回收。
            retire_worker(worker)

    # ------------------------------------------------------------------ 回调
    def _on_fetched(self, result: object, request_id: int) -> None:
        if request_id != self._request_id:
            # 已经点了别的词 / 已停止：队列里的旧结果直接丢弃。
            return
        self._active_word = ""
        if not isinstance(result, PronunciationResult):
            self._notify_error("发音返回了意外数据，请重试。")
            return
        if not result.ok or result.path is None:
            self._notify_error(result.error or "发音下载失败，请检查网络后重试。")
            return
        self._play(result.path)

    def _on_fetch_failed(self, message: str, request_id: int) -> None:
        if request_id != self._request_id:
            return
        self._active_word = ""
        # 服务层已经把可预期错误转成结果对象；这里只兜底未预期异常。
        logger.warning("发音后台任务失败：%s", message)
        self._notify_error("发音加载失败，请检查网络后重试。")

    def _play(self, path: Path) -> None:
        if not Path(path).is_file():
            self._notify_error("发音文件不存在，请重试。")
            return
        self._media_path = Path(path)
        self._media_request_id = self._request_id
        self._media.setSource(QUrl.fromLocalFile(str(path)))
        self._media.play()

    def _on_media_error(self, error: QMediaPlayer.Error, error_string: str) -> None:
        logger.warning("发音播放失败：%s", error_string)
        if self._media_path is None:
            # 没有对应的播放文件：多半是旧音源排队迟到的错误，不打扰当前页面。
            return
        if error == QMediaPlayer.Error.FormatError:
            if self._media_request_id != self._request_id:
                # 上一代音源迟到的错误：不标记、不提示。
                return
            # 文件头合法但内容损坏：先记下来，等用户下次请求该词时再删除，
            # 这样即使旧错误排队迟到，也不会误删当前新词的正常缓存。
            self._bad_path = self._media_path
            self._media_path = None
            self._notify_error("发音文件可能已损坏，下次点击会重新下载。")
            return
        self._notify_error("无法播放发音，请检查系统音频设备。")

    @staticmethod
    def _remove_bad_cache(path: Path) -> bool:
        """删除坏缓存；Windows 上文件仍被占用时退化为改名成 `.bad`。"""
        try:
            path.unlink()
            return True
        except OSError:
            pass
        try:
            path.replace(path.with_suffix(".bad"))
            return True
        except OSError:
            return False

    def _notify_error(self, message: str) -> None:
        callback = self._error_callback
        self._error_callback = None
        if callback is not None:
            callback(message)


_player: PronunciationPlayer | None = None


def pronunciation_player() -> PronunciationPlayer:
    """懒加载共享播放器；第一次点击发音时才创建 QtMultimedia 对象。"""
    global _player
    if _player is None:
        _player = PronunciationPlayer()
    return _player


def shutdown_pronunciation_player(timeout_ms: int = 1000) -> None:
    """窗口关闭时调用；从未使用过发音时不做任何事。"""
    global _player
    player = _player
    _player = None
    if player is not None:
        player.shutdown(timeout_ms)
