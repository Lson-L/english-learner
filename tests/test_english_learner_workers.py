"""TaskWorker 的取消语义测试（无网络，真实 QThread）。

信号用 DirectConnection 接到普通 list：槽在子线程执行，测试无需跑事件循环，
避免“信号发了但队列还没处理”的时序问题。
"""

from __future__ import annotations

import os
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from english_learner.gui.workers import (  # noqa: E402
    TaskSlot,
    TaskWorker,
    is_cancellation_requested,
    retire_worker,
    wait_for_orphans,
)
from english_learner.services.ai_client import AIError  # noqa: E402

_APP: QApplication | None = None


def get_app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def collect(worker: TaskWorker) -> list[tuple[str, object]]:
    events: list[tuple[str, object]] = []
    worker.succeeded.connect(
        lambda result: events.append(("ok", result)),
        Qt.ConnectionType.DirectConnection,
    )
    worker.failed.connect(
        lambda message: events.append(("fail", message)),
        Qt.ConnectionType.DirectConnection,
    )
    worker.cancelled.connect(
        lambda: events.append(("cancel", None)),
        Qt.ConnectionType.DirectConnection,
    )
    return events


def test_task_success_emits_result() -> None:
    get_app()
    worker = TaskWorker(lambda: "done")
    events = collect(worker)

    worker.start()
    assert worker.wait(3000) is True

    assert events == [("ok", "done")]


def test_ai_error_is_translated_to_message() -> None:
    get_app()

    def task() -> str:
        raise AIError("连接失败", "请检查网络")

    worker = TaskWorker(task)
    events = collect(worker)
    worker.start()
    assert worker.wait(3000) is True

    assert events == [("fail", "连接失败\n请检查网络")]


def test_unexpected_exception_is_wrapped() -> None:
    get_app()
    worker = TaskWorker(lambda: (_ for _ in ()).throw(ValueError("bad")))
    events = collect(worker)
    worker.start()
    assert worker.wait(3000) is True

    assert len(events) == 1
    kind, message = events[0]
    assert kind == "fail"
    assert "发生未预期错误" in str(message)
    assert "bad" in str(message)


def test_cancel_before_start_emits_cancelled() -> None:
    get_app()
    worker = TaskWorker(lambda: "should not run")
    events = collect(worker)

    worker.cancel()
    worker.start()
    assert worker.wait(3000) is True

    assert events == [("cancel", None)]


def test_cancel_during_task_discards_result() -> None:
    get_app()
    started = threading.Event()

    def task() -> str:
        started.set()
        time.sleep(0.3)
        return "late result"

    worker = TaskWorker(task)
    events = collect(worker)
    worker.start()
    assert started.wait(2.0) is True

    worker.cancel()
    assert worker.wait(3000) is True

    assert events == [("cancel", None)]


def test_stop_cancels_and_waits() -> None:
    get_app()
    worker = TaskWorker(lambda: time.sleep(0.1) or "ok")
    events = collect(worker)
    worker.start()

    assert worker.stop(3000) is True
    assert events == [("cancel", None)]


def test_cancellation_helper_is_false_outside_cancel() -> None:
    get_app()
    worker = TaskWorker(lambda: is_cancellation_requested())
    events = collect(worker)
    worker.start()
    assert worker.wait(3000) is True

    assert events == [("ok", False)]


def test_retire_worker_discards_late_result() -> None:
    """取消后旧任务转入后台：结果信号断开，界面可以立刻开始新任务。"""
    get_app()
    started = threading.Event()

    def task() -> str:
        started.set()
        time.sleep(0.2)
        return "late result"

    worker = TaskWorker(task)
    events = collect(worker)
    worker.start()
    assert started.wait(2.0) is True

    assert retire_worker(worker) is True
    assert worker.wait(3000) is True
    # succeeded / failed / cancelled 都已断开，迟到的结果不会再通知界面。
    assert events == []

    wait_for_orphans()


def test_retire_finished_worker_is_noop() -> None:
    get_app()
    worker = TaskWorker(lambda: "done")
    worker.start()
    assert worker.wait(3000) is True

    assert retire_worker(worker) is False
    assert retire_worker(None) is False


# ---------------------------------------------------------------- TaskSlot
def test_task_slot_runs_task_and_pairs_busy_state() -> None:
    """成功路径：忙闲配对 True/False，结果和 finished 各回调一次。"""
    app = get_app()
    events: list[object] = []
    slot = TaskSlot(on_busy_changed=events.append)

    assert slot.start(
        lambda: "done",
        on_success=events.append,
        on_finished=lambda: events.append("finished"),
    )
    worker = slot.worker
    assert worker is not None
    assert worker.wait(3000) is True
    app.processEvents()

    assert events == [True, "done", False, "finished"]
    assert slot.worker is None
    assert slot.busy() is False


def test_task_slot_rejects_second_task_while_busy() -> None:
    app = get_app()
    started = threading.Event()
    release = threading.Event()

    def slow() -> str:
        started.set()
        release.wait(3)
        return "done"

    slot = TaskSlot()
    assert slot.start(slow) is True
    assert started.wait(2.0) is True
    assert slot.start(lambda: "second") is False

    release.set()
    worker = slot.worker
    assert worker is not None
    assert worker.wait(3000) is True
    app.processEvents()
    assert slot.worker is None


def test_task_slot_cancel_discards_late_result_and_finishes_once() -> None:
    app = get_app()
    events: list[object] = []
    started = threading.Event()

    def slow() -> str:
        started.set()
        time.sleep(0.2)
        return "late result"

    slot = TaskSlot()
    assert slot.start(
        slow,
        on_success=events.append,
        on_finished=lambda: events.append("finished"),
    )
    worker = slot.worker
    assert worker is not None
    assert started.wait(2.0) is True

    assert slot.cancel() is True
    assert slot.worker is None
    assert worker.wait(3000) is True
    app.processEvents()
    # 取消只补一次 finished；迟到的 succeeded 已被 retire_worker 断开。
    assert events == ["finished"]
    wait_for_orphans()


def test_task_slot_reports_failure() -> None:
    app = get_app()
    failures: list[str] = []
    slot = TaskSlot()

    assert slot.start(
        lambda: (_ for _ in ()).throw(ValueError("bad")),
        on_failure=failures.append,
    )
    worker = slot.worker
    assert worker is not None
    assert worker.wait(3000) is True
    app.processEvents()

    assert len(failures) == 1
    assert "发生未预期错误" in failures[0]
    assert slot.worker is None


def test_task_slot_shutdown_returns_stuck_worker() -> None:
    app = get_app()
    started = threading.Event()
    release = threading.Event()

    def stuck() -> str:
        started.set()
        release.wait(3)
        return "done"

    slot = TaskSlot()
    assert slot.start(stuck) is True
    worker = slot.worker
    assert worker is not None
    assert started.wait(2.0) is True

    assert slot.shutdown(timeout_ms=100) is worker
    release.set()
    assert worker.wait(3000) is True
    app.processEvents()
    assert slot.worker is None
