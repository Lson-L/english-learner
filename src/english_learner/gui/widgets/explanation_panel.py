"""阅读页解析卡：短语卡（PG3）与句子解析卡（PG4）的浮层容器。

职责划分：
- `PhrasePage` 只负责把 `Word(kind="phrase")` 的字段渲染出来，并发按钮信号；
- `SentencePage` 只负责把 `SentenceNote.analysis` 渲染成主干 / 成分 /
  语法点 / 两种翻译 / 可模仿句型，不发业务信号；
- `ExplanationPanel` 只负责“加载 / 出错 / 短语页 / 句子页”的切换与关闭按钮；
- 定位、线程、缓存与“加入生词本”由 `ExplainController` 负责。

卡片复用 `WordPanel` 的 QSS 与标签 objectName，保持释义卡视觉一致。
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...models.entities import SentenceNote, Word
from ...services.sentence_service import normalize_takeaway
from ..meaning_text import display_meaning_text

# 短语类型 → 中文徽标文案；未知类型退回“搭配”。
PHRASE_TYPE_LABELS: dict[str, str] = {
    "phrasal_verb": "动词短语",
    "collocation": "搭配",
    "idiom": "习语",
    "pattern": "句型",
}


def _label(object_name: str, *, wrap: bool = True) -> QLabel:
    label = QLabel("")
    label.setObjectName(object_name)
    label.setWordWrap(wrap)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


def _field(title: str, value: str, object_name: str = "wordExampleCn") -> QLabel:
    label = _label(object_name)
    label.setText(f"{title}{value}")
    return label


class PhrasePage(QWidget):
    """短语卡正文：类型 / 语境义 / 结构 / 用法 / 例句 / 易混。"""

    add_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._title = _label("wordTitle", wrap=False)
        layout.addWidget(self._title)

        badge_row = QHBoxLayout()
        badge_row.setSpacing(8)
        self._type_badge = _label("wordPos", wrap=False)
        self._cefr_badge = _label("wordPos", wrap=False)
        badge_row.addWidget(self._type_badge)
        badge_row.addWidget(self._cefr_badge)
        badge_row.addStretch(1)
        layout.addLayout(badge_row)

        self._phonetic = _label("wordPhonetic", wrap=False)
        layout.addWidget(self._phonetic)

        self._meaning = _label("wordMeaningCn")
        layout.addWidget(self._meaning)

        self._meaning_en = _label("wordMeaningEn")
        layout.addWidget(self._meaning_en)

        line = QFrame()
        line.setObjectName("divider")
        line.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(line)

        self._structure = _label("wordContext")
        layout.addWidget(self._structure)
        self._usage = _label("wordExampleCn")
        layout.addWidget(self._usage)
        self._example_en = _label("wordExampleEn")
        layout.addWidget(self._example_en)
        self._example_cn = _label("wordExampleCn")
        layout.addWidget(self._example_cn)
        self._confusables = _label("wordContext")
        layout.addWidget(self._confusables)

        layout.addStretch(1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self._add_button = QPushButton("加入生词本")
        self._add_button.setObjectName("primaryButton")
        self._add_button.clicked.connect(self.add_requested.emit)
        buttons.addWidget(self._add_button)
        self._refresh_button = QPushButton("按本句重查")
        self._refresh_button.setObjectName("secondaryButton")
        self._refresh_button.setToolTip("按当前句子重新查询这个短语的语境义")
        self._refresh_button.clicked.connect(self.refresh_requested.emit)
        buttons.addWidget(self._refresh_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self._status = QLabel("")
        self._status.setObjectName("muted")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)

    # ------------------------------------------------------------------ 渲染
    def show_loading(self, phrase: str) -> None:
        self._title.setText(phrase)
        self._type_badge.setText("")
        self._type_badge.setVisible(False)
        self._cefr_badge.setVisible(False)
        self._phonetic.setText("")
        self._phonetic.setVisible(False)
        self._meaning.setText("正在查询短语…")
        self._meaning.setVisible(True)
        self._meaning_en.setText("")
        self._meaning_en.setVisible(False)
        for label in (
            self._structure,
            self._usage,
            self._example_en,
            self._example_cn,
            self._confusables,
        ):
            label.setText("")
            label.setVisible(False)
        self._add_button.setVisible(True)
        self._add_button.setEnabled(False)
        self._add_button.setText("查询中…")
        self._refresh_button.setVisible(False)
        self._status.setText("")

    def render(
        self,
        word: Word,
        *,
        cached: bool = False,
        context_mismatch: bool = False,
        definition_stale: bool = False,
    ) -> None:
        extra = word.extra or {}
        phrase_type = str(extra.get("type") or "collocation")
        self._title.setText(word.display_form or word.lemma)
        self._type_badge.setText(PHRASE_TYPE_LABELS.get(phrase_type, "搭配"))
        self._type_badge.setVisible(True)
        self._cefr_badge.setText(word.cefr_band)
        self._cefr_badge.setVisible(bool(word.cefr_band))

        self._phonetic.setText(word.phonetic)
        self._phonetic.setVisible(bool(word.phonetic))
        self._meaning.setText(display_meaning_text(word.meaning_cn))
        self._meaning.setVisible(bool(word.meaning_cn))
        self._meaning_en.setText(display_meaning_text(word.meaning_en))
        self._meaning_en.setVisible(bool(word.meaning_en))

        structure = str(extra.get("structure") or "")
        self._structure.setText(f"结构：{structure}" if structure else "")
        self._structure.setVisible(bool(structure))
        usage = str(extra.get("usage") or "")
        self._usage.setText(f"用法：{usage}" if usage else "")
        self._usage.setVisible(bool(usage))

        self._example_en.setText(word.example_en)
        self._example_en.setVisible(bool(word.example_en))
        self._example_cn.setText(word.example_cn)
        self._example_cn.setVisible(bool(word.example_cn))

        confusables = [
            str(item).strip() for item in extra.get("confusables") or [] if str(item).strip()
        ]
        text = "；".join(confusables[:3])
        self._confusables.setText(f"易混：{text}" if text else "")
        self._confusables.setVisible(bool(text))

        self._add_button.setVisible(True)
        self._add_button.setEnabled(True)
        self._add_button.setText("加入本篇高亮" if word.in_vocabulary else "加入生词本")
        self._refresh_button.setVisible(bool(context_mismatch or definition_stale))
        self._status.setText(
            "这条释义来自之前查过的句子，当前语境可能不同；如含义不符，点「按本句重查」。"
            if context_mismatch
            else ""
        )
        if definition_stale:
            self._status.setText("这条短语释义来自旧版缓存；点「按本句重查」可补全。")
        if not self._status.text():
            self._status.setText("已有短语缓存，点「加入生词本」才会收进生词本。" if cached else "")

    def mark_added(self, inserted: bool = True) -> None:
        self._add_button.setEnabled(False)
        self._add_button.setText("已加入生词本")
        self._status.setText("已加入生词本，正文已高亮。" if inserted else "这个位置已经标注过了。")


class SentencePage(QWidget):
    """句子解析卡正文：主干 / 成分 / 语法点 / 直译 / 自然翻译 / 可模仿句型。

    句子只做当前文章内的按需笔记，不提供“加入生词本”，也不进 SRS。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self._sentence_label = _label("wordTitle")
        layout.addWidget(self._sentence_label)

        line = QFrame()
        line.setObjectName("divider")
        line.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(line)

        self._main_clause = _label("wordMeaningCn")
        layout.addWidget(self._main_clause)
        self._chunks = _label("wordContext")
        layout.addWidget(self._chunks)
        self._grammar = _label("wordExampleCn")
        layout.addWidget(self._grammar)
        self._literal = _label("wordExampleCn")
        layout.addWidget(self._literal)
        self._natural = _label("wordMeaningCn")
        layout.addWidget(self._natural)
        self._takeaway = _label("wordContext")
        layout.addWidget(self._takeaway)

        layout.addStretch(1)

    # ------------------------------------------------------------------ 渲染
    def show_loading(self, sentence: str) -> None:
        self._sentence_label.setText(sentence)
        self._main_clause.setText("正在解析句子…")
        self._main_clause.setVisible(True)
        for label in (
            self._chunks,
            self._grammar,
            self._literal,
            self._natural,
            self._takeaway,
        ):
            label.setText("")
            label.setVisible(False)

    def render(self, note: SentenceNote) -> None:
        analysis = note.analysis or {}
        self._sentence_label.setText(note.sentence)

        main_clause = str(analysis.get("main_clause") or "").strip()
        self._main_clause.setText(f"主干：{main_clause}" if main_clause else "")
        self._main_clause.setVisible(bool(main_clause))

        chunks = [
            item
            for item in analysis.get("chunks") or []
            if isinstance(item, dict) and str(item.get("text") or "").strip()
        ]
        chunk_lines = [
            f"· {str(item.get('text') or '').strip()}（{str(item.get('role') or '').strip()}）"
            for item in chunks[:6]
        ]
        self._chunks.setText("成分切分：\n" + "\n".join(chunk_lines) if chunk_lines else "")
        self._chunks.setVisible(bool(chunk_lines))

        grammar_lines: list[str] = []
        for index, point in enumerate(analysis.get("grammar_points") or [], start=1):
            if not isinstance(point, dict):
                continue
            name = str(point.get("name") or "").strip()
            explanation = str(point.get("explanation") or "").strip()
            if not name or not explanation:
                continue
            line = f"{index}. {name}：{explanation}"
            pattern = str(point.get("pattern") or "").strip()
            if pattern:
                line += f"\n   句型：{pattern}"
            example = str(point.get("example") or "").strip()
            if example:
                line += f"\n   例：{example}"
            grammar_lines.append(line)
        self._grammar.setText("语法点：\n" + "\n".join(grammar_lines) if grammar_lines else "")
        self._grammar.setVisible(bool(grammar_lines))

        literal = str(analysis.get("literal_translation") or "").strip()
        self._literal.setText(f"直译：{literal}" if literal else "")
        self._literal.setVisible(bool(literal))

        natural = str(analysis.get("natural_translation") or "").strip()
        self._natural.setText(f"自然翻译：{natural}" if natural else "")
        self._natural.setVisible(bool(natural))

        # 旧缓存可能自带前缀：先用服务层同一函数剥掉，界面只加一次。
        takeaway = normalize_takeaway(analysis.get("takeaway"))
        self._takeaway.setText(f"可模仿句型：{takeaway}" if takeaway else "")
        self._takeaway.setVisible(bool(takeaway))


class ExplanationPanel(QFrame):
    """浮层解析卡：加载 / 出错 / 短语页 / 句子页四种状态。"""

    close_requested = Signal()
    add_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("wordPanel")
        self.setFixedWidth(420)
        self.setMinimumHeight(180)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 12, 18, 16)
        root.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.addStretch(1)
        self._close_button = QPushButton("×")
        self._close_button.setObjectName("cardCloseButton")
        self._close_button.setFixedSize(24, 24)
        self._close_button.setToolTip("关闭解析卡")
        self._close_button.clicked.connect(self.close_requested.emit)
        top_row.addWidget(self._close_button)
        root.addLayout(top_row)

        self._stack = QStackedWidget()
        self._message = QLabel("")
        self._message.setObjectName("muted")
        self._message.setWordWrap(True)
        self._message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stack.addWidget(self._message)

        self._phrase_page = PhrasePage()
        self._phrase_page.add_requested.connect(self.add_requested.emit)
        self._phrase_page.refresh_requested.connect(self.refresh_requested.emit)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self._phrase_page)
        self._stack.addWidget(scroll)

        self._sentence_page = SentencePage()
        sentence_scroll = QScrollArea()
        sentence_scroll.setWidgetResizable(True)
        sentence_scroll.setFrameShape(QFrame.Shape.NoFrame)
        sentence_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sentence_scroll.setWidget(self._sentence_page)
        self._stack.addWidget(sentence_scroll)
        root.addWidget(self._stack, 1)

        self._word: Word | None = None
        self._note: SentenceNote | None = None
        self.hide()

    # ------------------------------------------------------------------ 状态
    @property
    def current_word(self) -> Word | None:
        return self._word

    @property
    def current_note(self) -> SentenceNote | None:
        return self._note

    def show_loading(self, kind: str, text: str) -> None:
        self._word = None
        self._note = None
        is_sentence = kind == "sentence"
        label = "句子" if is_sentence else "短语"
        verb = "解析" if is_sentence else "查询"
        self._message.setText(f"正在{verb}{label}「{text}」…")
        self._stack.setCurrentWidget(self._message)

    def show_phrase(
        self,
        word: Word,
        *,
        cached: bool = False,
        context_mismatch: bool = False,
        definition_stale: bool = False,
    ) -> None:
        self._word = word
        self._note = None
        self._phrase_page.render(
            word,
            cached=cached,
            context_mismatch=context_mismatch,
            definition_stale=definition_stale,
        )
        self._stack.setCurrentIndex(1)

    def show_sentence(self, note: SentenceNote) -> None:
        self._word = None
        self._note = note
        self._sentence_page.render(note)
        self._stack.setCurrentIndex(2)

    def show_error(self, message: str) -> None:
        self._word = None
        self._note = None
        self._message.setText(message)
        self._stack.setCurrentWidget(self._message)

    def mark_added(self, inserted: bool = True) -> None:
        self._phrase_page.mark_added(inserted)
