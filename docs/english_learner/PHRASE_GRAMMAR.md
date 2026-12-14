# Daily English：词组与语法解析（PG）任务计划书

- 版本：v1.2（2026-12-14）
- 状态：**首版完成**（PG1 ~ PG5 已完成；PG6 为可选增强，未开始）
- 基线：SQLite schema **v11**，全量 `uv run pytest -q` 通过（2026-12-14）
- 关联文档：`PRODUCT.md`（产品定位）、`ARCHITECTURE.md`（实现细节）、
  `AI_TASKS.md`（AI 能力排期）、`PROGRESS.md`（当前看板）
- 定位：本文是「词组 / 语法解析」的完整任务计划书；确认排期后**执行以本文为准**，
  不要另起第二份同类文档。

---

## 施工计划（先看这里）

**首版只做 PG1 ~ PG5，约 5 天；PG6 可选，等首版真实使用后再决定。**

**不新增左侧页面 / 导航项**：侧边栏仍是「今日 / 阅读 / 生词本 / 复习 / 统计 / 设置」，
`main_window.py` 的页面栈索引不变；新的工具条与解析卡都是**阅读页内的浮层控件**，
生词本页只是增加短语的展示字段。

| 顺序 | 里程碑 | 干什么 | 估时 | 依赖 | 交付标志 |
|---|---|---|---|---|---|
| 1 | **PG1** | schema v11：`words.kind / extra_json` + `sentence_notes` | 0.5 天 | — | 旧库无损升级，导出同步 |
| 2 | **PG2** | 选区识别 + 浮条（纯本地，0 次 AI） | 0.5 天 | — | 拖选出现正确浮条，双击不变 |
| 3 | **PG3** | 短语查询闭环 | 1.5 天 | PG1 / PG2 | 查短语、缓存、加入生词本 |
| 4 | **PG4** | 句子解析闭环 | 1.5 天 | PG1 / PG2 | 整句解析、按文章缓存 |
| 5 | **PG5** | 生词本 / 复习 / 统计兼容 | 1 天 | PG3 | 短语入本后全链路不崩 |
| 6 | **PG6** | 语法联动与收尾（可选） | 1 天 | PG4 | 检测错题深链句子解析 |

### 施工顺序与停点

1. **PG1**：先落 schema，只跑 storage / export 测试；旧库升级验证通过再往下；
2. **PG2**：纯本地交互，不调 AI；拖选、浮条、双击兼容验收完停下；
3. **PG3**：短语闭环，含缓存、加入生词本、高亮、失败路径；
4. **PG4**：句子闭环，含按文章缓存、超时、级联删除；
5. **PG5**：生词本 / 复习 / 统计 / 导出收口；**必须跑全量 `pytest`**；
6. **PG6**：可选，先不做；等首版使用后确认是否触碰阅读检测契约。

### 每个里程碑的固定收尾

1. 跑本阶段相关测试 + `ruff check` / `ruff format --check`；
2. 更新 `PROGRESS.md` 看板与 `HISTORY.md` 交付记录；
3. 在 `ARCHITECTURE.md` 补对应小节；
4. 汇报后停下，等用户说「继续」再做下一个。

> 开工时直接说 **「开始 PG1」** 即可。详细改动点、验收、测试与风险见第 5 节任务卡；
> 产品方案见第 2 节，技术方案见第 3 节。

---

## 0. 背景与问题

### 0.1 用户痛点

实际使用中，卡住阅读的往往不是单个生词，而是：

1. **词组 / 搭配**：`give up`、`depend on`、`be subject to`、`in terms of`，
   每个词都认识，连起来不知道什么意思；
2. **语法 / 长难句**：从句套从句、非谓语、倒装、虚拟语气，知道每个词的意思，
   但不知道句子主干和修饰关系。

当前产品是「以词为单位」设计的，这两类问题都没有入口。

### 0.2 现状诊断（按代码事实）

| 层 | 现状 | 位置 |
|---|---|---|
| 交互 | 双击只取 `WordUnderCursor` 的一个单词；拖选多词没有任何信号 | `gui/widgets/article_view.py:96-127` |
| 规范化 | `normalize_lemma` 只接受 `^[A-Za-z][A-Za-z'\-]*$`，带空格的短语直接被拒 | `services/dictionary_service.py:46,75` |
| 存储 | `words` 以单数 `lemma` 为唯一键，没有 `kind` 区分单词 / 短语 | `storage/db.py:109` |
| 复习 | 短语没有拼写题面，自动回退「看词回忆」 | `services/recall.py:108-112` |
| 发音 | 只接受单个英文单词，短语会被拒绝 | `services/pronunciation.py:59` |
| 语法 | `grammar` 只是阅读检测的错因标签，没有任何讲解入口 | `gui/reading_quiz_dialog.py:69`、`services/quiz_insights.py:42` |

结论：这不是「把双击改成能选多个词」的小改动，需要先明确
**短语是否进入生词本 / SRS、语法用什么形态承载**，再动数据模型。

### 0.3 核心产品判断

- **短语是词汇的延伸**：可以进入生词本与 SRS；但拼写题、语境挖空题对短语不可靠，
  首版自动降级为「看词回忆」。
- **语法不是 SRS 条目**：语法点做成卡片会污染单词调度，也无法客观评分。
  首版把语法做成**按需的句子解析卡 + 本地缓存**，不进复习队列。
- **一切解析都必须缓存**：同一短语 / 同一句子第二次打开不再消耗 token，
  符合项目「缓存优先」的硬性约定。
- **不自动解析**：句子解析输出大、成本高，必须由用户选中触发。

---

## 1. 目标与非目标

### 1.1 目标（首版必须满足）

1. 阅读页拖选 **2~6 个英文词** → 浮出「查短语」→ 短语卡；
2. 阅读页拖选 **整句 / 7 个词以上** → 浮出「解析句子」→ 句子解析卡；
3. 短语可「加入生词本」，复用现有高亮、生词本、导出与 SRS；
   复习时短语自动回退「看词回忆」，不报错、不泄题；
4. 句子解析只做缓存笔记，不进 SRS；同一句重复打开 0 token；
5. 双击单词的原有查词链路**逐字节不变**；
6. 不新增第三方依赖，不改侧边栏导航索引，不改页面栈顺序。

### 1.2 非目标（首版不做）

- 不做全文自动语法分析、逐句预解析；
- 不做语法点 SRS / 语法题自动出题；
- 不做短语拼写、听写、发音；
- 不接在线词典 / 翻译 API，仍只走现有 OpenAI 兼容客户端；
- 不重构 `DictionaryService.lookup()` 的单词查词逻辑；
- 不做「解析收藏夹 / 语法笔记列表」；句子解析先按文章缓存。

---

## 2. 产品方案

### 2.1 入口与手势

| 操作 | 结果 |
|---|---|
| 双击一个单词 | 走现有查词，行为完全不变 |
| 拖选 2~6 个词 | 选区下方浮出小工具条「查短语」 |
| 拖选整句 / ≥7 个词 | 浮出「解析句子」 |
| 单击正文 / 滚动 / Esc | 收起工具条与解析卡 |
| 拖动后 4 秒未操作 | 工具条自动消失 |
| 选中内容不合法（中文、数字、超长） | 不显示工具条，状态栏给轻提示 |

**不做成右键菜单**：右键菜单需要额外一次点击，且与现有「单击收起卡片」冲突；
浮条更接近阅读器的自然手势。右键菜单可作为后续可选增强。

### 2.2 短语卡

字段：

- 短语本身（原文形态）；
- 类型徽标：`phrasal_verb`（动词短语）/ `collocation`（搭配）/ `idiom`（习语）/
  `pattern`（句型）；
- 语境义：`1. ... 2. ...` 多义项，本句义标「（本句义）」；
- 结构：如 `give + up`、`be + adj + to do`；
- 用法：接名词 / 动名词 / 代词位置等；
- 2 个英文例句 + 中文翻译（至少 1 个）；
- 易混搭配：如 `give in 屈服`、`give away 赠送 / 泄露`；
- CEFR 词档（可选）。

按钮：

- **加入生词本**：写入 `words`（`kind='phrase'`）并插入当前位置高亮；
- **按本句重查**：缓存释义来自另一句时显示；
- **关闭**：收起卡片；
- **不显示发音按钮**：现有有道接口只支持单词。

### 2.3 句子解析卡

字段：

- 原句（可选中复制）；
- 句子主干：主谓宾 / 主系表；
- 成分切分：最多 6 段，每段 `text + role`（主语 / 谓语 / 宾语 / 定语从句 /
  状语 / 插入语等）；
- 语法点：最多 3 条，每条 `name + explanation + pattern + example`；
- 直译：贴近原文结构的翻译；
- 自然翻译：符合中文表达习惯的翻译；
- 可模仿句型：一条 `takeaway`，方便仿写。

按钮：

- **关闭**；
- **复制解析**（可选，首版可以不做）；
- **不提供「加入生词本」**，句子不进 SRS。
- 句子解析只写 `sentence_notes`，**不写 `words`**，因此**不会出现在生词本、复习、
  统计里**；它只是当前文章内的按需笔记，换文章时随文章级联删除。
- 数据导出时 `sentence_notes` 会作为一张独立表出现（和生词本无关），
  这只是备份 / 排查用，不影响生词本页面的内容。

### 2.4 与生词本 / 复习的关系

| 能力 | 单词 | 短语 |
|---|---|---|
| 进入 `words` 表 | 是 | 是，`kind='phrase'` |
| 加入生词本 | 是 | 是 |
| 正文高亮 | 是 | 是（按字符区间） |
| 导出 | 是 | 是，`kind` 列区分 |
| 看词回忆 | 是 | 是 |
| 拼写回忆 | 是 | 否，自动回退看词回忆 |
| 语境挖空 | 是 | 否，`context_review` 已对短语回退 |
| 发音 | 是 | 否，隐藏按钮 |
| 阅读检测 | 是 | 不单独出题 |
| 统计「累计生词」 | 计入 | 计入；文案改为「生词 / 短语」或保持「词汇」口径 |

**不建议**为短语单独建一张 `phrases` 表：会分裂查词缓存、生词本、导出、SRS 四条链路，
成本远大于收益。用 `words.kind` 区分是最小侵入方案。

### 2.5 缓存与成本

| 内容 | 缓存键 | 命中行为 |
|---|---|---|
| 短语 | `normalize_phrase(text)`（小写、压缩空白） | 直接返回词条；语境不同提示「按本句重查」 |
| 句子 | `(article_id, sha1(规范化句子))` | 直接返回解析；0 token |

- 短语缓存与单词缓存共用 `words` 表，`definition_version` 继续做版本判断；
- 句子缓存单独建 `sentence_notes` 表，带 `version` 字段，prompt 升级时可重解析；
- 句子解析默认 `timeout=90s`：大于客户端 30s 自动重试阈值，避免超时后二次计费，
  关闭窗口最多等 90s；
- 短语默认沿用业务超时；如实测偏慢，再单独下调；
- 所有请求必须带 `task` 标签：`task="短语查询"` / `task="句子解析"`，
  只写 `ai_calls` 元数据，不保存 prompt 与回复正文。

---

## 3. 技术方案

### 3.1 分层

严格遵循 `AGENT.md`：

- `services/selection.py`：纯 Python，选择识别 / 短语规范化 / 句子哈希，可单测；
- `services/phrase_service.py`：短语查询与缓存，不 import PySide6；
- `services/sentence_service.py`：句子解析与缓存，不 import PySide6；
- `storage/repositories/sentence_notes.py`：只写 SQL；
- `models/entities.py`：`Word` 扩展 + 新增 `SentenceNote`；
- `gui/widgets/selection_toolbar.py`、`gui/widgets/explanation_panel.py`：只做展示与发信号；
- `gui/pages/reader.py`：负责线程、状态机、缓存调用与卡片定位。

### 3.2 数据模型（schema v11）

`storage/db.py`：

```sql
-- words 增加两列（旧库由幂等 _add_column 补齐）
ALTER TABLE words ADD COLUMN kind TEXT NOT NULL DEFAULT 'word';
ALTER TABLE words ADD COLUMN extra_json TEXT NOT NULL DEFAULT '{}';

-- 句子解析缓存（新表，CREATE TABLE IF NOT EXISTS 自动补齐）
CREATE TABLE IF NOT EXISTS sentence_notes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id    INTEGER REFERENCES articles(id) ON DELETE CASCADE,
    sentence_hash TEXT    NOT NULL,
    sentence      TEXT    NOT NULL,
    analysis_json TEXT    NOT NULL DEFAULT '{}',
    version       INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL,
    UNIQUE (article_id, sentence_hash)
);
CREATE INDEX IF NOT EXISTS idx_sentence_notes_article
    ON sentence_notes(article_id);
```

迁移纪律：

- `SCHEMA_VERSION` 10 → 11；
- 新库由 `SCHEMA_SQL` 直接带全列；旧库在 `if version < 11` 分支 `_add_column`
  补 `kind / extra_json`，新表由 `CREATE TABLE IF NOT EXISTS` 自动补齐；
- `_add_column` 本身幂等，重复启动安全；
- 旧词条默认 `kind='word'`、`extra_json='{}'`，不需要数据回填；
- `sentence_notes.article_id` 允许为空（防御性），但正常路径必带文章；
  `ON DELETE CASCADE` 保证「换一篇」时旧句子解析一起删除。

### 3.3 模型

`models/entities.py`：

```python
@dataclass(frozen=True)
class Word:
    ...
    # word = 普通单词；phrase = 短语 / 搭配
    kind: str = "word"
    # 短语专属：type / structure / usage / confusables / base_form
    extra: dict[str, Any] | None = None
```

- `Word.from_row()` 读取 `row["kind"]`、`load_json_dict(row["extra_json"])`；
- `Word.to_params()` 增加 `kind`、`extra_json`；
- `WordRepo._UPSERT_SQL` / `_SEED_CACHE_SQL` 同步加列；
- `WordRepo` 的 `SELECT *` 查询无需改投影。

新增：

```python
@dataclass(frozen=True)
class SentenceNote:
    sentence: str
    analysis: dict[str, Any]
    article_id: int | None = None
    sentence_hash: str = ""
    version: int = 1
    created_at: str = ""
    id: int | None = None
```

### 3.4 服务层

#### `services/selection.py`（纯函数）

```python
@dataclass(frozen=True)
class Selection:
    kind: str          # word / phrase / sentence
    text: str          # 规范化后的文本
    raw: str           # 原文（保留给 prompt 与展示）

def normalize_phrase(raw: str) -> str: ...
def classify_selection(raw: str, *, max_phrase_words: int = 6,
                       max_chars: int = 400) -> Selection | None: ...
def sentence_digest(sentence: str) -> str: ...
```

规则（**判定顺序：先句子，再短语，最后单词**，避免长句里的逗号被误判）：

- 单词：`^[A-Za-z][A-Za-z'\-]*$` → `word`（UI 不显示工具条）；
- 句子：≥7 个 token，或以 `.?!` 结尾，且长度 ≤400 字符 → `sentence`；
- 短语：2~6 个 token，每个 token 只含字母 / 撇号 / 连字符，词间单个空格，
  不以 `.?!` 结尾 → `phrase`；
- 含中文、数字、括号、换行、超长（>400）、空选区 → `None`；
- 规范化：去首尾引号 / 标点，压缩连续空白，小写用于缓存键，原文保留给 AI；
- 判定前先去掉选区首尾的引号与标点，长度按规范化后的文本计算。

#### `services/phrase_service.py`

```python
class PhraseService:
    def __init__(self, client: TextCompleter, word_repo: WordRepo,
                 *, memory_provider: Callable[[], LearnerMemory] | None = None): ...

    def lookup(self, raw_phrase: str, sentence: str = "",
               article_id: int | None = None, level: str = "B1",
               *, refresh: bool = False) -> LookupResult: ...
```

- 复用 `LookupResult`（`word / cached / context_mismatch / definition_stale`）；
- 缓存命中规则与 `DictionaryService.lookup()` 一致：
  - 命中 `kind='phrase'` 且 `definition_version` 达标 → 直接返回；
  - 命中旧版且 `in_vocabulary=0` → 自动重查；
  - 已加入生词本的短语不自动覆盖，卡片提供「按本句重查」；
- 新词条：`Word(kind="phrase", pos="phrase", definition_version=PHRASE_DEFINITION_VERSION)`；
- **不要**调用 `remember_form()`：`word_forms` 只服务单词词形；
- 失败统一抛 `AIError`（中文 message + hint），由 `TaskSlot` 的失败回调展示。

#### `services/sentence_service.py`

```python
class SentenceService:
    def __init__(self, client: TextCompleter,
                 repo: SentenceNoteRepo,
                 *, memory_provider: ... = None): ...

    def explain(self, article_id: int | None, sentence: str,
                context: str = "", level: str = "B1",
                *, force: bool = False) -> SentenceNote: ...
```

- 规范化句子、计算 `sha1`，先查 `sentence_notes`；
- 命中且 `version >= SENTENCE_ANALYSIS_VERSION` → 直接返回；
- 未命中才调 AI，解析 JSON 后落库；
- 句子长度限制：少于 3 个词或超过 400 字符直接拒绝，节省 token；
- 失败抛 `AIError`，界面显示重试；
- `force=True` 用于用户主动重解析（首版可以不暴露按钮）。

#### `AppContext`

新增：

```python
def phrase_service(self) -> PhraseService: ...
def sentence_service(self) -> SentenceService: ...
```

注入 `self.client()`、`self.word_repo` / `self.db.sentence_notes`、
`self.learner_memory_service().build`。短语「加入生词本」继续复用
`DictionaryService.add_to_vocabulary()`（它只依赖 `Word`，不关心单词还是短语），
不重复实现计数 / 高亮 / 首次到期逻辑。

### 3.5 交互层

#### `gui/widgets/article_view.py`

- 新增信号：`selection_released = Signal(str, int, int, str)`，参数
  `(选中文本, 起点, 终点, 所在句子)`；
- `mouseReleaseEvent()`：左键释放且 `textCursor().hasSelection()` 时取选区，
  把 Qt 的段落分隔符 `U+2029` 换成空格，调用 `extract_sentence()`，
  发出信号；
- 新增 `selection_rect() -> QRect | None`：用 `cursorRect(selectionEnd)` 或
  首尾光标矩形合并，供工具条定位；
- **双击兼容**：双击仍然先走 `word_selected`；释放时选中的是单个词，
  `classify_selection` 返回 `word`，页面不显示工具条，因此不会出现「双击后
  又弹一个短语工具条」；
- 保留 `background_clicked`：单击仍然先收起旧卡片。

#### `gui/widgets/selection_toolbar.py`（新）

- `QFrame`，页内浮层，不加入布局；
- 根据 `kind` 显示一个主按钮：`查短语` / `解析句子`；
- 信号：`phrase_requested`、`sentence_requested`、`dismissed`；
- `show_for(kind, anchor: QRect)`：按锚点定位，夹在页面边距内；
- `QTimer.singleShot(4000, hide)`，重新 show 时重置；
- 低调主题：按钮文案补 `gui/i18n.py` 的 `BUTTON_EN`，颜色只用 `theme.py` 占位符。

#### `gui/widgets/explanation_panel.py`（新）

- 与 `WordPanel` 同级的浮层卡片，宽度约 420px，最大高度 520px；
- 内部 `QStackedWidget`：
  - `phrase` 页：释义 / 结构 / 用法 / 例句 / 易混 / 加入生词本 / 按本句重查；
  - `sentence` 页：原句 / 主干 / 成分切分 / 语法点 / 直译 / 自然翻译 / 可模仿句型；
- 方法：`show_loading(kind, text)`、`show_phrase(word, ...)`、
  `show_sentence(note)`、`show_error(message)`、`mark_added()`；
- 信号：`close_requested`、`add_requested`、`refresh_requested`；
- 复用 `display_meaning_text()` 渲染多义项；语法点用纯文本缩进 + 加粗标题，
  不引入富文本嵌套表格。

#### `gui/pages/reader.py`

新增状态与槽位：

```python
self._explain_slot = TaskSlot(self)      # 独立槽位，不与查词/生成争用
self._selection: Selection | None = None
self._explain_kind: str = ""             # phrase / sentence
self._explain_pending: tuple | None = None
```

接线：

- `_view.selection_released` → `_on_selection_released()`：
  - `classify_selection()`；`None` 则隐藏工具条；
  - `phrase` / `sentence` 则记录选区并显示工具条；
- 工具条 `phrase_requested` → `_start_phrase_lookup()`；
- 工具条 `sentence_requested` → `_start_sentence_explain()`；
- 成功：`ExplanationPanel` 原地展示；失败：显示错误 + 状态栏提示；
- 「加入生词本」只对短语显示：调用
  `dictionary_service.add_to_vocabulary(word, article_id, start, end, sentence)`，
  成功后 `_reload_highlights()`、`panel.mark_added()`；
- **补全守卫**：`_start_enrich()` 只处理 `word.kind == "word"`；
  短语没有 `mnemonic`，不能误走单词补全 prompt；
- 打开解析卡时隐藏 `WordPanel`，打开释义卡时隐藏解析卡，保证同屏只有一张卡；
- 取消按钮：`_busy_phase == "explain"` 时取消 `_explain_slot`；
- `_hide_word_card()` 扩展为同时隐藏工具条与解析卡，并清空 `_explain_pending`，
  防止迟到结果重新弹出；
- `resizeEvent()`、滚动、Esc、切文章都收起；
- `shutdown()` 把 `_explain_slot` 加入收尾列表。

定位：

- 工具条锚定选区末尾；解析卡锚定工具条位置；
- 下方放不下翻到上方，左右夹在页面边距内；
- 不依赖 offscreen 下的具体像素，测试只验证「位置已计算 / 已夹取」。

### 3.6 AI 契约

`services/prompts.py`：

- `PROMPT_VERSION`：PG3 升到 `pg-1`，PG4 升到 `pg-2`（一次只升一次）；
- 新增记忆任务常量：
  - `MEMORY_TASK_PHRASE = "phrase"`，过滤字段 `("level", "errors")`；
  - `MEMORY_TASK_SENTENCE = "sentence"`，过滤字段 `("level", "errors")`；
- `build_phrase_messages(phrase, sentence, level, *, learner_memory="")`；
- `build_sentence_messages(sentence, context, level, *, learner_memory="")`。

短语 JSON：

```json
{
  "phrase": "give up",
  "base_form": "give up",
  "type": "phrasal_verb",
  "phonetic": "/ɡɪv ʌp/",
  "meaning_cn": "1. 放弃（本句义） 2. 让出；交出",
  "meaning_en": "to stop trying; to surrender",
  "structure": "give + up；代词作宾语时放中间：give it up",
  "usage": "后接名词或动名词；正式写作可用 abandon 替代",
  "confusables": ["give in 屈服", "give away 赠送 / 泄露"],
  "example_en": "He gave up smoking last year.",
  "example_cn": "他去年戒烟了。",
  "cefr_band": "B1"
}
```

要求：

1. 必须结合上下文句子判断语境义；
2. `type` 只能是 `phrasal_verb / collocation / idiom / pattern`；
3. `meaning_cn` 用 `1. 2.` 列 1~3 个义项，本句义放第一位；
4. `structure` 用中文说明组合方式；`usage` 不超过 60 字；
5. `confusables` 最多 3 条，每条给中文区分；
6. 例句必须体现该短语的典型用法；
7. `cefr_band` 只能是 A2/B1/B2/C1。

句子 JSON：

```json
{
  "main_clause": "The researchers found that ...",
  "chunks": [
    {"text": "The researchers", "role": "主语"},
    {"text": "found", "role": "谓语"},
    {"text": "that ...", "role": "宾语从句"}
  ],
  "grammar_points": [
    {
      "name": "宾语从句",
      "explanation": "that 引导从句作 found 的宾语，从句使用陈述语序。",
      "pattern": "find that + 主语 + 谓语",
      "example": "The study found that sleep improves memory."
    }
  ],
  "literal_translation": "……",
  "natural_translation": "……",
  "takeaway": "可模仿句型：The study found that + 主语 + 谓语 + 其他."
}
```

要求：

1. `chunks` 最多 6 段，必须按原句顺序覆盖主干与主要修饰；
2. `grammar_points` 最多 3 条，每条 `explanation` 不超过 60 字；
3. 只讲对理解本句真正有用的语法点，不要罗列整本语法书；
4. 直译保留原句结构，自然翻译符合中文习惯；
5. `takeaway` 必须是一条可套用的句型；
6. 不输出 markdown 代码围栏，只输出 JSON。

解析与兜底：

- 统一 `parse_json_object()`；缺字段 / 类型不对时抛 `AIError`，
  中文 message + hint；
- 短语缺少 `meaning_cn`、句子缺少 `main_clause` 视为失败；
- `temperature`：短语 0.3，句子 0.2；`max_tokens=15000`（只作上限，不生成不计费）。

### 3.7 线程、取消与错误

- 短语 / 句子解析全部走 `TaskSlot`，**禁止在 UI 线程直接调用 service**；
- `_explain_slot` 与 `_slot`（查词 / 生成）、`_prefetch_slot`、`_enrich_slot` 相互独立；
- 同一时刻只允许一个解析任务；新选区到来时先 `cancel()` 旧任务；
- 用户收起卡片 / 切文章 / 关闭窗口时取消；
- `TaskSlot.cancel()` 丢弃迟到结果，`on_finished` 只回调一次；
- 错误翻译沿用 `AIError`，不把 SDK 原始异常抛给界面；
- 解析失败保留原卡片内容（如有），状态栏提示可重试。

### 3.8 导出与数据搬运

`services/export_service.py`：

- `TABLE_LABELS` 新增 `"sentence_notes": "句子解析"`；
- `SUMMARY_ORDER` 在 `reading_quizzes` 之后插入 `sentence_notes`；
- `CSV_COLUMNS` 新增 `sentence_notes`（`id / article_id / sentence_hash /
  sentence / analysis / version / created_at`）；
- `words` CSV 列新增 `kind`、`extra`；
- `snapshot()` 增加 `sentence_notes`；
- `ExportService` 构造函数新增 `sentence_note_repo`；
- `counts()` 会自动多一张表，更新相关测试断言。

`database_transfer.py` 是整库复制，无需改；`backup_service.py` 无需改。

### 3.9 打包

- 首版不新增页面模块，不需要改 `DailyEnglish.spec` 的 `hiddenimports`；
- 不新增第三方依赖；
- 如新增 `gui/widgets/*.py`，PyInstaller 会按 import 自动收集，无需显式列；
- 发版前仍按现有流程做一次打包冒烟。

---

## 4. 里程碑总览（详细依赖）

> 简版施工计划见文首「施工计划（先看这里）」；本表补充 schema、调用量与状态。

| 里程碑 | 内容 | 估时 | schema | 新增 AI 调用 | 依赖 | 状态 |
|---|---|---|---|---|---|---|
| PG1 | 数据模型与存储（schema v11） | 0.5 天 | v11 | 0 | — | ✅ 2026-12-14 |
| PG2 | 选区识别 + 浮条（纯本地） | 0.5 天 | — | 0 | — | ✅ 2026-12-14 |
| PG3 | 短语查询闭环 | 1.5 天 | — | +1/次（缓存后 0） | PG1 / PG2 | ✅ 2026-12-14 |
| PG4 | 句子解析闭环 | 1.5 天 | — | +1/次（缓存后 0） | PG1 / PG2 | ✅ 2026-12-14 |
| PG5 | 生词本 / 复习 / 统计兼容 | 1 天 | — | 0 | PG3 | ✅ 2026-12-14 |
| PG6 | 语法联动与收尾（可选） | 1 天 | 可能 v12 | 按需 | PG4 | ⬜ 未开始 |

首版建议只做 **PG1 ~ PG5（约 5 天）**；PG6 作为可选增强，等首版真实使用后再决定。

### 为什么是这个顺序

1. **PG1 先落 schema**：短语与句子解析都要落库，先一次迁移、一次升级测试；
2. **PG2 是纯本地**：选择识别与浮条不依赖 AI，可以独立验收，先把交互打通；
3. **PG3 / PG4 分开**：短语与句子是两套 prompt、两套缓存，分开做便于定位问题；
   两者共用 PG2 的工具条与浮层定位；
4. **PG5 收口兼容**：生词本、复习、统计、导出是「短语进入 SRS」的必答题，
   放在短语闭环之后一次做完；
5. **PG6 可选**：错题深链、周复盘汇总会触碰阅读检测契约，风险高于首版收益。

---

## 5. 任务卡

### PG1 数据模型与存储（schema v11，0.5 天）

**目标**：让数据库能存「短语词条」与「句子解析」，旧库无损升级，导出同步。

**改动点**：

- `storage/db.py`：
  - `SCHEMA_VERSION` 10 → 11；
  - `words` 增加 `kind TEXT NOT NULL DEFAULT 'word'`、
    `extra_json TEXT NOT NULL DEFAULT '{}'`；
  - 新增 `sentence_notes` 表与 `idx_sentence_notes_article` 索引；
  - `_apply_schema()` 增加 `if version < 11` 分支；
  - `Database` 增加 `sentence_notes` 仓库属性；
- `storage/repositories/sentence_notes.py`（新）：
  - `get(article_id, sentence_hash)`、`upsert(note)`、`list_all()`；
- `storage/repositories/__init__.py`：导出 `SentenceNoteRepo`；
- `storage/repositories/words.py`：
  - `_UPSERT_SQL` / `_SEED_CACHE_SQL` 增加 `kind / extra_json`；
- `models/entities.py`：
  - `Word` 增加 `kind`、`extra` 字段与 `from_row / to_params` 映射；
  - 新增 `SentenceNote` dataclass；
- `services/export_service.py`：新增表标签、顺序、CSV 列、snapshot 字段、
  构造函数注入；
- `services/app_context.py`：增加 `sentence_note_repo` 属性。

**验收**：

- 新建库直接是 v11；v10 旧库启动后自动补列、建表，原词条 `kind='word'`；
- `sentence_notes` 随文章删除级联清空；
- JSON / CSV 导出包含 `sentence_notes` 与 `words.kind / extra`；
- 旧库升级不丢数据，重复启动幂等。

**测试**：

- `tests/test_english_learner_storage.py`：v10 → v11 迁移、默认值、级联、唯一约束；
- `tests/test_english_learner_export.py`：新表、新列、空库、计数。

**风险**：列顺序 / 默认值不一致 → 新库与旧库都跑一次迁移断言。

---

### PG2 选区识别与浮条（纯本地，0.5 天）

**目标**：拖选多词 / 整句时出现正确的工具条，双击单词行为不变。

**改动点**：

- `services/selection.py`（新）：
  - `Selection`、`normalize_phrase()`、`classify_selection()`、`sentence_digest()`；
- `gui/widgets/article_view.py`：
  - 新增 `selection_released` 信号与 `selection_rect()`；
  - `mouseReleaseEvent()` 取选区并发出；
  - 确认双击路径不回归；
- `gui/widgets/selection_toolbar.py`（新）：
  - 单按钮浮条、定位、4 秒自动消失、信号；
- `gui/pages/reader.py`：
  - 接线选区信号、显示 / 隐藏工具条；
  - 单击 / 滚动 / Esc / resize / 切文章收起；
- `gui/theme.py`：工具条 QSS，只用 `__KEY__` 占位符；
- `gui/i18n.py`：补 `查短语` / `解析句子` 的英文。

**验收**：

- 拖选 2~6 个词 → 「查短语」；拖选整句 → 「解析句子」；
- 单击一个词不显示工具条；双击仍然走原查词；
- 中文 / 数字 / 超长选区不显示工具条；
- 工具条不越界、不遮挡选区；4 秒 / Esc / 滚动自动消失；
- 低调主题下按钮为英文，颜色正确。

**测试**：

- `tests/test_english_learner_selection.py`（新）：表驱动覆盖边界；
- `tests/test_english_learner_reader.py`：选区信号、双击不冲突、收起路径；
- `tests/test_english_learner_gui_smoke.py`：工具条可构造。

**风险**：双击后 release 又触发选区 → 用 `classify_selection == "word"` 兜底，
并加回归测试。

---

### PG3 短语查询闭环（1.5 天）

**目标**：选中短语后能查词、看解析、加入生词本、高亮、缓存、重查。

**改动点**：

- `services/prompts.py`：
  - `PROMPT_VERSION = "pg-1"`；
  - `MEMORY_TASK_PHRASE`；
  - `build_phrase_messages()` 与短语 JSON 契约；
- `services/phrase_service.py`（新）：
  - `PHRASE_DEFINITION_VERSION = 1`；
  - `PhraseService.lookup()`、缓存、`context_mismatch`、失败抛 `AIError`；
- `services/app_context.py`：`phrase_service()`；
- `gui/widgets/explanation_panel.py`（新，先做短语页）；
- `gui/pages/reader.py`：
  - `_explain_slot`、`_on_selection_released`、`_start_phrase_lookup`、
    `_on_phrase_ready`、`_on_phrase_failed`；
  - 加入生词本、高亮刷新、`_start_enrich` 守卫；
  - 取消 / 收起 / shutdown；
- `gui/pages/vocabulary.py`：短语详情显示 `extra`（结构 / 用法 / 易混），
  隐藏发音按钮；
- `gui/widgets/word_panel.py`：如遇到 `kind='phrase'` 隐藏发音按钮（防御）。

**验收**：

- 查短语 → 卡片显示类型 / 语境义 / 结构 / 用法 / 例句 / 易混；
- 加入生词本 → 正文高亮、生词本出现、统计 +1；
- 再次查同一短语 → 0 token（`ai_calls` 不新增）；
- 语境不同 → 显示「按本句重查」，重查后更新；
- AI 失败 / 断网 → 卡片显示错误与重试提示，不崩溃；
- 取消 / 切文章 / 关窗口 → 线程正常收尾；
- 双击单词路径无变化（回归测试）。

**测试**：

- `tests/test_english_learner_phrase_service.py`（新）：
  prompt 快照、缓存命中、旧版重查、失败回退、不写 `word_forms`；
- `tests/test_english_learner_reader.py`：短语接线、加入生词本、取消、收起；
- `tests/test_english_learner_explanation_panel.py`（新）：短语页渲染；
- `tests/test_english_learner_vocabulary_page.py`：短语详情与发音隐藏。

**风险**：AI 返回字段缺失 → 严格校验 + 中文错误提示；短语缓存与单词缓存
共用 `words` 表 → 用 `kind` 区分，禁止写 `word_forms`。

---

### PG4 句子解析闭环（1.5 天）

**目标**：选中整句后看主干、成分、语法点、直译 / 自然翻译，并按文章缓存。

**改动点**：

- `services/prompts.py`：
  - `PROMPT_VERSION = "pg-2"`；
  - `MEMORY_TASK_SENTENCE`；
  - `build_sentence_messages()` 与句子 JSON 契约；
- `services/sentence_service.py`（新）：
  - `SENTENCE_ANALYSIS_VERSION = 1`；
  - `explain()`：规范化、sha1、缓存、AI、落库；
  - `SENTENCE_TIMEOUT_SECONDS = 90`；
- `services/app_context.py`：`sentence_service()`；
- `gui/widgets/explanation_panel.py`：句子页；
- `gui/pages/reader.py`：
  - `_start_sentence_explain`、`_on_sentence_ready`、`_on_sentence_failed`；
  - 与短语共用工具条 / 浮层定位 / 取消逻辑；
- `storage/repositories/sentence_notes.py`：按文章 + hash 查询。

**验收**：

- 选中整句 → 卡片显示主干 / 成分 / 语法点 / 两种翻译 / 可模仿句型；
- 同一句第二次打开 0 token；
- 换一篇 / 删文章 → 旧句子解析级联删除；
- 过短（<3 词）/ 过长（>400 字符）/ 非英文 → 拒绝并提示；
- 90s 超时后不再自动重试，关闭窗口最多等 90s；
- 失败可重试，不影响阅读。

**测试**：

- `tests/test_english_learner_sentence_service.py`（新）：
  缓存命中、哈希稳定、版本升级、超时参数、失败路径、级联；
- `tests/test_english_learner_reader.py`：句子接线与收起；
- `tests/test_english_learner_explanation_panel.py`：句子页渲染；
- `tests/test_english_learner_storage.py`：`sentence_notes` 级联。

**风险**：解析输出过长 → prompt 限制 `chunks ≤6`、`grammar_points ≤3`；
模型跑题 → 校验必填字段，缺字段直接失败重试。

---

### PG5 生词本 / 复习 / 统计兼容（1 天）

**目标**：短语进入生词本后，所有既有页面不崩、不泄题、口径清楚。

**改动点**：

- `gui/pages/vocabulary.py`：
  - 列表 / 详情显示「短语」徽标；
  - 详情新增只读「结构 / 用法 / 易混」区块；
  - 短语隐藏发音按钮；
  - 编辑释义仍复用 `_MeaningEdit`；
- `gui/pages/review.py`：
  - 短语卡片隐藏发音按钮；
  - 背面展示结构 / 用法（从 `word.extra` 渲染）；
  - 确认拼写题自动回退看词回忆（现有 `build_spelling_prompt` 已处理，
    补测试防止回归）；
- `services/review_plan.py` / `services/recall.py`：
  原则上不改逻辑，只补测试；
- `services/stats_overview.py` / `gui/pages/stats.py`：
  明确「累计生词」包含短语；文案可改为「生词 / 短语」；
  如要做单独计数，再加 `phrase_count`（首版不必）；
- `services/pronunciation.py`：不需要改；UI 层隐藏按钮即可；
- `services/export_service.py`：确认 `words.kind / extra` 已导出（PG1）。

**验收**：

- 短语出现在生词本，筛选 / 搜索 / 排序正常；
- 短语详情能看到结构 / 用法 / 易混，能改释义；
- 复习到短语时自动用看词回忆，不出现拼写输入框；
- 语境复习跳过短语，不挖空、不报错；
- 短语不显示发音按钮；
- 统计页「累计生词」包含短语，文案不误导；
- 导出 JSON / CSV 含 `kind` 与 `extra`。

**测试**：

- `tests/test_english_learner_vocabulary_page.py`：短语显示 / 搜索 / 编辑 / 发音隐藏；
- `tests/test_english_learner_review_page.py`：短语回退看词、背面字段；
- `tests/test_english_learner_review_plan.py` / `recall.py`：短语回退；
- `tests/test_english_learner_stats_page.py` / `stats_overview.py`：口径；
- `tests/test_english_learner_export.py`：`kind / extra`。

**风险**：统计口径变化 → 先在文档写清楚，再改测试断言；不要悄悄把短语排除。

---

### PG6 语法联动与收尾（可选，1 天）

**目标**：让阅读检测的 `grammar` 错因能直接跳到句子解析；周复盘汇总语法薄弱点。

**改动点（可选）**：

- `models/entities.py`：`QuizQuestion` 增加 `source_sentence: str = ""`
  （旧缓存为空，回退 `prompt`）；
- `services/prompts.py`：出题 prompt 要求为每题返回原文依据句；
- `gui/reading_quiz_dialog.py`：结果页对 `grammar` 错因显示「解析原句」按钮；
- 复用 `SentenceService`，弹窗形式展示（可抽出 `SentenceCard` 控件，
  阅读页与检测弹窗共用）；
- `services/quiz_insights.py` / `weekly_review_service.py`：
  汇总 `grammar` 错因次数与高频语法点；
- 文档更新。

**验收**：

- 检测结果页能从语法错题打开原句解析；
- 旧检测没有 `source_sentence` 时不显示按钮，不报错；
- 周复盘能看到语法错因统计。

**风险**：触碰阅读检测 AI 契约与旧缓存 → 必须做向后兼容与全量回归；
因此放在首版之后，单独排期。

---

## 6. 测试计划

### 6.1 分阶段测试（默认）

按 `AGENT.md` 的测试策略，每个里程碑只跑相关文件：

| 阶段 | 命令 |
|---|---|
| PG1 | `uv run pytest -q tests/test_english_learner_storage.py tests/test_english_learner_export.py` |
| PG2 | `uv run pytest -q tests/test_english_learner_selection.py tests/test_english_learner_reader.py tests/test_english_learner_gui_smoke.py` |
| PG3 | `uv run pytest -q tests/test_english_learner_phrase_service.py tests/test_english_learner_reader.py tests/test_english_learner_explanation_panel.py tests/test_english_learner_vocabulary_page.py` |
| PG4 | `uv run pytest -q tests/test_english_learner_sentence_service.py tests/test_english_learner_reader.py tests/test_english_learner_explanation_panel.py tests/test_english_learner_storage.py` |
| PG5 | `uv run pytest -q tests/test_english_learner_vocabulary_page.py tests/test_english_learner_review_page.py tests/test_english_learner_review_plan.py tests/test_english_learner_recall.py tests/test_english_learner_stats_page.py` |

静态检查每阶段都跑：

```bash
uv run ruff check src/english_learner tests
uv run ruff format --check src/english_learner tests
```

### 6.2 必须跑全量的节点

以下改动属于跨模块契约，**PG5 收尾时必须跑全量**：

- schema 迁移（PG1）；
- `words` 表新增列、导出结构变化（PG1 / PG5）；
- `AppContext` 组装变化（PG3 / PG4）；
- AI prompt 契约变化（PG3 / PG4）；
- 阅读页导航 / 页面栈无变化，但阅读页状态机变化较大（PG3 / PG4）。

```bash
uv run pytest -q
```

> 本机 Qt offscreen 退出阶段偶发返回 127，用例仍全部通过；看输出，不要只看退出码。

### 6.3 建议新增的测试文件

- `tests/test_english_learner_selection.py`
- `tests/test_english_learner_phrase_service.py`
- `tests/test_english_learner_sentence_service.py`
- `tests/test_english_learner_explanation_panel.py`

### 6.4 手工验收清单

1. 备份 `%APPDATA%\EnglishLearner\data.db`，用旧库启动，确认自动升级到 v11；
2. 打开今日文章，拖选 `give up` 一类短语 → 查短语 → 卡片字段完整；
3. 加入生词本 → 正文高亮 → 重启应用 → 高亮仍在；
4. 再查同一短语 → `ai_calls` 不新增（缓存命中）；
5. 换一句语境查同一短语 → 出现「按本句重查」，点击后释义更新；
6. 拖选整句 → 解析句子 → 字段完整；重复打开 0 token；
7. 切「换一篇」→ 旧句子解析随文章级联删除；
8. 生词本筛选 / 搜索 / 排序 / 编辑短语释义；
9. 复习到短语 → 自动看词回忆，无拼写框、无发音按钮；
10. 统计页「累计生词」包含短语，文案不误导；
11. 设置页导出 JSON / CSV → 含 `sentence_notes`、`words.kind / extra`；
12. 低调主题下工具条 / 解析卡按钮为英文，颜色正确；
13. 断网查短语 / 解析句子 → 中文错误提示，可重试，不崩溃；
14. 关闭窗口时正在解析 → 线程正常退出，无卡死。

---

## 7. 文档与收尾

每个里程碑完成后：

1. 更新 `docs/english_learner/PROGRESS.md` 看板状态与当前基线；
2. 在 `docs/english_learner/HISTORY.md` 追加交付记录（细节不要堆回 PROGRESS）；
3. 在 `docs/english_learner/ARCHITECTURE.md` 增加对应小节：
   - `6.x 选区识别与短语/句子卡`；
   - `6.x schema v11：words.kind 与 sentence_notes`；
4. 如新增按钮文案，补 `gui/i18n.py` 的 `BUTTON_EN`；
5. 如新增 QSS，颜色只用 `theme.py` 占位符，跑主题测试；
6. 若 PG6 涉及检测契约，补 `AI_TASKS.md` 与 `TECH_DEBT.md` 说明。

---

## 8. 风险与开放问题

### 8.1 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| AI 短语 / 句子解析质量不稳定 | 卡片内容不可用 | 强约束 JSON + 必填字段校验 + 缓存 + 重试 + 「按本句重查」 |
| token 成本上升 | 用户等待 / 费用 | 只手动触发、按短语 / 句子缓存、`max_tokens` 上限、句子 90s 超时 |
| 双击与拖选冲突 | 误弹工具条 | 单词选区不显示工具条；双击回归测试 |
| 短语进入 SRS 后题型不适配 | 复习卡空白 / 泄题 | 拼写回退看词；语境复习跳过；隐藏发音 |
| schema / 导出联动 | 旧库升级失败、导出缺表 | v10→v11 迁移测试、全量回归、导出计数断言 |
| 高亮重叠 | 短语与单词高亮叠加 | 允许重叠但加测试；如视觉不可接受，后续做区间合并 |
| 低调主题 / i18n 遗漏 | 深色下按钮中文或颜色错 | `BUTTON_EN` + QSS 占位符 + 主题测试 |
| 打包遗漏 | exe 启动失败 | 首版不加新页面模块；发版前按现有流程冒烟 |

### 8.2 待确认问题

1. **短语是否计入「累计生词」？**
   建议计入，文案改为「生词 / 短语」或统一叫「词汇」；不做单独计数。
2. **句子解析是否需要收藏 / 笔记列表？**
   首版只按文章缓存，不做跨文章列表；后续可加「语法笔记」页。
3. **是否需要右键菜单作为第二入口？**
   首版只做浮条；右键菜单等真实使用反馈后再加。
4. **短语上限 6 个词是否合适？**
   先用 6，作为 `selection.py` 常量，方便调整。
5. **PG6 是否首版就做？**
   建议不做；先验证 PG1~PG5 的真实使用频率，再决定是否触碰阅读检测契约。
6. **句子解析是否注入学习者记忆？**
   建议注入 `level + errors`，帮助模型选择讲解深度；空数据时 prompt 与不注入
   逐字节一致，便于回归。

---

## 9. 首版验收总清单

- [ ] schema v11 迁移通过，旧库无损；
- [ ] 拖选 2~6 词 → 查短语；拖选整句 → 解析句子；
- [ ] 双击单词行为与改动前一致；
- [ ] 短语卡字段完整，可加入生词本、可重查、可缓存；
- [ ] 句子卡字段完整，按文章缓存，重复打开 0 token；
- [ ] 短语在生词本 / 复习 / 统计 / 导出中不崩、不泄题、口径清楚；
- [ ] 所有 AI 调用走 `TaskSlot`，可取消、可收尾；
- [ ] 低调主题与英文字体正常，新按钮有英文；
- [ ] `ruff check` / `ruff format --check` 通过；
- [ ] PG5 收尾跑全量 `pytest` 通过；
- [ ] `PROGRESS.md` / `HISTORY.md` / `ARCHITECTURE.md` 已更新。
