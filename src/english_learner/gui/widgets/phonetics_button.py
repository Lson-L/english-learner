"""音标表图标按钮：音标行里的「美式音标速查」入口。

为什么不用文字链接：
- 音标行空间有限（释义卡固定 380 宽），文字「音标表 / Phonetic chart」在
  低调模式下更长，容易把音标与词性标签挤到一起；
- 与同行的 SpeakerButton 保持一致的视觉重量：图标 + hover 底色。

图标内容是「/ə/」——schwa 是美式英语里出现频率最高的音标，一眼可辨。
与 SpeakerButton 相同的约定：用 QPainter 自绘文本，不单独设 font-family，
颜色取调色板（由全局 QSS 的 `*` 规则同步），随字体链与两套主题自动变化。

@Author lson
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPalette
from PySide6.QtWidgets import QPushButton, QWidget


class PhoneticsChartButton(QPushButton):
    """只有「/ə/」图标、没有文字的音标速查入口。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("phoneticsChartButton")
        self.setToolTip("查看美式音标速查表")
        self.setAccessibleName("音标表")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # 不抢焦点：与发音按钮一致，点完不影响页面快捷键（如空格翻面）。
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(34, 26)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt 约定
        # 先让 QSS 画背景 / hover / pressed 状态，再叠加图标文本。
        super().paintEvent(event)

        painter = QPainter(self)
        # QSS 未单独设 color 时，全局 `*` 规则的字体色会同步到调色板；
        # ButtonText 随主题（浅色 / 低调深色）与 disabled 状态自动变化。
        color = self.palette().color(QPalette.ColorRole.ButtonText)
        painter.setPen(color)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "/ə/")
        painter.end()
