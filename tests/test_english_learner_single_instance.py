"""单实例控制测试：互斥锁、唤醒通道、重启前释放与恢复。

不弹真实窗口（offscreen），只验证锁与本地通道的行为。
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from english_learner.gui import single_instance  # noqa: E402
from english_learner.gui.single_instance import (  # noqa: E402
    SingleInstanceGuard,
    acquire_single_instance,
    release_single_instance,
    restore_single_instance,
    server_name_for,
)

_APP: QApplication | None = None


def get_app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def _wait_until(predicate: Callable[[], bool], timeout: float = 2.0) -> bool:
    app = get_app()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    app.processEvents()
    return predicate()


def test_second_instance_cannot_acquire_until_release(tmp_path: Path) -> None:
    lock = tmp_path / "app.lock"
    first = SingleInstanceGuard(lock_path=lock)
    second = SingleInstanceGuard(lock_path=lock)
    try:
        assert first.acquire() is True
        assert second.acquire() is False
        # 重复获取同一把锁也不行
        assert second.acquire() is False

        first.release()
        assert second.acquire() is True
    finally:
        first.release()
        second.release()


def test_release_is_idempotent(tmp_path: Path) -> None:
    guard = SingleInstanceGuard(lock_path=tmp_path / "app.lock")
    assert guard.acquire() is True
    guard.release()
    guard.release()
    again = SingleInstanceGuard(lock_path=tmp_path / "app.lock")
    try:
        assert again.acquire() is True
    finally:
        again.release()


def test_notify_existing_triggers_activation_callback(tmp_path: Path) -> None:
    get_app()
    lock = tmp_path / "app.lock"
    activated: list[bool] = []
    owner = SingleInstanceGuard(on_activate=lambda: activated.append(True), lock_path=lock)
    second = SingleInstanceGuard(lock_path=lock)
    try:
        assert owner.acquire() is True
        assert second.acquire() is False
        assert second.notify_existing() is True
        assert _wait_until(lambda: bool(activated))
    finally:
        owner.release()
        second.release()


def test_notify_without_running_instance_returns_false(tmp_path: Path) -> None:
    get_app()
    lock = tmp_path / "app.lock"
    guard = SingleInstanceGuard(lock_path=lock)
    try:
        # 从未监听过唤醒通道，通知应失败而不是抛异常
        assert guard.notify_existing() is False
    finally:
        guard.release()


def test_server_name_depends_on_lock_path(tmp_path: Path) -> None:
    name_a = server_name_for(tmp_path / "a" / "app.lock")
    name_b = server_name_for(tmp_path / "b" / "app.lock")
    assert name_a != name_b
    assert server_name_for(tmp_path / "a" / "app.lock") == name_a


def test_release_and_restore_after_failed_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    get_app()
    monkeypatch.setattr(single_instance, "lock_file_path", lambda: tmp_path / "app.lock")
    release_single_instance()
    try:
        guard = acquire_single_instance(lambda: None)
        assert guard is not None

        # 模拟重启前释放锁，另一个进程（这里用裸守卫）可以拿到锁
        release_single_instance()
        intruder = SingleInstanceGuard(lock_path=tmp_path / "app.lock")
        assert intruder.acquire() is True
        intruder.release()

        # 重启拉起失败后恢复锁
        assert restore_single_instance() is True
        competitor = SingleInstanceGuard(lock_path=tmp_path / "app.lock")
        try:
            assert competitor.acquire() is False
        finally:
            competitor.release()
    finally:
        release_single_instance()
