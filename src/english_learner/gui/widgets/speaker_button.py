"""小喇叭图标按钮：发音入口专用。

为什么不用 emoji / 图标字体：
- 项目约定英文外观由 `gui/fonts.py` 的字体链决定，emoji 会触发不可控的字体回退，
  在不同机器上大小 / 基线不一致；
- QStyle 自带图标颜色固定，在低调深色主题下对比度也不可控。
所以这里用 QPainter 在按钮上自绘喇叭和两道声波，颜色取 QSS 的 `color`
（`#speakerButton`），随主题和 hover / disabled 状态自动变化。
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import QPushButton, QWidget


class SpeakerButton(QPushButton):
    """只有图标、没有文字的发音按钮。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("speakerButton")
        self.setToolTip("播放美式发音")
        self.setAccessibleName("发音")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # 不抢焦点：复习页空格是翻面快捷键，点完喇叭后按空格不应再次触发发音。
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(26, 26)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 约定
        # 先让 QSS 画背景 / hover / pressed 状态，再叠加图标。
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        color = self.palette().color(QPalette.ColorRole.ButtonText)
        pen = QPen(color, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)

        # 以 24x24 网格设计，按按钮实际尺寸等比缩放并居中。
        scale = min(self.width(), self.height()) / 24.0
        painter.translate(
            (self.width() - 24.0 * scale) / 2.0,
            (self.height() - 24.0 * scale) / 2.0,
        )
        painter.scale(scale, scale)

        # 喇叭主体：小方块 + 向右张开的锥形。
        painter.setBrush(color)
        body = QPolygonF(
            [
                QPointF(4.0, 10.0),
                QPointF(7.0, 10.0),
                QPointF(12.0, 6.0),
                QPointF(12.0, 18.0),
                QPointF(7.0, 14.0),
                QPointF(4.0, 14.0),
            ]
        )
        painter.drawPolygon(body)

        # 两道声波；角度单位是 1/16 度，从右下到右上画右侧圆弧。
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(12.0, 8.0, 5.0, 8.0), -60 * 16, 120 * 16)
        painter.drawArc(QRectF(12.0, 5.0, 9.0, 14.0), -55 * 16, 110 * 16)
        painter.end()
