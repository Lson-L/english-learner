# py-learn 项目说明（给 AI Agent 的工程上下文）

> 本文件只放**长期有效**的工程约定。里程碑状态写 `PROGRESS.md`，交付细节写
> `HISTORY.md`，不要把历史流水账复制回这里。

## 项目是什么

`py-learn` 现在**只包含一个应用**：Daily English（每日英语），一个本地运行的
AI 英语学习桌面应用。

- 目录：`src/english_learner/`
- GUI：PySide6；AI：OpenAI 兼容接口；数据：SQLite + 本地 JSON 配置
- 产品闭环：配置 AI → 水平测评 → 每日文章 → 阅读划词 → 间隔重复复习

## 常用命令

```bash
uv sync                                      # 安装全部依赖（PySide6 是核心依赖）
uv run english-learner                       # 启动 GUI
uv run python -m english_learner             # 等价
uv run english-learner --reconfigure         # 强制重新配置 AI
uv run pytest -q
uv run ruff check src/english_learner tests
uv run ruff format src/english_learner tests
```

- 配置 / 日志 / 数据库都在 `%APPDATA%\EnglishLearner\`，**不在仓库内**。
- 想重演首次启动：删除 `%APPDATA%\EnglishLearner\config.json`，或加 `--reconfigure`。

## 会话开工协议

当用户说「完成本次开工计划」「开工」「继续 PG6」或类似短句时，**不要要求用户
再贴长指令**：

1. 读 `docs/english_learner/PROGRESS.md` 看板，确认当前基线与下一项；
2. 读 PROGRESS 指定的当前计划文档（当前为 `PHRASE_GRAMMAR.md`），取第一个
   未完成项，按任务卡的改动点与验收执行；`AI_TASKS.md` / `M7_REAL_TEXT.md`
   只作历史 / 可选参考，除非 PROGRESS 明确指向；
3. 默认一次只做一项：完成、跑测试、汇报后停下，等用户说「继续」再做下一个；
4. 收尾更新 PROGRESS 看板，并在 HISTORY.md 追加交付记录；
5. 任务卡与代码现状不符、或需要扩大范围时，先停下说明差异，不要静默改计划。

## 文档索引（按需阅读，避免污染上下文）

- `docs/english_learner/PROGRESS.md`：**每个会话唯一必读**。当前阶段、基线、
  下一项与快速开始；
- `docs/english_learner/ARCHITECTURE.md`：**按需**。文件地图 + 关键实现与踩坑；
  改 AI 客户端、存储、阅读检测、导出等模块前定向读对应小节；
- `docs/english_learner/TECH_DEBT.md`：**按需**。已知问题与技术债；
- `docs/english_learner/PHRASE_GRAMMAR.md`：**当前执行计划**（PG1 ~ PG6）；
- `docs/english_learner/AI_TASKS.md`：**历史排期参考**（M5 / M6.4~M6.7），
  当前执行以 PROGRESS 指向的计划为准；
- `docs/english_learner/M7_REAL_TEXT.md`：**可选排期**（M7.6 / M7.7），仅按需；
- `docs/english_learner/HISTORY.md`：**默认不读**。已完成项交付记录与旧任务书，
  只在排查历史决策时检索；
- `docs/english_learner/PRODUCT.md`：产品定位、MVP 范围、已确认决策。

## 硬性约定

1. **分层**：`gui/` 只放 PySide6 视图；`services/` 是纯 Python，**禁止 import PySide6**，
   保证可单测；`storage/` 只写 SQL；`models/` 放 dataclass。
2. **线程**：所有 AI / 网络调用必须放进 `gui.workers.TaskWorker`（QThread），
   绝不能在 UI 线程直接调用。新代码优先用 `gui.workers.TaskSlot` 包装：
   由槽位统一持有线程、忙闲配对、取消与回收，不要在页面里手写 `_worker`
   生命周期；确实只需 `finished` 的后台任务才可以自己持有裸 `TaskWorker`。
3. **配置状态机**：任何字段改动都会让“连接测试通过”失效；未测试通过不允许进入下一步。
4. **AI 客户端**：只支持 OpenAI 兼容协议 + 自定义 `base_url`；异常统一翻译成
   `AIError`（中文 message + hint），不要把 SDK 原始异常抛给界面。
5. **数据访问**：SQLite 标准库 `sqlite3` + 手写 SQL，不引入 ORM。
6. **缓存优先**：查词释义、每日文章必须落库缓存，重复操作不再消耗 token。
7. **代码风格**：中文注释 / docstring；必要时用 Java 概念做类比；作者署名 `lson`；
   `@dataclass`；行宽 100，ruff 必须通过。
8. **页面导航**：`main_window.py` 中页面栈顺序与侧边栏按钮索引硬绑定
   （今日 0 / 阅读 1 / 生词本 2 / 复习 3 / 统计 4 / 设置 5），加页面两处一起改。
9. **字体**：所有英文（界面、正文、测评、释义卡）的外观只由 `gui/fonts.py` 的
   字体链 + 全局 QSS 的 `*` 规则决定，新控件**不要**单独设 `font-family`
   （中文靠字体链回退到雅黑）。唯一例外是 QTextDocument 类控件（文章正文），
   必须调 `ArticleView.set_english_font(key)`。可选字体见 `ENGLISH_FONT_CHOICES`。
10. **AI 调用记录**：每次 AI 调用都要带 `task` 标签（`complete/complete_json(..., task="查词")`）；
    记录统一在 `AIClient` 内写 `ai_calls`，业务层不要自己插表。表里只存
    token/耗时/错误等元数据，**禁止**写入 prompt 或模型回复全文。
11. **类设计（职责清晰，避免上帝类 / 超大类）**：
    - 一个类只承担一件明确的事，能用一句话说清职责；类名、文件名、所在层要能
      直接对应职责（如 `SelectionToolbar` 只负责浮条展示与发信号）。
    - **禁止上帝类**：不要把所有状态、线程、SQL、AI 请求、界面定位塞进同一个类；
      跨领域的协作通过组合（持有小对象）、回调或信号解耦。
    - **禁止超大类**：单个类的**有效代码行**（去掉空行、纯注释）原则上不超过
      **700 行**；500~700 行为观察区，若出现两个以上不相关职责、或方法数超过
      约 30，仍应拆分；超过 700 行必须先拆分，才能继续加新职责。计算行数时
      不要把 docstring / 注释算进去，但也不要用“多写注释把类撑大”来规避。
    - 拆分方向：纯逻辑抽到 `services/`、控件抽到 `gui/widgets/`、流程协调抽到
      独立 controller；不要用“mixin 堆叠”掩盖职责膨胀。
    - 页面类（`gui/pages/*.py`）可以接近上限，但只负责页面级装配与生命周期；
      可复用的交互流程（如选区 → 浮条 → 解析卡）应抽成独立 controller，
      页面通过窄接口调用。
    - 新增功能时先问“这段逻辑属于哪一层、哪个类”，再动手；发现现有类因新需求
      明显膨胀时，拆分是本次改动的一部分，不能留到以后。

## 测试策略（默认不跑全量）

**不要每次改动都跑全量 `pytest`**，默认只跑与本次改动相关的测试文件。

- **纯文档 / 文案 / 颜色 / QSS 调整**：只跑 `ruff check` + `ruff format --check`，
  不必跑 `pytest`；
- **单模块逻辑改动**：只跑对应测试，例如阅读页 → `test_english_learner_reader.py`，
  主题 → `test_english_learner_theme.py`，统计 → `test_english_learner_stats_page.py`
  + `test_english_learner_stats_overview.py`，阅读检测 → `test_english_learner_reading_quiz.py`
  + `test_english_learner_feedback.py` + `test_english_learner_level_estimator.py`，
  AI 客户端 → `test_english_learner_ai_client.py` + `test_english_learner_ai_usage.py`；
- **才需要跑全量**：用户明确要求；改动涉及数据库 schema / 迁移、AI 协议、
  `AppContext` 组装、页面导航索引、全局主题模板、导出 / 导入等跨模块契约；
  或准备发版前；
- 不确定该跑哪些时，先跑最相关的 1~2 个测试文件；**不要默认退回全量**；
- 汇报和提交信息里**只写实际跑过的测试**：没跑全量就不要写“全量 N passed”。

## 环境注意

- Python 3.13，Windows 10。
- `openai` SDK 是 **3.55**（不是 1.x），内部依赖 `httpx2`；测试里构造 HTTP 响应
  用 `import httpx2`。
- offscreen GUI 测试（`QT_QPA_PLATFORM=offscreen`）没有字体库，截图里文字是方框，
  属于环境限制；它只用于验证控件能构造。
- 用户未明确要求时，不要执行耗时的打包 / 构建；Python 改动按上面的测试策略执行，
  静态检查用 `ruff`。

## 当前状态

- 唯一看板：`docs/english_learner/PROGRESS.md`（本文件不复制里程碑列表）。
- 当前阶段：PG1 ~ PG5 已完成，PG6 可选；SQLite schema **v11**；
  全量 `pytest` 通过（939 个用例，2026-12-14）。
- 当前执行计划：`docs/english_learner/PHRASE_GRAMMAR.md`。
