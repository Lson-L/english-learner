"""阅读页「选区 → 浮条 → 解析卡」控制器。

为什么独立成类：阅读页本身已经负责文章生成、查词卡与生命周期；再把选区状态、
浮条、解析卡、后台任务和“加入生词本”塞进去，页面会迅速变成上帝类。
这里把这条交互链单独收口：

- 输入：`ArticleView.selection_released`；
- 输出：浮条 / 解析卡 / 状态栏提示 / 正文高亮刷新（全部通过窄回调）；
- 线程：独立 `TaskSlot`，与阅读页的查词 / 生成槽位互不争用；
- 数据：短语查询与句子解析分别由 `PhraseService` / `SentenceService` 负责，
  这里只做编排。短语可以加入生词本，句子只做按需笔记、不进 SRS。

页面只需要创建它、在切文章/缩放/关闭时通知它，不需要知道内部状态。
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from PySide6.QtCore import QObject, QRect
from PySide6.QtWidgets import QWidget

from ..models.entities import Article, SentenceNote
from ..services.app_context import AppContext
from ..services.dictionary_service import LookupResult
from ..services.selection import Selection, classify_selection, normalize_phrase
from .widgets.article_view import ArticleView
from .widgets.explanation_panel import ExplanationPanel
from .widgets.selection_toolbar import SelectionToolbar
from .workers import TaskSlot, TaskWorker

logger = logging.getLogger(__name__)

# 解析卡相对选区的间距与页面边距。
_CARD_GAP = 10
_PAGE_MARGIN = 12
_MAX_CARD_HEIGHT = 520


class ExplainController(QObject):
    """阅读页选区交互的编排器（不直接持有文章正文或数据库）。"""

    def __init__(
        self,
        context: AppContext,
        host: QWidget,
        view: ArticleView,
        *,
        hide_word_card: Callable[[], None],
        on_status: Callable[[str, str], None],
        on_highlights_changed: Callable[[], None],
        on_busy_changed: Callable[[bool], None] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._context = context
        self._host = host
        self._view = view
        self._hide_word_card = hide_word_card
        self._on_status = on_status
        self._on_highlights_changed = on_highlights_changed

        self._article_id: int | None = None
        self._selection: Selection | None = None
        self._sentence = ""
        self._start_offset = 0
        self._end_offset = 0
        self._anchor: QRect | None = None
        # 请求代次：worker 已结束但成功信号还在事件队列里时，`busy()` 会是
        # False，单靠取消挡不住迟到结果；每次新选区 / 新请求都递增，
        # 回调发现代次不匹配就直接丢弃。
        self._request_seq = 0

        # 独立槽位：短语查询不与阅读页的查词 / 生成争用。
        self._slot = TaskSlot(on_busy_changed=on_busy_changed)

        self._toolbar = SelectionToolbar(host)
        self._panel = ExplanationPanel(host)
        self._wire()

    # ------------------------------------------------------------------ 接线
    def _wire(self) -> None:
        self._view.selection_released.connect(self.on_selection_released)
        self._view.background_clicked.connect(self.dismiss)
        self._view.verticalScrollBar().valueChanged.connect(self.dismiss)

        self._toolbar.phrase_requested.connect(lambda: self._start_phrase_lookup(refresh=False))
        self._toolbar.sentence_requested.connect(self._on_sentence_requested)
        self._toolbar.dismissed.connect(self._on_toolbar_dismissed)

        self._panel.close_requested.connect(self.dismiss)
        self._panel.add_requested.connect(self._on_add_requested)
        self._panel.refresh_requested.connect(lambda: self._start_phrase_lookup(refresh=True))

    # -------------------------------------------------------------- 生命周期
    def set_article(self, article: Article | None) -> None:
        """切换文章：清空选区与浮层，避免旧短语落到新文章上。"""
        self._article_id = article.id if article is not None else None
        self.dismiss()

    def dismiss(self) -> None:
        """收起浮条与解析卡，并让迟到的查询结果作废。"""
        self._invalidate_requests()
        self._toolbar.hide_toolbar()
        self._panel.hide()
        self._selection = None
        self._sentence = ""
        self._anchor = None
        if self._slot.busy():
            self._slot.cancel()

    # ------------------------------------------------------------ 请求代次
    def _invalidate_requests(self) -> None:
        """让所有在途 / 已排队的结果失效。"""
        self._request_seq += 1

    def _next_request_id(self) -> int:
        self._request_seq += 1
        return self._request_seq

    def _is_current_request(self, request_id: int | None) -> bool:
        """回调是否仍属于当前选区与最新一次请求。"""
        if request_id is not None and request_id != self._request_seq:
            return False
        return self._selection is not None

    def busy(self) -> bool:
        return self._slot.busy()

    def shutdown(self, timeout_ms: int = 3000) -> TaskWorker | None:
        # 关闭时 worker 可能已结束、成功信号仍在队列里；代次与选区一起清掉，
        # 既挡住带 request_id 的回调，也挡住测试里直接调用（不带 id）的路径。
        self._invalidate_requests()
        self._selection = None
        self._sentence = ""
        self._anchor = None
        worker = self._slot.shutdown(timeout_ms)
        self._toolbar.hide_toolbar()
        self._panel.hide()
        return worker

    # ---------------------------------------------------------------- 选区
    def on_selection_released(self, text: str, start: int, end: int, sentence: str) -> None:
        if self._article_id is None:
            return
        # 新选区会替换旧选区：先让旧请求作废并放弃进行中的任务，
        # 避免迟到的结果渲染到新选区上（尤其是“加入生词本”会使用新的字符偏移）。
        self._invalidate_requests()
        if self._slot.busy():
            self._slot.cancel()

        selection = classify_selection(text)
        if selection is None or selection.kind == "word":
            # 双击单词 / 非法选区：不显示浮条，原有查词链路保持不变。
            self._toolbar.hide_toolbar()
            return

        self._selection = selection
        self._sentence = sentence
        self._start_offset = int(start)
        self._end_offset = int(end)
        self._panel.hide()
        self._hide_word_card()

        rect = self._selection_rect()
        if rect is None:
            self._toolbar.hide_toolbar()
            return
        self._anchor = rect
        self._toolbar.show_for(selection.kind, rect)

    def _selection_rect(self) -> QRect | None:
        rect = self._view.selection_rect()
        if rect is None:
            return None
        viewport = self._view.viewport()
        top_left = viewport.mapTo(self._host, rect.topLeft())
        bottom_right = viewport.mapTo(self._host, rect.bottomRight())
        return QRect(top_left, bottom_right)

    def _on_toolbar_dismissed(self) -> None:
        self._invalidate_requests()
        self._selection = None
        self._sentence = ""
        self._anchor = None

    # ---------------------------------------------------------------- 句子
    def _on_sentence_requested(self) -> None:
        self._start_sentence_explain()

    def _start_sentence_explain(self, *, force: bool = False) -> None:
        """按选中句子发起解析；同一版本缓存命中时服务层直接返回 0 token。"""
        if self._article_id is None or self._selection is None:
            return
        if self._selection.kind != "sentence":
            return

        # 同一时刻只允许一个解析任务：新请求先放弃旧任务。
        if self._slot.busy():
            self._slot.cancel()

        selection = self._selection
        # 选区本身常常就是整句；只有落在更长句子内部时才需要把上下文一起带上。
        context = ""
        if " ".join(self._sentence.split()) != " ".join(selection.text.split()):
            context = self._sentence

        self._toolbar.hide_toolbar()
        self._panel.show_loading("sentence", selection.text)
        self._position_panel()
        self._panel.show()
        self._panel.raise_()
        self._on_status(f"正在解析句子「{selection.text[:40]}」…", "loading")

        article_id = self._article_id
        level = self._context.level()
        service = self._context.sentence_service()
        request_id = self._next_request_id()
        self._slot.start(
            lambda: service.explain(
                article_id,
                selection.text,
                context,
                level,
                force=force,
            ),
            on_success=lambda result: self._on_sentence_ready(result, request_id),
            on_failure=lambda message: self._on_sentence_failed(message, request_id),
            on_finished=self._on_explain_finished,
        )

    def _on_sentence_ready(self, note: object, request_id: int | None = None) -> None:
        if not self._is_current_request(request_id):
            # 用户已收起浮层 / 换了选区：迟到结果不再弹出。
            return
        if self._selection is None or self._selection.kind != "sentence":
            return
        if not isinstance(note, SentenceNote):
            self._panel.show_error("句子解析返回了意外数据。")
            self._position_panel()
            return
        # 同类型新选区也要挡：worker 已结束但信号还在队列里时，取消拦不住。
        if " ".join(note.sentence.split()) != " ".join(self._selection.text.split()):
            logger.info("丢弃不属于当前选区的句子解析结果：%s", note.sentence[:40])
            return

        self._panel.show_sentence(note)
        self._position_panel()
        self._panel.show()
        self._panel.raise_()
        self._on_status("句子解析已就绪；同一句再次打开不会重复消耗 token。", "hint")
        logger.info("句子解析完成：article=%s", note.article_id)

    def _on_sentence_failed(self, message: str, request_id: int | None = None) -> None:
        if not self._is_current_request(request_id):
            return
        if self._selection is None or self._selection.kind != "sentence":
            return
        self._panel.show_error(message)
        self._position_panel()
        self._panel.show()
        self._panel.raise_()
        self._on_status(message, "error")

    # ---------------------------------------------------------------- 短语
    def _start_phrase_lookup(self, *, refresh: bool) -> None:
        if self._article_id is None or self._selection is None:
            return
        if self._selection.kind != "phrase":
            return

        # 同一时刻只允许一个解析任务：新请求先放弃旧任务。
        if self._slot.busy():
            self._slot.cancel()

        selection = self._selection
        sentence = self._sentence
        article_id = self._article_id
        self._toolbar.hide_toolbar()
        self._panel.show_loading("phrase", selection.text)
        self._position_panel()
        self._panel.show()
        self._panel.raise_()
        self._on_status(
            f"正在按本句重查 {selection.text} …" if refresh else f"正在查询短语 {selection.text} …",
            "loading",
        )

        level = self._context.level()
        service = self._context.phrase_service()
        request_id = self._next_request_id()
        self._slot.start(
            lambda: service.lookup(
                selection.text,
                sentence,
                article_id,
                level,
                refresh=refresh,
            ),
            on_success=lambda result: self._on_phrase_ready(result, request_id),
            on_failure=lambda message: self._on_phrase_failed(message, request_id),
            on_finished=self._on_explain_finished,
        )

    def _on_phrase_ready(self, result: object, request_id: int | None = None) -> None:
        if not self._is_current_request(request_id):
            # 用户已收起浮层 / 换了选区：迟到结果不再弹出。
            return
        if self._selection is None or self._selection.kind != "phrase":
            return
        if not isinstance(result, LookupResult):
            self._panel.show_error("短语查询返回了意外数据。")
            self._position_panel()
            return
        # 同类型新选区也要挡：避免旧短语按新选区的偏移高亮。
        if result.word.lemma != normalize_phrase(self._selection.text):
            logger.info("丢弃不属于当前选区的短语结果：%s", result.word.lemma)
            return

        self._panel.show_phrase(
            result.word,
            cached=result.cached,
            context_mismatch=result.context_mismatch,
            definition_stale=result.definition_stale,
        )
        self._position_panel()
        self._panel.show()
        self._panel.raise_()
        source = "已命中短语缓存" if result.cached else "AI 短语释义已缓存"
        self._on_status(self._status_after_lookup(result), "hint")
        logger.info("短语查询完成：%s（%s）", result.word.lemma, source)

    @staticmethod
    def _status_after_lookup(result: LookupResult) -> str:
        if result.context_mismatch:
            return "这条短语释义来自另一句上下文；如含义不符，点「按本句重查」。"
        if result.definition_stale:
            return "这条短语释义来自旧版缓存，音标可能是英式；可点「按本句重查」更新。"
        return "确认后点「加入生词本」，会在正文中高亮这个短语。"

    def _on_phrase_failed(self, message: str, request_id: int | None = None) -> None:
        if not self._is_current_request(request_id):
            return
        if self._selection is None or self._selection.kind != "phrase":
            return
        self._panel.show_error(message)
        self._position_panel()
        self._panel.show()
        self._panel.raise_()
        self._on_status(message, "error")

    def _on_explain_finished(self) -> None:
        # 成功 / 失败 / 取消都会走到这里；界面由各自回调负责，无需额外收尾。
        pass

    def _on_add_requested(self) -> None:
        if self._article_id is None or self._selection is None:
            return
        word = self._panel.current_word
        if word is None:
            return
        if word.kind != "phrase":
            logger.warning("解析卡里不是短语，忽略加入生词本：kind=%s", word.kind)
            return

        try:
            inserted = self._context.dictionary_service().add_to_vocabulary(
                word,
                article_id=self._article_id,
                start_offset=self._start_offset,
                end_offset=self._end_offset,
                sentence=self._sentence,
            )
        except ValueError as exc:
            self._on_status(f"加入生词本失败：{exc}", "error")
            return

        self._on_highlights_changed()
        self._panel.mark_added(inserted)
        if inserted:
            self._on_status("已加入生词本，今日生词 +1。", "success")
        else:
            self._on_status("这个位置已经标注过了。", "hint")

    # ---------------------------------------------------------------- 定位
    def _position_panel(self) -> None:
        width = self._panel.width()
        max_height = max(220, min(_MAX_CARD_HEIGHT, self._host.height() - _PAGE_MARGIN * 2))
        preferred = self._panel.sizeHint().height()
        height = min(max_height, max(self._panel.minimumHeight(), preferred))
        self._panel.resize(width, height)

        anchor = self._anchor
        if anchor is None:
            x = max(_PAGE_MARGIN, self._host.width() - width - _PAGE_MARGIN)
            self._panel.move(x, _PAGE_MARGIN)
            return

        x = anchor.center().x() - width // 2
        y = anchor.bottom() + _CARD_GAP
        if y + height > self._host.height() - _PAGE_MARGIN:
            y = anchor.top() - height - _CARD_GAP
        x = max(_PAGE_MARGIN, min(x, self._host.width() - width - _PAGE_MARGIN))
        y = max(_PAGE_MARGIN, min(y, self._host.height() - height - _PAGE_MARGIN))
        self._panel.move(x, y)

    def resize(self) -> None:
        """页面尺寸变化：浮层位置失效，直接收起（与释义卡一致）。"""
        self.dismiss()
