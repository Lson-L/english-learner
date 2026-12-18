"""美式音标速查弹窗：只读参考页，不修改配置或学习数据。

入口：
- 设置页「音标表」卡片；
- 阅读页释义卡 / 生词本详情音标行旁的「音标表」按钮。

例词都是单个英文单词，点击小喇叭复用全应用共享的发音播放器（美式发音）。
数据在 `services.phonetics_reference`，这里只负责渲染与点读。

作者：lson
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..services.phonetics_reference import (
    PHONETIC_GROUPS,
    PHONETIC_TIPS,
    PhoneticEntry,
    PhoneticGroup,
)
from .audio import pronunciation_player
from .pages.common import Card, divider, set_status
from .widgets.speaker_button import SpeakerButton

# 弹窗默认尺寸：表格较长，给足高度并保留滚动区。
_MIN_WIDTH = 580
_MIN_HEIGHT = 460
_DEFAULT_WIDTH = 680
_DEFAULT_HEIGHT = 720

_INTRO_TEXT = (
    "美式英语常用音标：17 个元音 + 24 个辅音。中文“近似”只能辅助，不能完全代替口型；"
    "不同教材符号可能略有差异（如 /i/ 也写作 /iː/，/ɝ/ 也写作 /ɜr/）。"
)


class PhoneticsDialog(QDialog):
    """美式音标速查：分组表格 + 例词点读 + 记忆小窍门。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._speak_buttons: list[tuple[str, SpeakerButton]] = []

        self.setWindowTitle("美式音标速查 · Daily English")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMinMaxButtonsHint)
        self.setModal(True)
        self.setMinimumSize(_MIN_WIDTH, _MIN_HEIGHT)
        self.resize(_DEFAULT_WIDTH, _DEFAULT_HEIGHT)
        self._build_ui()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 20)
        root.setSpacing(12)

        title = QLabel("美式音标速查")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        intro = QLabel(_INTRO_TEXT)
        intro.setObjectName("pageSubtitle")
        intro.setWordWrap(True)
        root.addWidget(intro)

        container = QWidget()
        content = QVBoxLayout(container)
        content.setContentsMargins(0, 0, 4, 0)
        content.setSpacing(12)

        for group in PHONETIC_GROUPS:
            content.addWidget(self._build_group_card(group))
        content.addWidget(self._build_tips_card())
        content.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        root.addWidget(divider())

        footer = QHBoxLayout()
        footer.setSpacing(10)
        self._status = QLabel("")
        self._status.setObjectName("muted")
        self._status.setWordWrap(True)
        footer.addWidget(self._status, 1)

        close_button = QPushButton("关闭")
        close_button.setObjectName("primaryButton")
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)
        root.addLayout(footer)

    def _build_group_card(self, group: PhoneticGroup) -> Card:
        card = Card()
        title = QLabel(f"{group.title}（{len(group.entries)} 个）")
        title.setObjectName("cardTitle")
        card.body.addWidget(title)

        grid = QGridLayout()
        grid.setContentsMargins(0, 4, 0, 0)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(6)
        grid.setColumnMinimumWidth(0, 76)
        grid.setColumnStretch(1, 1)

        headers = ("音标", "发音提示（近似）", "例词")
        for column, text in enumerate(headers):
            header = QLabel(text)
            header.setObjectName("mutedCompact")
            grid.addWidget(header, 0, column)

        for row, entry in enumerate(group.entries, start=1):
            symbol = QLabel(entry.symbol)
            symbol.setObjectName("phoneticSymbol")
            symbol.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(symbol, row, 0)

            hint = QLabel(entry.hint)
            hint.setWordWrap(True)
            grid.addWidget(hint, row, 1)

            grid.addWidget(self._build_example_cell(entry), row, 2)

        card.body.addLayout(grid)
        return card

    def _build_example_cell(self, entry: PhoneticEntry) -> QWidget:
        cell = QWidget()
        row = QHBoxLayout(cell)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        word = QLabel(entry.example)
        word.setObjectName("wordExampleEn")
        word.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row.addWidget(word)

        # 例词右侧标注完整音标（如 pen /pen/），与表内符号体系一致。
        phonetic = QLabel(entry.example_phonetic)
        phonetic.setObjectName("wordPhonetic")
        phonetic.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row.addWidget(phonetic)

        button = SpeakerButton()
        button.clicked.connect(lambda _checked=False, value=entry.example: self._speak(value))
        row.addWidget(button)
        row.addStretch(1)

        self._speak_buttons.append((entry.example, button))
        return cell

    def _build_tips_card(self) -> Card:
        card = Card()
        title = QLabel("记忆小窍门")
        title.setObjectName("cardTitle")
        card.body.addWidget(title)

        for tip in PHONETIC_TIPS:
            label = QLabel(f"· {tip}")
            label.setWordWrap(True)
            card.body.addWidget(label)
        return card

    # ------------------------------------------------------------------ 交互
    def _speak(self, word: str) -> None:
        """播放例词美式发音；失败提示显示在弹窗底部状态栏。"""
        set_status(self._status, f"正在播放：{word}", "hint")
        pronunciation_player().speak(word, on_error=self._on_pronounce_failed)

    def _on_pronounce_failed(self, message: str) -> None:
        set_status(self._status, message, "error")
