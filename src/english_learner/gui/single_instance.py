"""单实例控制：保证同一份数据目录同时只跑一个 Daily English 进程。

背景：SQLite、配置文件和启动备份都假定只有一个进程在读写；多开容易互相
覆盖配置、在重启导入数据库时争抢文件。这里做两件事：

1. **互斥**：在数据目录写 `app.lock`（`QLockFile`），第二个实例拿不到锁
   就不再继续启动；
2. **唤醒**：第一个实例在本地监听一个命名管道（`QLocalServer`），第二个
   实例启动失败时通过 `QLocalSocket` 发一条消息，让已打开的窗口置前。

Java 对照：≈ `FileChannel.tryLock()` + 单例 `ServerSocket`，拿不到锁时向
已有实例发激活信号后退出。区分不同用户的命名空间靠锁路径哈希，避免同机
多用户互相抢同名管道。

使用方式：
- `app.main()` 在创建 `QApplication` 后调用 `acquire_single_instance()`，
  返回 `None` 表示已有实例在运行，直接退出；
- 设置页「导入数据库 → 立即重启」在拉起新进程前调用
  `release_single_instance()`，否则新进程会被旧进程持有的锁挡在门外。
"""

from __future__ import annotations

import hashlib
import logging
import time
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLockFile
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QMessageBox, QWidget

from ..services.config_store import config_dir

logger = logging.getLogger(__name__)

_LOCK_FILE_NAME = "app.lock"
_ACTIVATE_MESSAGE = b"activate"
_ACK_MESSAGE = b"ok"
_ACK_TIMEOUT_SECONDS = 1.0

# 当前进程持有的实例守卫；仅用于设置页重启前主动释放。
_active_guard: SingleInstanceGuard | None = None
# 最近一次注册的唤醒回调，拉起新进程失败时恢复锁沿用。
_last_on_activate: Callable[[], None] | None = None


def lock_file_path() -> Path:
    """实例锁文件路径：放在应用数据目录，和配置 / 数据库同级。"""
    return config_dir() / _LOCK_FILE_NAME


def server_name_for(lock_path: Path) -> str:
    """由锁路径推导本地唤醒通道名，保证不同数据目录 / 用户互不干扰。"""
    digest = hashlib.sha1(str(lock_path.resolve()).encode("utf-8", "surrogatepass")).hexdigest()
    return f"DailyEnglish-single-instance-{digest[:12]}"


class SingleInstanceGuard:
    """持有实例锁并监听唤醒请求；拿不到锁时负责通知已有实例。

    只管“唯一实例”这一件事：锁的获取 / 释放、本地通道的监听 / 发送，
    不碰窗口，窗口怎么置前由回调注入。
    """

    def __init__(
        self,
        on_activate: Callable[[], None] | None = None,
        lock_path: Path | None = None,
    ) -> None:
        self._lock_path = lock_path or lock_file_path()
        self._server_name = server_name_for(self._lock_path)
        self._on_activate = on_activate
        self._lock = QLockFile(str(self._lock_path))
        # 0 表示不按锁文件年龄判过期：只认进程是否存活，避免长时运行被误判。
        self._lock.setStaleLockTime(0)
        self._server: QLocalServer | None = None
        self._acquired = False

    @property
    def lock_path(self) -> Path:
        return self._lock_path

    def acquire(self) -> bool:
        """尝试成为唯一实例；成功则开始监听唤醒请求。"""
        try:
            self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            # 目录建不出来时仍然尝试加锁，失败后按已有实例处理即可。
            logger.debug("创建实例锁目录失败", exc_info=True)
        if not self._lock.tryLock(0):
            return False
        self._acquired = True
        self._start_server()
        return True

    def notify_existing(self) -> bool:
        """请求已运行的实例把窗口带到前台；对方收到并应答才返回 True。

        Windows 命名管道上发完消息立刻断连，对端可能还没读就被销毁、消息丢失；
        这里等对方回一个 ack 再断开，保证唤醒消息确实送达。
        """
        socket = QLocalSocket()
        socket.connectToServer(self._server_name)
        if not socket.waitForConnected(500):
            return False
        socket.write(_ACTIVATE_MESSAGE)
        socket.flush()
        deadline = time.monotonic() + _ACK_TIMEOUT_SECONDS
        while (
            socket.state() == QLocalSocket.LocalSocketState.ConnectedState
            and time.monotonic() < deadline
            and socket.bytesAvailable() == 0
        ):
            # 用 processEvents 而不是 waitForReadyRead：测试里两端同线程，
            # 阻塞等待会让本进程的服务端回调无法执行，形成假死。
            QCoreApplication.processEvents()
            time.sleep(0.01)
        acked = socket.bytesAvailable() > 0
        socket.disconnectFromServer()
        return acked

    def release(self) -> None:
        """主动释放锁和监听；重复调用安全（重启流程会先释放一次）。"""
        if self._server is not None:
            self._server.close()
            self._server.deleteLater()
            self._server = None
        if self._acquired:
            self._lock.unlock()
            self._acquired = False

    def _start_server(self) -> None:
        # 异常退出可能残留同名管道，先移除；此时已持有实例锁，不会误伤别的进程。
        QLocalServer.removeServer(self._server_name)
        server = QLocalServer()
        if not server.listen(self._server_name):
            # 唤醒通道失败不影响互斥本身，第二个实例仍会被锁挡住。
            logger.warning("单实例唤醒通道监听失败：%s", server.errorString())
            server.deleteLater()
            return
        server.newConnection.connect(self._handle_connection)
        self._server = server

    def _handle_connection(self) -> None:
        server = self._server
        if server is None:
            return
        socket = server.nextPendingConnection()
        if socket is None:
            return
        socket.waitForReadyRead(200)
        data = bytes(socket.readAll())
        if _ACTIVATE_MESSAGE in data and self._on_activate is not None:
            self._on_activate()
        socket.write(_ACK_MESSAGE)
        socket.flush()
        socket.disconnectFromServer()
        socket.deleteLater()


def activate_existing_window(window: QWidget) -> None:
    """把已运行的主窗口带到前台；最小化时先还原。"""
    if window.isMinimized():
        window.showNormal()
    window.show()
    window.raise_()
    window.activateWindow()


def acquire_single_instance(on_activate: Callable[[], None]) -> SingleInstanceGuard | None:
    """获取单实例资格；已有实例在运行时尝试唤醒它并返回 None。"""
    global _active_guard, _last_on_activate
    _last_on_activate = on_activate
    guard = SingleInstanceGuard(on_activate=on_activate)
    if guard.acquire():
        _active_guard = guard
        return guard
    if guard.notify_existing():
        logger.info("已有实例在运行，已请求其窗口置前，本次启动退出")
    else:
        logger.info("已有实例在运行但唤醒失败，本次启动退出")
        QMessageBox.information(
            None,
            "Daily English 已在运行",
            "应用已经在运行中，请切换到已打开的窗口。",
        )
    return None


def release_single_instance() -> None:
    """释放当前进程持有的实例锁（重启前 / 退出前调用，幂等）。"""
    global _active_guard
    if _active_guard is not None:
        _active_guard.release()
        _active_guard = None


def restore_single_instance() -> bool:
    """重启拉起失败时恢复本进程的实例锁；恢复失败返回 False。"""
    global _active_guard
    if _active_guard is not None:
        return True
    guard = SingleInstanceGuard(on_activate=_last_on_activate)
    if not guard.acquire():
        logger.warning("恢复单实例锁失败（锁文件：%s）", guard.lock_path)
        return False
    _active_guard = guard
    return True
