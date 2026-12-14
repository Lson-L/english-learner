"""选区浮条：拖选短语 / 整句后浮在正文上方的小工具条。

只负责展示与发信号，不查词、不调 AI、不碰数据库：
- `show_for(kind, anchor)`：按选区矩形定位，4 秒无操作自动收起；
- 单个主按钮，文案随选区类型切换；
- 点击、超时、外部 dismiss 都只发信号，由 `ExplainController` 决定后续动作。
"""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QWidget,
)

_KIND_LABELS: dict[str, str] = {
    "phrase": "查短语",
    "sentence": "解析句子",
}


class SelectionToolbar(QFrame):
    phrase_requested = Signal()
    sentence_requested = Signal()
    dismissed = Signal()

    # 拖选后 4 秒没有操作就自动收起，避免一直挡在正文上。
    AUTO_HIDE_MS = 4000
    _MARGIN = 8

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("selectionToolbar")
        self.setFrameShape(QFrame.Shape.NoFrame)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(0)

        self._button = QPushButton(_KIND_LABELS["phrase"])
        self._button.setObjectName("selectionToolbarButton")
        self._button.clicked.connect(self._on_clicked)
        layout.addWidget(self._button)

        self._kind = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._auto_hide)
        self.hide()

    # ------------------------------------------------------------------ 状态
    @property
    def kind(self) -> str:
        return self._kind

    def show_for(self, kind: str, anchor: QRect) -> None:
        """按选区锚点显示浮条；`anchor` 是父控件坐标。"""
        self._kind = kind
        self._button.setText(_KIND_LABELS.get(kind, _KIND_LABELS["phrase"]))
        self.adjustSize()
        self._place(anchor)
        self.show()
        self.raise_()
        self._timer.start(self.AUTO_HIDE_MS)

    def hide_toolbar(self) -> None:
        """外部收起：停止计时，不发 dismissed（避免和调用方重复清理）。"""
        self._timer.stop()
        self.hide()

    # ------------------------------------------------------------------ 内部
    def _on_clicked(self) -> None:
        kind = self._kind
        self.hide_toolbar()
        if kind == "sentence":
            self.sentence_requested.emit()
        else:
            self.phrase_requested.emit()

    def _auto_hide(self) -> None:
        if not self.isVisible():
            return
        self.hide()
        self.dismissed.emit()

    def _place(self, anchor: QRect) -> None:
        parent = self.parentWidget()
        bounds = parent.rect() if parent is not None else QRect(0, 0, 800, 600)
        width = self.sizeHint().width()
        height = self.sizeHint().height()

        x = anchor.center().x() - width // 2
        y = anchor.bottom() + 8
        if y + height > bounds.height() - self._MARGIN:
            y = anchor.top() - height - 8
        x = max(self._MARGIN, min(x, bounds.width() - width - self._MARGIN))
        y = max(self._MARGIN, min(y, bounds.height() - height - self._MARGIN))
        self.resize(width, height)
        self.move(x, y)
        self.setCursor(Qt.CursorShape.ArrowCursor)
