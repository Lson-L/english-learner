# Daily English 历史归档

> 这里保存已完成里程碑的交付记录、验证记录与旧任务书，**默认不需要阅读**。
> 排查“以前为什么这么改 / 当时验证了什么”时再按标题检索。
> 当前状态与下一步见 [PROGRESS.md](PROGRESS.md)，按需阅读 [ARCHITECTURE.md](ARCHITECTURE.md) 与 [TECH_DEBT.md](TECH_DEBT.md)。
> 早期外部验收报告 `VERIFICATION_M3.9~M3.11.md` 已从仓库移除，结论摘要保留在本文。

## 里程碑交付记录（原 PROGRESS 第 1 节后半）

M0 结束时，应用可以：启动 → 强制配置 AI → 真实请求测试 → 保存配置 →
进入带 5 个页面的主窗口。

M1 结束时，应用可以走完**首次使用与每日阅读闭环**：
启动 → 配置 AI → 摸底测评（或手动选级）→ 首页显示等级/词汇量/连续天数 →
阅读页生成今日文章（落库缓存）→ 双击单词看语境释义（查词缓存）→
加入生词本并永久高亮 → 重启后文章与高亮仍在。生词本列表与 SM-2 复习留到 M2。

M1.5 追加：阅读页「调整难度」按钮。用户写一句阅读感受（或点快捷选项），
AI 结合当前等级、今日文章和今日生词重新定级，并按新等级 + 反馈重写今日文章；
今日生词会尽量复用，但流畅优先、不强制。旧文章的高亮会被清除，生词本保留。

M2 结束时，产品闭环第一次完整可走：
今日页显示「到期 N 词」→ 点「开始复习」进入卡片复习（空格翻面、1~4 评分）→
复习记录落 `review_logs`、`daily_stats.reviews_done` +1、打卡更新；
生词本页支持全部/未复习/学习中/已掌握筛选、关键词搜索、修改中英文释义、删除；
复习完全本地化，断网 / AI 不可用也能正常进行。首页「今日待复习」改为按
`due_date <= 今天` 统计。

M3 核心项完成（2026-11-19）：

- **数据导出**：设置页可导出 JSON（完整快照）或 CSV（当时七张表各一个文件，
  `utf-8-sig`，Excel 直接打开；M3.8 起为八张表）；导出在 TaskWorker 里执行；
- **API Key 加密**：Windows DPAPI（与当前用户绑定），旧明文配置可直接读取；
- **请求可取消**：`TaskWorker` 增加协作式取消与 `cancelled` 信号，
  关闭窗口时先取消并等待，避免 QThread 销毁警告；
- **错误分类**：`AIError` 增加 `kind / retryable / is_offline`，
  网络、超时、429、5xx 标记可重试；界面补充“复习离线可用”的提示；
- **生词本增强**：排序（最新/最早/字母/到期日）、批量删除、
  未保存释义的脏检查（切页、切筛选、关闭窗口都会提示）；
- **性能**：大列表刷新时暂停表格重绘、复习队列上限 200、导出不阻塞 UI。

深色模式与安装器 / 自动更新列为可选 M4，尚未实现。

M3.5 完成（2026-11-19）：

- **生词按原形入库**：查词时由 AI 判断词典原形（went→go），`words.lemma` 存原形，
  `words.display_form` 保留文章中的形态；新增 `word_forms` 词形缓存，
  同一词形第二次查询直接命中、不再调用 AI；
- **AI 记忆方法**：查词时一并生成 `mnemonic` 写入词库，阅读释义卡、生词本详情、
  复习答案页都会展示；老词条可在生词本详情点「AI 生成记忆方法」补生成；
- **复习求助**：复习时点「忘记 / 模糊」会弹出原因框（快捷原因 + 自由文本），
  AI 结合原因给出针对性建议并更新记忆方法；用户也可跳过 AI 直接记录评分，
  离线时复习不受影响；原因与建议写入 `review_logs.note / advice`；
- **数据库升级**：schema v1 → v2（`words.mnemonic`、`review_logs.note/advice`、
  `word_forms` 表），原地 `ALTER TABLE`，旧数据保留；
- **换一篇带上下文**：用户在「换一篇」里写了提示词时，请求会附带当前文章
  （标题、等级、主题、正文），便于理解“这个话题 / 这种结构”等指代；
  没写提示词时不带原文。

M3.6 完成（2026-11-19）：

- **阅读器布局**：移除右侧固定释义栏，正文占满整页；
- **悬浮释义卡**：双击单词后在词旁浮出 380px 卡片（带阴影、可滚动、带关闭按钮），
  点击正文 / 滚动 / 按 Esc / 切页都会收起；卡片始终夹在页面可视范围内。

M3.7 完成（2026-11-19）：

- **查词不再等于加入生词本**：`words` 新增 `in_vocabulary` 标记；双击只写查词缓存，
  必须点「加入生词本」才进入生词本、复习队列和首页统计；
- **生词本右侧排版**：详情内容放进滚动区，字段多或窗口矮时不再重叠/挤压；
- 数据库 schema v2 → v3，升级前的旧词统一保留为“已加入”（无法区分历史行为，
  宁可保留也不误删），新查词默认只进缓存。

M3.8 完成（2026-11-19）：

- **阅读完成入口**：阅读页标题栏新增「阅读完成」主按钮；已有当天检测结果时
  自动变为「查看答题结果」；
- **AI 出题**：按当天文章出 5 道单选题（主旨 / 细节 / 推断 / 语境词义），
  题目与解析落库缓存，同一篇文章只出一次题，重开不重复消耗 token；
- **答题与讲评**：弹窗内逐题选择后提交；客观题本地判分，AI 返回逐题中文解析、
  总评与新等级建议；结果页展示得分、正确率、等级变化和每题解析；
- **大屏答题**：弹窗带最大化按钮，并支持 F11 全屏 / Esc 退出全屏，
  题目与解析区随窗口自动铺满；
- **动态调级**：每次最多调整一档；全对至少升一档、答对不到一半至少降一档，
  其余尊重 AI 建议；调级结果写回 `profile`；
- **失败兜底**：出题/讲评失败都可重试，题目缓存保留；讲评失败时画像与题目
  状态都不改，不会出现“等级变了但没有结果”；
- **数据库升级**：schema v3 → v4，新增 `reading_quizzes` 表
  （`article_id` 唯一，文章替换时级联删除）；导出与 CSV 同步包含该表。

M3.9 第一阶段完成（2026-11-19）——让阅读检测更像“测评”，而不是“五道对错题”：

- **混合难度出题**：5 道选择题按“2 题当前等级 + 1 题低一档 + 1 题高一档 +
  1 题高两档”生成，每题带 `skill`（主旨/细节/推断/词汇/语法）和
  `difficulty`（A2/B1/B2/C1）；高难度题用来探上限，低难度题排查粗心；
- **英文短答**：额外 1 道短答题，要求写 1~2 句；选择题本地判分，短答由 AI
  给 0/1 分，补充“主动产出”信号；
- **错因归因**：AI 对每题返回 `error_types`
  （vocabulary / inference / detail / main_idea / grammar / careless / unknown），
  结果页对错题展示“错因”；
- **用户自评**：提交前可选择“这篇读起来：轻松 / 刚好 / 吃力”，作为弱证据；
- **本地证据评分**：按题目难度加权（答对高难度加分更多、答错低难度扣分更多），
  形成 -1~+1 的证据强度；AI 建议与本地证据同向才走，强证据可压过矛盾建议；
- **连续证据策略**：升级需要连续 2 次向上证据，第一次只记录
  `pending_level / pending_count`；降级立即生效；结果页明确显示
  “保持 B1 · 建议升到 B2（1/2）”；
- **数据库升级**：schema v4 → v5（`profile.pending_level/pending_count`；
  `reading_quizzes` 增加短答、错因、自评、建议等级、待定状态、证据强度）；
- **导出**：JSON / CSV 同步包含新增字段。

M3.10 完成（2026-11-19）——生词本回显复习求助：

- 复习时点「忘记 / 模糊」，在弹窗里写的原因（`review_logs.note`）和点
  「请 AI 帮我记」得到的建议（`review_logs.advice`）此前只落库、界面看不到；
- 生词本右侧详情新增「复习求助记录」区块，按时间倒序展示最近 5 条，
  每条带时间、评分档位（忘记 / 模糊）、「我的输入」和「AI 帮记」；
- 没有原因/建议的普通评分记录（认识 / 太简单）不展示；超过 5 条时提示
  “更早的 N 次求助已省略”；
- 数据仍只存 `review_logs`，不新增表/列，导出行为不变；
- 外部验收：两轮 GLM-5，**复用同一 session**，最终无 P0/P1/P2；详见
  `VERIFICATION_M3.10.md`（已移除）。

M3.11（Phase 2 / Phase 3）完成（2026-11-19）——把“单次检测调级”升级为“长期、可置信的水平估计”：

**Phase 2：本地证据模型 + 置信度**

- **等级证据表**：新增 `level_evidence`（题目级观测 `observations_json`、后验、
  置信度、错因、耗时等）；文章替换/检测被级联删除时证据仍保留（`quiz_id` 置空）；
- **本地后验**：`services/level_estimator.py` 用逻辑斯蒂模型
  `P(correct | L, d) = 1/(1+exp(k*(index(d)-index(L))))` 计算 A2/B1/B2/C1 后验；
  先验锚定当前等级，历史证据按 0.75 衰减回放最近 5 次；
- **置信度与决策**：只在“当前 ±1 档”窗口内取后验峰值；置信度 < 0.6 时保持当前等级；
  升级仍需连续两次向上证据，降级立即生效；
- **弱证据**：AI 盲评等级（权重 0.5）、自评（0.25）、按 CEFR 词档聚合的复习正确率
  （最多 0.8）都只作为弱观测；查词时 AI 顺带标注 `words.cefr_band`；
- **历史趋势**：讲评 prompt 附带最近 8 次检测摘要与难度/技能正确率；今日页显示
  近 4 周等级记录；结果页显示「B1（置信度 0.62）」与四档后验分布。

**Phase 3：自适应出题与更强诊断**

- **两阶段自适应**：第一轮 3 道当前等级题；答对 ≥ 2 道往上一档、否则往下一档，
  再出 2 道边界选择题 + 2 道产出题（多一次出题调用）；
- **题目审核**：每次出题后增加审核 pass，明确不合格的题丢弃并重出；
- **更强产出信号**：短答 + 句子改写/翻译各 1 道，评分固定「内容 / 语法 / 词汇」；
- **盲评与防作弊**：等级评估与讲评分两次调用，盲评 prompt 不含当前等级；
  选项顺序随机打乱并重映射正确答案；同一天只允许一次正式检测，
  换文章后的第二次检测自动进入练习模式（不写画像、不写证据）；
- **每周复盘**：今日页新增「本周复盘」，AI 汇总检测/生词/复习数据，
  只给建议；用户点「应用建议等级」后才写回画像，同一周结果缓存；
- **数据库升级**：schema v5 → v6（profile 置信度/原因；words.cefr_band；
  reading_quizzes 多产出题/后验/练习模式/阶段；新增 level_evidence、weekly_reviews）；
- **测试**：273 passed（新增估计器、自适应、盲评、练习模式、每周复盘、v5→v6 迁移等）；
- **外部验收**：见 `VERIFICATION_M3.11.md`（已移除）。

M3.12（AI 调用层与学习正确性修复）完成（2026-11-19）：

- **调用层稳定性**：`AIClient` 复用底层连接池并在退出时关闭；429/超时/5xx
  自动退避重试 1~2 次；所有业务调用显式设置 `max_tokens`；
  `finish_reason=length` 与空内容翻译成明确的中文错误；记录 token 用量与耗时；
- **JSON 能力缓存**：探测到网关不支持 `response_format` 后按 `(base_url, model)`
  记住，后续直接走普通模式，不再每次先发一次失败请求；
- **检测延迟**：正式检测的盲评与讲评并行执行；练习模式跳过盲评（其结果本就不参与决策）；
- **难度标签可信度**：第一轮难度本地强制回写为当前等级；第二轮选择题强制为边界等级，
  产出题收敛到“当前~边界”区间，模型自报 difficulty 不再直接污染 Rasch 后验；
- **答案键校验**：题目审核改为“审核模型独立作答 + 本地比对标注答案”，
  比只问“答案是否唯一”更容易发现答案键标错；
- **产出题漏评分**：AI 漏给 `production_scores` 时带原因重试一次；仍缺失则标记
  `scored=False`，不进入等级证据/历史统计，界面显示“AI 未评分”，不再静默算 0 分；
- **调级一致性**：阅读反馈调级增加 ±1 档 clamp 与方向兜底（说“太难”不允许升级，
  说“太简单”不允许降级），避免 C1 一次被打到 A2；
- **生成端闭环**：最近正确率低的技能进入出题 prompt；画像薄弱点作为软提示进入文章 prompt；
  文章/出题重试时把上次校验失败原因喂回模型；目标词校验接受常见词形变化；
- **查词语境**：命中缓存但句子不同时提示“这条释义来自另一句”，并提供「按本句重查」，
  避免多义词一直显示旧语境义；
- **清理**：文章 prompt 不再要求未被使用的 `glossary`；移除设置页中实际不生效的温度控件；
- **测试**：283 passed；外部验收报告已随文档整理移除，结论见本文对应小节。

M3.13（网关兼容）完成（2026-11-19）：

- **opencode 网关**：`base_url` 域名命中 `opencode.ai` 时，`AIClient` 自动附加
  `x-opencode-session` 头（每个客户端实例生成一个 UUID 并复用），否则网关一律
  返回 400 `MissingSessionID`；其它服务商不附加，避免污染通用配置；
- **OpenAI 兼容地址**：opencode 的 OpenAI 兼容入口是
  `https://opencode.ai/inference/go/openai/v1`（`/inference/go/anthropic` 是
  Anthropic Messages 协议，本项目用 OpenAI SDK，请求 `/chat/completions` 会 404）；
- **404 提示**：错误文案补充“本项目只支持 OpenAI 协议，路径含 `/anthropic`
  需换成 OpenAI 兼容地址”，不再只提示补 `/v1`；
- **测试**：新增会话头、域名匹配、非 opencode 地址不附加等用例。

M3.14（测评答题体验）完成（2026-11-19）：

- **“不知道”选项**：每道选择题在 A~D 后追加「E. 不知道」，用户不用再靠瞎猜；
  新增作答下标 `UNKNOWN_ANSWER = -2`，与 `-1`（未作答）区分；本地计分时
  “不知道”按答错处理，但 Prompt 里会明确标注，便于 AI 区分“真不会”和“跳过”；
- **每题补充说明**：选择题选项下方增加一行选填输入框（例如“题目里的单词不认识”），
  按题目下标随 `AnswerSheet.comprehension_notes / vocabulary_notes` 一起交给 AI；
  只作为判断薄弱点、区分“词汇不认识”与“题意没读懂”的参考，不参与本地计分；
- **选择题必答**：提交前统计 `checkedId() == -1` 的题数，有未作答时提示
  “不会就选「不知道」”并阻止提交；翻译题仍可留空；
- **Prompt**：`_format_questions` 输出“用户答案：不知道 / 未作答”和
  “用户补充：…”，`PROMPT_VERSION` 升到 `m3-14`；
- **测试**：288 passed（新增不知道计分、Prompt 标注、空答与 GUI 必答拦截等用例）。

M3.15（AI 调用记录与日志查看）完成（2026-11-19）：

- **调用记录落库**：新增 `ai_calls` 表（schema v6 → v7）。`AIClient` 在每次真实
  HTTP 尝试后记录：时间、任务名、模型、base_url、JSON 模式、第几次尝试、
  输入/输出/总 token、耗时、成功与否、错误分类与错误摘要；不保存提示词与模型回复。
  重试和 `response_format` 降级会各占一行，token 统计按真实请求数计费；
- **任务标注**：`complete / complete_json` 新增 `task` 参数（默认空），
  测评、每日文章、查词、记忆方法、阅读反馈调级、阅读检测（第一轮/第二轮出题、
  题目审核、讲评、盲评）、复习求助、每周复盘、连接测试都传入稳定任务名；
- **记录不阻断业务**：记录通过 `AICallRecorder` 协议注入（`AppContext.client()`
  自动接 `db.ai_calls`），仓库抛异常只写 debug 日志，不影响 AI 结果；
  网关不返回 `usage` 时 token 记为 NULL，统计时被 SUM 忽略、界面显示 “—”；
- **设置页**：新增「AI 使用与日志」卡片，显示今日/累计调用次数与 token，
  入口「查看调用记录…」「查看运行日志…」；切回设置页自动刷新摘要；
- **调用记录弹窗**：今天 / 近 7 天 / 近 30 天 / 全部；调用次数、失败数、
  输入/输出/总 token、平均耗时；按任务聚合（哪类操作最费 token）；
  最近 500 条明细，可按任务筛选、只看失败、悬停看错误详情；支持清空记录；
- **日志查看器**：应用内读取 `logs/app.log` 与轮转备份（最新在前），
  只显示末尾 256 KB，支持关键字逐行筛选、手动刷新与 3 秒自动刷新；
  「打开日志目录」保留系统文件管理器入口；实现放在 `services/log_files.py`（可单测）；
- **导出同步**：JSON 快照与 CSV 分表增加 `ai_calls`（第十一张表）；
- **布局修正**：汇总区改为单行 6 个指标（22px），内容放进滚动区；
  窗口压到最小高度时不再把汇总数字压成细条，表格改用收敛 sizeHint 的
  `_CompactTable`，正常高度仍可拉伸铺满；
- **测试**：314 passed（新增仓库汇总/筛选、客户端成功/失败/重试/截断/仓库异常、
  日志尾部读取与轮转排序、用量弹窗与日志查看器 offscreen、设置页摘要等用例），
  `ruff check` 与 `ruff format --check` 通过。

M3.16（复习拼写回忆）完成（2026-11-19）：

- **目标**：原来的复习只能“看词回忆”（再认），新增“拼写回忆”（主动产出），
  帮助用户真正记住拼写；默认仍保持看词回忆，模式可随时切换；
- **判分服务**：新增 `services/recall.py`，纯函数、不依赖 PySide6 / AI。
  归一化忽略大小写、首尾空白、连续空白与首尾标点；同时接受 `lemma` 与
  `display_form`（文中 went、原形 go 都算对）；编辑距离 1 判为“差一点”
  （仅 3 个字母以上启用），只给建议评分，不自动改 SM-2；
- **题面生成**：优先中文释义 + AI 例句，例句没出现目标词时退回文章原句；
  用单词边界把目标词替换成 `____`，避免把 go 挖进 good / going；
  释义里如果带了英文原词也会挖掉。短语（含空格）或缺少释义的词自动回退到
  看词回忆，不强行出拼写题；
- **复习页**：顶部新增「复习模式」下拉框（看词回忆 / 拼写回忆），选择写入
  `config.json` 的 `ui.review_mode`，会话进行中禁用切换。拼写正面只给释义、
  词性和挖空例句，原词 / 原形 / 音标 / 原文全部隐藏；输入英文后回车判分，
  显示正确 / 差一点 / 不对与标准答案，再出现原来的 1~4 评分栏，
  评分提示给出建议档位但最终由用户确认；
- **快捷键**：拼写输入阶段禁用全部 QShortcut，否则空格、回车和数字键会被
  快捷键抢走；判分翻面后恢复。跳过输入按钮直接看答案，不计作答、不给建议；
- **偏好兼容**：`UiConfig` 新增 `review_mode`（默认 `recognition`，非法值回退）；
  设置页改英文字体时改用 `dataclasses.replace`，不会冲掉复习模式；
- **测试**：341 passed（新增判分归一化/词形/编辑距离/挖空边界、拼写模式切换与
  持久化、正确/差一点/错误/跳过/短语回退/快捷键状态、UiConfig 回退与设置页
  保留偏好等用例），`ruff check` 与 `ruff format --check` 通过。

M3.17（阅读检测产出题改为英译中）完成（2026-11-19）：

- **产品目标**：阅读检测的输入题不再要求学习者用英文短答或改写，统一改成
  「从原文选一句英文 → 翻译成中文」，只检验阅读理解，不练英语写作；
- **出题**：第二轮仍出 2 道边界选择题，另出 2 道英译中题
  （`kind=short`、`skill=translation`）。第 1 道选关键信息/主旨句，
  第 2 道选含指代、转折、因果等逻辑关系的句子；题面要求直接引用原文，
  长度 12~35 个英文单词，`reference_answer` 必须是中文参考翻译；
- **校验**：`parse_stage_two_questions()` 强制产出题 `skill=translation`，
  并要求题面明确出现“中文 / Chinese”；模型退回英文短答/改写时判不合格并
  带原因重试，避免用户重新开始练写作；
- **讲评**：英译中题按「理解准确 / 中文通顺」评分：准确传达原句意思给 1；
  关键词义、指代、否定或逻辑关系译错/漏译/译反给 0；不要求逐字直译，
  不因中文文采扣分。旧缓存里的英文短答/改写仍按「内容 / 语法 / 词汇」评分；
- **兼容**：新增 `QuizQuestion.is_translation`（skill=translation 且题面要求
  译成中文），UI、讲评、盲评、错因统计共用这一个判断；旧缓存题目继续按
  原标签展示与评分，不需要迁移数据库；
- **技能统计**：英译中单独进入 `translation` 技能桶；薄弱技能提示会过滤
  `translation/writing/rewrite` 等产出题专用技能，避免让选择题去“覆盖”它们；
  错因统一记 `translation`，结果页显示「英译中理解偏差」；
- **UI**：第二轮标题、提示、输入框 placeholder、提交校验、结果卡片全部改为
  中文译文口径（“你的译文 / 参考翻译”）；旧题仍显示“短答 / 句子改写”；
- **摸底测评同步**：A2 套原来唯一一道“中译英”改成英译中（原文选句），
  测评评分说明也改为重点看理解准确度；全应用不再出现要求写英文的输入题；
- **测试**：349 passed（新增英译中出题/解析/拒绝英文产出、讲评 rubric、
  薄弱技能过滤、弹窗中英译中占位符与旧题兼容等用例），
  `ruff check` 与 `ruff format --check` 通过。

M5.1（复习证据落库）完成（2026-11-20）：

- **目标**：让 `review_logs` 记录“用户写了什么、判得对不对”，为拼写正确率统计与
  M5.2 学习者记忆提供数据源，关闭 `TECH_DEBT` 第 57 条；
- **schema v8**：`review_logs` 增加 `answer_text / verdict / distance`，只加列；
  旧库在 `_apply_schema()` 的 `version < 8` 分支原地升级，旧记录保持空串 / 0；
- **实体与仓库**：`ReviewLog` 增三个字段与 `from_row` / `to_params` 映射；
  `ReviewRepo.log()` 增参数与 INSERT 列，`distance` 负数归零；
- **服务**：`ReviewService.review()` 透传三个参数，**不参与 `schedule()`**；
  verdict 只允许 `correct / near / wrong / skipped`，常量 `VERDICT_*` 集中在
  `services/srs.py`，`recall.STATUS_*` 复用同一套字符串；非法值先抛
  `ValueError`，不会留下半截写入；
- **界面**：复习页只在拼写模式真正提交答案时写入 `correct / near / wrong`、
  用户原始输入与编辑距离；看词回忆、拼写跳过、短语回退统一写 `skipped`；
- **导出**：CSV 列同步三列，JSON 自动包含；旧文章 / 旧复习记录不受影响；
- **测试**：352 passed（新增 v7→v8 无损升级、证据落库不改调度、非法 verdict
  拒绝写入、看词 / 拼写正确 / 差一点 / 错误 / 跳过五条路径的证据断言、
  导出 JSON/CSV 新列断言），`ruff check` 与 `ruff format --check` 通过。
  另修正一处依赖真实日期的既有用例（`count_for_date` 改用 `today_str()`）；
- **外部验收**：静态审查第 1 轮通过，无 P0/P1/P2，仅 2 条 P3 观察
  （Repo 层 verdict 校验、`answer_text` 截断一致性）；报告保存在本地
  `verification/VERIFICATION_M5.1.md`，该目录已加入 `.gitignore`、不入库。

M5.2（学习者记忆 + 计划回流）完成（2026-11-20）：

- **目标**：每次 AI 调用前先知道“面对的是谁”——把已有学习数据压成 ≤200 token
  的本地摘要；把上周复盘重点回流成文章生成约束与本次复盘要交代的完成度；
- **新增 `services/learner_memory.py`**：`LearnerMemory` 冻结 DTO +
  `LearnerMemoryService.build()`，汇总等级 / 置信度 / 最近调级原因、
  测评画像薄弱点、近 7 天（今天 + 之前 6 天）错因 Top2（`level_evidence`）、
  反复评“忘记”的词（rating=1 且至少 2 次）、拼写错误最多的词
  （`verdict in wrong/near`）、到期积压词数、上一周复盘重点；
  不建表、0 次 AI 调用、不保存任何档案；
- **仓库**：`ReviewRepo.list_forgotten_words / list_misspelled_words`（均 join words、
  只统计已入生词本的词、按次数降序），`WordRepo.count_due`；verdict / rating
  由调用方传常量，SQL 里不散落字面量；
- **prompt**：`PROMPT_VERSION` 升到 `m5-2`；新增
  `build_learner_memory_block(memory, task)` 按任务过滤（文章 / 查词 / 复习求助），
  `MAX_MEMORY_CHARS = 280` 兜底截断；空记忆返回空串，四个 builder 的默认输出与
  注入前逐字节一致（快照用例）；
- **注入点**：`AppContext.learner_memory_service()` 生成 provider，
  传给 `ArticleService / DictionaryService / ReviewHelpService / ReadingQuizService`；
  记忆在后台线程的 service 方法内构建，失败由 `load_memory()` 吞掉并降级为空记忆；
  阅读检测不渲染整块，而是把 `error_types`（白名单技能）并入 `_weak_skills()`；
- **计划回流**：文章 prompt 新增 `learner_plan`（上周 focus，软约束）；
  每周复盘新增 `previous_focus`，要求 summary 说明上周计划完成度再调整本周 focus；
  `apply_suggestion()` 的“用户确认才改级”边界不变；
- **测试**：373 passed（新增 21 条：记忆汇总口径 / 7 天窗口含未来日期与跨年边界 /
  非技能错因过滤 / 任务过滤 / 截断 / 只有薄弱点时的任务过滤 / provider 异常降级 /
  空记忆 prompt 逐字节一致 / 文章记忆替换旧薄弱点行 / 查词与求助注入 /
  检测薄弱技能合并 / 每周复盘计划回流），`ruff check` 与 `ruff format --check` 通过；
- **外部验收**：3 轮静态审查通过，无 P0/P1/P2。第 1 轮发现 7 天窗口少减 1 天（P2，
  已改为含今天共 7 天并补边界用例），另采纳 2 条 P3（保留 `profile.weaknesses`、
  去重上周计划渲染）；第 2 轮补未来日期上界与跨年用例；第 3 轮收尾确认通过。
  遗留 3 条 P3 观察（`list_recent` 上限顺序、ISO 日期依赖、整块截断优先级），
  报告保存在本地 `verification/VERIFICATION_M5.2.md`，不入库。

M5.3（本地可测 i+1）完成（2026-11-20）：

- **目标**：把“模型自称 B1”变成“本地能验证这篇对你只难一点”——
  用静态词表算出文章的生词比例、句长与目标词覆盖，只记录 / 告警 / 展示，
  不参与改等级；先观察一周，再决定是否强制重试；
- **静态词表**：`assets/wordlists/ai_frequency.json`（3212 词，60.8KB，
  A1 484 / A2 739 / B1 894 / B2 783 / C1 312），由 AI 在开发期一次性生成并
  人工抽查，`{word: band}` 直接入库随程序分发；`scripts/generate_wordlist.py`
  保留为换网关时的复现脚本（当前网关长输出会被 `finish_reason=length` 截断）；
- **纯函数模块**：新增 `services/readability.py`：分词（缩写归一化 +
  常见屈折还原）、`ReadabilityMetrics`（词数 / 生词数 / 生词比例 / 平均与最长句长 /
  目标词总数与命中数 / 词表规模）、`ReadabilityThresholds` 宽松解析、
  `threshold_warnings()`；已知词 = 词表 + `in_vocabulary = 1` 或
  `interval_days >= 30`（`WordRepo.list_known_lemmas(30)`，阈值由调用方传入）；
- **schema**：`articles.metrics_json`（`''` = 旧文章无指标）。M5.1 已发布 v8，
  因此该列用幂等 `_add_column` 在每次启动补齐，不放在 `version < 8` 分支；
  旧库升级不丢文章，旧文章 `metrics` 读成 None；
- **生成流程**：`ArticleService.generate_article()` 校验通过后调用 `_analyze()`
  计算并记录指标；`config.json` 新增 `readability` 段
  （`enabled / retry_enabled / max_unknown_ratio / max_avg_sentence_len`），
  默认只记录，开启 `retry_enabled` 后超阈值带 `repair_note` 走现有第二次尝试
  （最坏 +1 次同类调用，不新增任务标签）；`ConfigStore.save()` 改为保留未知段；
- **宽容规则**：词表缺失 / 小于 500 词时阈值放宽 1.5 倍，正文少于 40 词不告警；
  指标不参与等级与 SRS 调度；
- **界面与导出**：阅读页 meta 行显示 `生词 X% · 目标词 N 个`，超阈值追加
  “偏难”，旧文章无指标时整段不显示；JSON 快照包含 `metrics` 对象，
  `articles.csv` 增加 `metrics` 列；
- **测试**：414 passed（新增 41 条：分词与屈折、生词比例 / 句长 / 目标词覆盖、
  阈值默认与夹取、词表缺失 / 过小宽容、指标序列化、词表读取与分发文件校验、
  文章生成落库指标 / 关闭指标 / 默认不重试 / 开启重试带偏难原因 /
  已掌握词不计生词、v8 旧库幂等补列、导出 JSON 与 CSV、
  阅读页展示 / 偏难标记 / 旧文章兼容、配置段读写与保留），
  `ruff check` 与 `ruff format --check` 通过；
- **外部验收**：3 轮静态审查。第 1 轮 1×P1（词表缺 to/is/was 等功能词，
  生词率虚高）+ 3×P2（重试丢第一篇、阅读反馈路径不读配置、字符串 "false"
  解析成 True）+ 2×P3；第 2 轮 4×P3（脚本可复现性、残余词表缺口、
  save_ui/save_readability 未清理明文、目标词覆盖口径）；第 3 轮新发现 1×P2
  （三个 save 方法直接删扁平配置导致 AI 配置丢失），均已在轮次内或第 3 轮后
  修复并补回归用例；按规则不再开第 4 轮。报告保存在本地
  `verification/VERIFICATION_M5.3.md`，该目录不入库。

M5.4（回译练习）完成（2026-11-20）：

- **目标**：补上产品里唯一缺失的英文产出练习——M3.17 之后用户在整个产品里
  不再写英文句子；回译（看中文写英文）复用当天文章，训练产出而不新增题库；
- **决策调整**：原任务卡写“一天最多 1 次调用”，但同时要求“本地抽 3 句 +
  给中文译文 + AI 批改”，而译文没有现成缓存。项目为个人自用、调用量可控，
  按“学习效果优先”取消每天 1 次上限：出题与批改各一次，均做缓存；
- **schema**：新增 `writing_attempts`（新表用 `CREATE TABLE IF NOT EXISTS`，
  不动版本号）：`article_id / article_date / position / sentence_en /
  reference_cn / answer_en / verdict_json / score / created_at / graded_at`，
  `UNIQUE(article_id, position)`，文章替换时级联删除；
- **纯函数**：`services/back_translation.py` 负责切句（缩写、小数、引号）、
  抽句（含目标词 + 长度适中，按原文顺序）、译文 / 批改 JSON 校验与错误类型归一化；
  批改分数只有 0 / 2，错误类型固定为 `tense / agreement / article / preposition /
  collocation / word_form / word_order / vocabulary / spelling / other`；
- **服务**：`BackTranslationService.load_or_create()` 先查缓存，没有才抽句并做
  一次 `回译出题`（`task="回译出题"`）翻译；`grade()` 一次 `回译批改` 批量批改，
  解析失败带原因重试一次，仍失败抛 `AIError` 且不写库、保留用户答案；
- **学习者记忆**：`LearnerMemory` 增加 `writing_error_types`（近 7 天错误类型
  Top2），文章 prompt 增加“英文写作薄弱”一行；空记忆时 prompt 仍逐字节一致；
- **界面**：阅读页新增「回译练习」按钮（只需文章、不需要测评）；弹窗分加载 /
  练习 / 已批改三态，逐句展示中文参考、英文输入、最小修改、原因与问题类型；
  出题与批改都走 `TaskWorker`，请求中拒绝关闭；已批改再次打开直接展示结果；
- **导出**：`writing_attempts` 成为第十二张表，JSON 快照与 CSV 同步；
- **测试**：454 passed（新增 40 条），`ruff check` 与 `ruff format --check` 通过；
- **外部验收**：2 轮静态审查。第 1 轮 1×P2（批改分数缺失被静默判 0）+
  4×P3（批改后答案框置灰、失败文案被覆盖、残缺缓存判定不一致、切句缩写 heuristics）；
  P2 与 3 个 P3 已修复并补 4 条回归用例，第 2 轮复验通过；剩余切句/正则/窗口/
  文案类 P3 记录为遗留项。报告保存在本地
  `verification/VERIFICATION_M5.4.md`，该目录不入库。

M5.5（学习效果看板）完成（2026-11-20）：

- **目标**：把 M5.1~M5.4 落下的数据变成可解释的本地指标，回答“复习有没有
  记住、计划有没有执行、AI 有没有频繁重试、同等级检测是否在进步”；
- **新增 `services/metrics_service.py`**：`MetricsService.build()` 返回冻结
  `MetricsSnapshot`，包含 `RateMetric / RetryMetric / PlanCompletion /
  QuizPoint / QuizTrend`；全只读、0 次 AI 调用、不写库；空数据显示 “—”
  而不是用 0 误导；
- **统计口径（固定）**：默认近 30 天（含今天）。首次通过率按每词第一条
  `review_logs`（`ROW_NUMBER() OVER (PARTITION BY word_id ORDER BY
  reviewed_at, id)`）判定，窗口按首次复习日期过滤；回炉率 = 窗口内复习过的
  词中出现过 `rating <= 2` 的比例；计划完成率只看紧邻上周复盘的 `focus`，
  关键词映射到阅读 / 复习 / 生词 / 检测 / 写作行为，听力口语等无法映射的
  条目不进分母；文章与检测重试率 = `ai_calls` 中 `attempt > 1` 的行数 /
  该任务全部尝试数；得分趋势按文章等级分组，最近 3 次均值 − 更早 3 次均值，
  ±3 个百分点内视为持平；
- **仓库只读聚合**：`ReviewRepo.first_review_stats / relearn_stats`、
  `AICallRepo.attempt_stats`（支持精确任务与前缀）、
  `QuizRepo.count_completed_between`、`WritingAttemptRepo.count_graded_between`；
  业务常量（通过分 3、弱评分 1/2、趋势样本 3、任务标签）集中在
  `metrics_service.py`；
- **界面**：设置页新增「学习效果（近 30 天）」卡片，5 个指标 + 按等级分组的
  得分趋势文字，进入页面与切回时刷新；计算异常只降级为 “—”，不影响设置页；
- **测试**：472 passed（新增 18 条：空库、窗口可配、首次通过窗口与同秒 id
  排序、未来记录排除、关键词映射、上周计划 × 本周行为、无上周计划、
  全部不可映射返回 None、跨周完成计入本周、写作行为、按任务重试、
  等级分组与练习排除、趋势方向 ±3 边界、趋势按完成日期、设置页空库与
  有数据渲染），`ruff check` 与 `ruff format --check` 通过；
- **外部验收**：2 轮静态审查。第 1 轮 3×P2 + 1×P3：趋势 ±3 边界与文档相反、
  focus 全部无法映射时返回 `planned=0` 对象而非 None、检测完成口径按
  `article_date` 而非 `completed_at`、窗口缺上界导致未来记录计入；均已修复
  并补回归用例（严格边界比较、planned=0 返回 None、按完成日期过滤、
  `BETWEEN start AND end`）。第 2 轮复验通过，无 P0/P1/P2；仅提示收尾更新
  用例计数。报告保存在本地 `verification/VERIFICATION_M5.5.md`，该目录不入库；
- **边界**：指标只用于观察，不参与等级、SRS 与文章生成；词表许可 /
  外部分发问题与 M5.3 相同（个人自用）。

M3.18（复习卡片自动编排）完成（2026-11-20）：

- **目标**：取消复习页的模式下拉框，按每个词的学习阶段自动决定卡片形态，
  并让看词与拼写在同一次会话里穿插；同一个词可以在一张卡里先认义、再默写；
- **新增 `services/review_plan.py`**：纯函数编排。判定顺序为
  题面不可用 → 看词；`repetitions == 0` → 看词；上次评分 ≤ 2 或上次 verdict
  是 `near/wrong` → 双阶段；`repetitions == 1` → 双阶段；其余 → 拼写。
  穿插按卡面拆成两个队列，优先消耗剩余更多的一类，同类连续不超过 2 张
  （另一类用完时除外），同类型内部保持到期顺序；
- **仓库查询**：`ReviewRepo.last_reviews(word_ids)` 用 `MAX(id)` 分组，
  一次取完整会话的 `(rating, verdict)`，避免逐词查询；
- **复习页**：删除 `ui.review_mode` 下拉框与持久化；`_session` 改为
  `list[ReviewCard]`，进度行显示当前形态；双阶段卡正面仍是看词回忆，
  翻面后隐藏词形/音标/上下文/答案区，只留挖空释义与输入框，提交后恢复完整
  答案；空格/回车在默写阶段禁用、1~4 保留用于跳过默写；本轮摘要按三种形态
  分别计数。双阶段仍只评分一次、只调度一次，证据写入口径不变；
  求助弹窗关闭后按打开前的快照恢复快捷键，避免双阶段默写中的回车被页面
  快捷键截获；
- **配置清理**：`UiConfig.review_mode` 与 `REVIEW_MODE_*` 常量删除，
  旧 `config.json` 的该键直接忽略，不做迁移；
- **测试**：499 passed（净增 27 条：纯函数阶段判定与穿插、释义纯掩码回退、
  `last_reviews` 批量查询、自动出卡、拼写卡、双阶段提交/跳过/调度/弹窗取消、
  摘要分类、旧配置忽略），`ruff check` 与 `ruff format --check` 通过；
- **外部验收**：2 轮静态审查。第 1 轮 1×P2 + 2×P3：双阶段默写中取消求助
  弹窗后快捷键被无条件恢复、`_interleave` docstring 示例不符、释义整体被
  挖空成 `____` 仍排拼写卡；均已修复并补回归用例（P2 用 fake dialog 覆盖
  取消路径，P3 增加 `_meaning_has_hint()` 与边界用例）。第 2 轮复验通过，
  无 P0/P1/P2；剩余启发式边界与“接受弹窗后保存失败”路径记录为测试盲区。
  报告保存在本地 `verification/VERIFICATION_M3.18.md`，该目录不入库；
- **边界**：不新增 AI 调用、不改 schema、不改 SM-2；双阶段只给过渡期与
  上次没记牢的词，避免会话变长；短语 / 缺释义自动回退看词。

M3.19（复习节奏优化）完成（2026-11-20）：

- **目标**：把「今天到期多少」与「今天先复习多少」解耦，给长会话明确的暂停点；
  用户当前只需要看词回忆、不需要默写，因此拼写输入改为可关闭的开关并默认关闭；
- **复习偏好**：新增 `ReviewConfig`（`config.json` 的 `review` 段），
  `daily_limit` 默认 20（夹取 5~200），`spelling_enabled` 默认 `False`；
  `save_review()` 只改该段，保留 ai / ui / readability；设置页新增「复习」卡片，
  修改后立即写回，下一次开始复习时生效；
- **每日目标**：开始一轮取
  `min(到期数, max(0, 目标 - 今日 reviews_done))`；今日已完成达到目标后再点按钮
  属于「加练」，取 `min(到期数, 目标, SESSION_LIMIT)`；未做完的到期词留在积压里。
  今日完成数统一读 `daily_stats.reviews_done`，跨多次会话累加；
  `ReviewService.count_due()` 改走 `StatsRepo.count_due()` 的精确 COUNT，
  不再被 `due_words(limit=200)` 截断；
- **检查点与提前结束**：每 10 张卡暂停，显示本轮统计与「继续下一轮 / 今天到此为止」；
  卡片页常驻「结束本轮」，已评分卡片此前已逐张落库；0 张时只回概览。
  `refresh()` 清空 `_session / _index / _at_checkpoint`，`on_activated()` 在
  活动会话或检查点时直接返回，切页回来仍停在原位置；
- **拼写开关**：`build_session_plan(..., spelling_enabled=False)` 全部排看词回忆
  并跳过穿插；开启时保持 M3.18 的阶段判定与穿插规则不变；
- **新词次日到期**：第一次加入生词本时把 `due_date` 设为明天；
  `mark_in_vocabulary()` 只在 `in_vocabulary` 0 → 1 时写入，重复加入不重置已有
  SRS 排期。查词缓存仍写当天，缓存放几天后再加入也不会一入本即逾期；
- **测试**：522 passed，`ruff check` 与 `ruff format --check` 通过。新增用例覆盖：
  默认关闭拼写、每日目标取词与跨会话累计、目标 / 到期 / 积压三种概览提示、
  `SESSION_LIMIT` 取词上限、检查点继续与切页保持、正好 10 张不弹空检查点、
  活动卡片会话切页保持、提前结束、review 段双向保留、设置页构造不写配置、
  205 条到期精确计数、新词次日到期与重复加入不重置；
- **外部验收**：3 轮静态审查（同一子代理）。第 1 轮通过、无 P0/P1/P2，
  提出 8 条测试盲区/建议；第 2 轮通过，补 5 条用例并修正概览「加练批次」上限
  与到期数不足时的文案；第 3 轮通过，补齐总结页两处按钮的 `SESSION_LIMIT`
  并确认无新状态机问题。遗留均为测试盲区，不阻塞。报告保存在本地
  `verification/VERIFICATION_M3.19.md`，该目录不入库；
- **边界**：不新增 AI 调用、不改 schema、不改 SM-2；拼写开关只影响卡片形态，
  不改变评分与调度口径。

M6.1（阅读查词提速：文章难词表 + 后台预取）完成（2026-11-20）：

- **目标**：阅读时每遇到一个没缓存的词都要等一次完整 AI 请求（`max_tokens=1500`、
  读超时 120s），且查词严格串行、等待期间点下一个词会被忽略；生词一多等待线性累加。
  本轮让“大概率会点的词”提前进本地缓存，双击直接出释义；
- **文章自带难词表**：`build_article_messages()` 在同一 JSON 里要求 8~15 个
  对当前等级可能陌生、且真实出现在正文里的词（word/lemma/pos/phonetic/meaning_cn），
  不要求例句与记忆法；`ARTICLE_MAX_TOKENS` 4000 → 5000 防截断。
  `_parse_glossary()` 丢弃正文中不存在的词、多词短语和非法词形，解析失败
  不触发文章重试；`ArticleService._seed_glossary()` 在文章入库/替换后用
  `WordRepo.seed_cache()`（`ON CONFLICT(lemma) DO NOTHING`）写入查词缓存，
  `in_vocabulary=0`，并 `remember_form()` 记住正文词形。已有词条的释义、
  SRS 进度与生词本状态不会被覆盖；
- **后台批量预取**：阅读页 `_load_article()` 后启动独立 `_prefetch_worker`
  （不占查词/生成的 `_worker`），`DictionaryService.prefetch()` 用
  `readability.select_lookup_words()` 在本地筛候选：用户已掌握与已有缓存的词排除，
  词表未收录或词档高于用户等级的优先，句中大写按专有名词跳过；最多 10 个词
  合成一次请求（`task="查词预取"`，`timeout=35s` 且超时不再自动重试），
  写入缓存时带上词所在句作为 `context_sentence`。打开文章后只预取一次，
  换文章后会为当前文章补一次；网络/解析/落库失败全部静默；
- **配置**：`config.json` 新增 `ui.prefetch_enabled`（默认 true），
  设置页新增「阅读」卡片可关闭；关闭后只在真正双击时调用 AI；
- **测试**：533 passed（净增 11 条：文章难词缓存写入与不覆盖已有词条、
  编造词过滤、候选词选择与专有名词/已掌握词排除、预取落库与不覆盖、
  全缓存时跳过、AI 错误/坏 JSON 静默、阅读页预取开关与接线、
  单次请求超时透传），`ruff check` 与 `ruff format --check` 通过；
- **边界**：不改 schema、不改 SRS 与等级；预取只补查词缓存，不加入生词本；
  预取失败不影响正常双击查词。未做流式输出与多请求并发，留作后续可选优化。

M6.2（阅读检测「不知道 + 补充说明」）完成（2026-11-20）：

- **目标**：阅读检测的选择题原来必须四选一，用户不会时只能瞎猜；摸底测评早就有
  “不知道 + 补充说明”（M3.14），阅读检测补齐同一能力，让“不会”成为有效信号；
- **界面**：`ReadingQuizDialog` 每道选择题在 A/B/C/D 之后追加
  `E. 不知道`（选项更多时顺延字母），选中后才显示一行选填的补充说明输入框；
  第一轮答案在第二轮锁定时，「不知道」的选择与说明也一并锁定展示；
- **作答语义**：沿用测评的 `UNKNOWN_ANSWER = -2`（-1 仍是未作答）。本地判分、
  正确率、等级证据都按答错处理，不再把“未作答”和“主动承认不会”混为一谈；
  提交校验只拦 -1；
- **存储**：`reading_quizzes` 新增 `choice_notes_json`（与选择题一一对应，其余为空串）。
  和 `articles.metrics_json` 一样用幂等 `_add_column` 补齐，**不升 schema 版本**；
  第一轮提交后随答案一起落库，关窗重进仍能看到；导出 JSON 自动包含，
  CSV 在 `answers` 之后新增 `choice_notes` 列；
- **AI 链路**：讲评与盲评 prompt 把 -2 渲染成「不知道（主动表示不会）」并附带
  「补充说明：…」，讲评规则明确要求按答错处理、结合说明归因
  （词汇 / 语法 / 细节 / 推断），不要当成跳过；`PROMPT_VERSION` 升到 `m6-2`；
- **测试**：540 passed（净增 7 条：第一轮 -2 有效并落库、非「不知道」题的说明被清空、
  讲评与盲评 prompt 带说明、弹窗「不知道」选项与输入框显隐、锁定轮次回显、
  提交透传说明、结果页展示说明、v8 旧库幂等补列），
  `ruff check` 与 `ruff format --check` 通过；
- **边界**：不改 SRS、不改等级算法（-2 与答错等价）、不改题目生成；
  补充说明只作为 AI 讲评线索，不单独改分。

M6.3（加入生词本后后台补全简释）完成（2026-11-20）：

- **目标**：文章 glossary 与后台预取只写短释义（无例句、无记忆方法），
  与真正双击查词的完整词条不一致；用户把这类词加入生词本后，生词本里会长期
  只有一行简释。本轮让“加入生词本”顺手触发一次后台完整查词，阅读不中断；
- **服务层**：`lookup()` 的 AI 请求与解析抽成 `_request_definition()`，
  新增 `enrich_definition(word_id, sentence, level)`：按 id 读词条，
  `needs_definition()`（例句与记忆方法都为空）才请求，prompt 与双击查词
  完全一致（`task="查词补全"`、`timeout=45s`，超时不再自动重试）；
- **落库**：`WordRepo.update_definition()` 只更新音标 / 词性 / 释义 / 例句 /
  记忆法 / 词档 / 上下文，不改 lemma、display_form、in_vocabulary、article_id
  与 SRS 排期；记忆法只在原本为空时写入。AI 返回不同原形不新建词条，
  高亮与词形映射保持有效；
- **阅读页**：`_on_add_requested()` 成功后调用 `_start_enrich()`，
  独立 `_enrich_worker` + FIFO 队列（按 word_id 去重），不占查词/生成槽位、
  不置忙；完成时若卡片仍停在同一个词，`WordPanel.update_definition()`
  原地刷新字段（不动按钮与状态），否则只更新库；失败只记日志；
  `shutdown()` 与预取一样等待补全线程退出；
- **测试**：547 passed（净增 7 条：简释判定、补全字段与 SRS/词条身份不变、
  prompt 与双击一致、完整词条跳过不调 AI、AI 原形不一致不新建词条、
  AI 失败保留简释、阅读页加入生词本后自动补全接线），
  `ruff check` 与 `ruff format --check` 通过；
- **边界**：不改 schema、不改 SRS / 等级 / 预取；补全是增强信息，
  失败保留原简释；只对用户主动加入生词本的词触发，纯缓存词不消耗 token。

M6.4（档内进度仪表盘）完成（2026-11-20）：

- **目标**：等级维持四档 CEFR，但用户每天能看到“向下一档走了多远”的可见证据，
  解决“等级不动 = 没进步”的停滞感；0 新增 AI 调用、不升 schema、不改等级与 SRS；
- **纯函数**：新增 `services/level_progress.py`。`build_level_progress()` 从
  profile / 最近检测 / 词档复习 / 最近文章组装 `LevelProgress`；
  `summarize_quiz()` 统计答对数与“高两档题”答对数（选择题按答案下标、产出题按
  0/1 分，AI 漏评分的产出题不算对也不进分母）；`progress_source` 区分
  posterior / pending / 空，供界面切换说明；
- **口径**：进度 = `P(next) / (P(current) + P(next))`，取最近一次**正式**检测的
  posterior；旧数据没有 posterior 时，只有 pending 指向下一档才回退
  `pending_count / 2`；C1 无下一档。生词比例取近 7 天 vs 更早 3 天均值，
  ±2 个百分点为持平，`word_total < 40` 或词表 < 500 的指标视为不可信；
  词档认识率要求当前档 ≥4 次复习；
- **仓库**：`QuizRepo.list_recent_formal_completed()` 在 SQL 层过滤
  `practice_mode = 0`，避免连续“正式 → 换一篇 → 练习”后练习行挤满最近窗口；
  今日页与难度提示都走这个方法；
- **界面**：今日页等级区改为「B1 → B2 · 把握 38%」+ 细进度条
  （`QProgressBar#levelProgress`，样式进全局 QSS，不单独设 font-family）+
  元信息（置信度 / 词汇量 / pending / 练习提示）+ 最多 3 条证据
  （最近检测正确数、近 7 天生词比例趋势、当前词档认识率）；无检测时不显示 0%，
  改为“完成首次阅读检测后显示进度”；C1 显示“已到最高档”；
  检测结果页补充本卷难度分布与「答对高两档题 N 道」；
- **测试**：新增 `tests/test_english_learner_level_progress.py` 覆盖进度公式、
  pending 回退、练习模式、C1、窗口边界、趋势方向、不可信指标、词档阈值、
  题目摘要与未评分题；GUI 冒烟补无检测时进度条隐藏与 AppContext 接线。
  外部验收 3 轮（同一子代理）：第 1 轮 2 条 P2 + 6 条 P3、第 2 轮 1 条 P2 +
  4 条 P3 均已修复，第 3 轮通过、无 P0/P1/P2。关键回归：`practice_only` 必须
  同时看含练习的最新一条检测，只传正式列表会让练习提示恒为 False（已修并加
  AppContext 级用例）；报告存本地 `verification/`（不入库）。
  全量 583 passed，`ruff check` 与 `ruff format --check` 通过。

M6.5（档内难度浮动）完成（2026-11-20）：

- **目标**：文章生成从“只有 CEFR 标签”升级为“档内位置”，让低 B1 / 高 B1
  拿到不同难度的文章；不传该参数时 prompt 必须与旧版逐字节一致；
- **推导**：`difficulty_hint()` 输出 low / mid / high + 中文理由。
  `low` 优先于 `high`：最近两篇有效文章生词比例都超阈值，或近 7 天正式检测
  发生过降级；`high`：上一档后验 ≥0.45 或 pending 指向下一档，且最近一篇
  生词比例未超阈值；C1 固定 mid；无数据 mid；
- **prompt**：`build_article_messages()` 新增 `within_level`，空串 / mid 时
  不改变任何文本；low 要求高频词、短句、避免抽象概念；high 引用**高一档**
  （B1 → B2，A2 → B1），要求句长靠近本档上限、语法与抽象度不得越过上一档；
  C1 只要求句式与论证更复杂，不引入超纲词；`PROMPT_VERSION` 升到 `m6-5`；
- **服务**：`ArticleService` 新增 `hint_provider` 与 `within_level/hint_reason`，
  `load_hint()` 对 provider 异常静默退化；hint 与理由写入
  `articles.metrics_json`（readability 关闭时也写，`ReadabilityMetrics.from_dict`
  会忽略附加键）；`_thresholds_for()` 按 low 收紧 ×0.8/×0.9、high 放宽
  ×1.2/×1.1 派生本次阈值，不改 `config.json` 默认值；
- **重试与反馈**：可读性重试会清空 `effective_within`，避免“偏难”与“换更简单
  的词重写”同时出现，metrics 记录实际发送值；阅读反馈中“太难 / 太简单”
  优先于相反 hint；
- **测试**：新增 prompt 逐字节、low/high 规则、hint 落库、readability 关闭仍落库、
  provider 异常、反馈优先、重试撤掉 high、窗口边界等用例。
  全量 583 passed，`ruff check` 与 `ruff format --check` 通过。

数据自动备份完成（2026-11-20，维护项）：

- **目标**：本地只有 `data.db` 一个文件，误删或损坏就没有任何回退手段；
  在不动 schema、不新增依赖的前提下补一层每日自动备份；
- **服务**：新增 `services/backup_service.py`（纯 Python）。启动时在
  `Database()` 连接 / 迁移**之前**调用 `run_startup_backup()`，用
  `sqlite3.Connection.backup()` 生成一致快照（能包含 WAL 中已提交的数据，
  直接复制文件会漏）；文件名 `data-YYYYMMDD.db`，同一天只备份一次，
  先写 `.tmp` 再原子替换；只保留最近 7 份，只清理匹配
  `data-\d{8}\.db` 的文件，不碰用户自己放进去的其它文件；
- **容错**：备份失败只记 warning 并返回 None，绝不阻塞启动；数据库不存在
  （首次运行）时直接跳过；
- **设置页**：「数据导出」卡片改名「数据导出与备份」，新增「打开备份目录」
  按钮（悬停显示完整路径），说明文字写明自动备份目录与保留份数；
- **测试**：新增 8 个用例——快照含数据、同日去重、库不存在、WAL 未合并数据、
  保留 7 份且忽略其它文件、损坏库不抛异常、目录跟随数据库路径、设置页按钮
  调用 `QDesktopServices.openUrl`。全量 591 passed，`ruff check` 与
  `ruff format --check` 通过。

数据库整库导出 / 导入完成（2026-11-20，维护项）：

- **场景**：同一用户在公司与家里两台电脑之间来回使用，需要把学习数据整体搬走；
- **取舍**：只做整库覆盖，不做逐表合并。两台机器会各自生成文章、检测与
  SM-2 排期，按主键合并无法判断信谁，容易悄悄改坏复习计划；覆盖式搬运的
  语义清晰，配合导入前自动备份可以随时回退；
- **服务**：新增 `services/database_transfer.py`（纯 Python）。
  `inspect_database()` 校验 SQLite 有效性、`quick_check`、schema 不高于当前
  版本、包含 `profile/articles/words` 核心表；`export_database()` 用备份 API
  产出可直接导入的快照；`stage_import()` 校验后暂存为 `data.import.db`；
  `apply_pending_import()` 在启动时、任何连接建立之前执行：先把本机库备份成
  `backups/data-before-import-时间戳.db`（保留 3 份），再删除旧的 `-wal/-shm`，
  最后原子替换，避免 SQLite 把旧日志重放到新库上；
- **启动顺序**：`app.main()` 中「每日备份 → 应用待导入库 → `Database()`」；
  导入失败弹窗提示并保留原数据，不影响启动；
- **界面**：「数据导出与备份」新增「导出数据库」「导入数据库」两个按钮；
  导入有二次确认，校验通过后弹窗提供「立即重启 / 回退」（关闭窗口视为稍后）。
  「立即重启」用 `QProcess.startDetached` 拉起新进程后退出当前进程：开发环境
  重新执行 `python -m english_learner`，PyInstaller 打包后直接拉起 exe；
  新进程在启动阶段应用暂存库。「回退」只删除暂存文件——此时本机数据库还
  从未被替换，所以数据天然保持原样；选择稍后则保留暂存，下次启动生效。
  配置（含 DPAPI 加密的 API Key）不随数据库迁移，另一台电脑仍需填写自己的 Key；
- **重启细节**：重启前先 `db.close()` 释放句柄（Windows 上文件被占用时新进程
  无法替换）；启动替换时对 `PermissionError` 最多重试约 2 秒，等待旧进程
  后台线程退干净，失败则保留暂存、下次启动重试；`app.main()` 退出时也会显式
  关闭数据库，保证 WAL 干净合并；
- **测试**：新增 18 个用例——导出快照可导入、拒绝覆盖使用中的库、非 SQLite /
  外来库 / 更高 schema 被拒、旧 schema 可导入、暂存不动本机库、替换后数据正确、
  清掉旧 WAL 边车、无暂存时 no-op、损坏暂存不破坏本机数据、导入前备份保留 3 份、
  拒绝导入当前库、放弃暂存、设置页导入三种选择（稍后 / 回退 / 重启）与导出落盘。
  全量 609 passed，`ruff check` 与 `ruff format --check` 通过。

低调主题完成（2026-11-21，体验项）：

- **场景**：在办公环境打开应用时，窗口标题、侧边栏“生词本/复习”和浅色大字号
  正文一眼就能看出是英语学习工具，容易被误认为在摸鱼；
- **方案**：新增「低调（深色等宽）」主题，不新增 AI 调用、不改业务逻辑。
  `gui/theme.py` 把颜色抽成 `LIGHT_PALETTE` / `LOW_PROFILE_PALETTE` 两份
  dict，QSS 模板改用 `__KEY__` 占位符统一替换——加新控件只写占位符，
  不会在深色主题里漏出浅色块；
- **外观**：低调主题采用 VS Code 风格深色（窗口 `#1E1E1E`、卡片 `#252526`），
  全局字体切换为 `Consolas → Cascadia Mono → Courier New → 雅黑 → monospace`
  的等宽链（`gui.fonts.font_stack(mono=True)`）；文章正文是 QTextDocument，
  由 `ArticleView.set_english_font(key, mono=True)` 单独同步；
- **文案**：低调模式下窗口标题与 `setApplicationDisplayName` 改为中性
  “Workspace”，侧边栏品牌改为 Workspace / WORKSPACE / SYSTEM，导航改为
  Today / Docs / Words / Review，页脚去掉版本号与“本地运行”话术；
  **生词本页顶部的大标题「生词本」也隐藏**（`PageHeader.set_title_visible`），
  只保留下面那句功能介绍；关掉主题后原文案、页面标题与用户选的英文字体自动恢复；
- **按钮英文**：低调模式下所有 `QPushButton` 显示英文。新增 `gui/i18n.py`，
  以中文原文为 key 做查表翻译；patch `QPushButton.setText` 让页面代码继续写
  中文，并用应用级 Show 事件过滤器补翻 C++ 构造参数写入的初始文本；
  带数字的「加练一轮（N 个）」等动态文案用正则替换。未收录的文案原样保留
  （不会变空白），切回默认主题按 `_source_text` 还原中文；
- **配置**：`UiConfig` 新增 `ui.low_profile`（默认 False），沿用字符串布尔
  兼容解析；设置页「外观」新增主题下拉，切换即保存并实时重建 QSS，
  低调模式下英语字体下拉置灰；
- **生词高亮**：暗色主题下正文默认是浅灰字，原来固定的浅黄高亮底会让
  “已加入生词本”的词几乎看不清。`ArticleView` 改为按主题给高亮同时设置
  背景与前景：浅色 `#FDE68A / #111827`，暗色 `#5C4A22 / #FFE9A8`；
  `set_low_profile()` 在切主题时重绘已有标注。正文双击选中另补
  `selection-color`，避免深蓝选中底叠加浅灰字；
- **测试**：新增 14 个用例——两套调色板 key 一致、样式表无残留占位符、
  深色/等宽字体链、正文等宽、配置解析与往返、设置页切换保存与禁用字体、
  主窗口低调启动文案与实时切换、高亮双色随主题、按钮中英切换与未收录兜底。
  全量 630 passed，`ruff check` 与 `ruff format --check` 通过。

低调主题修复与按钮补全（2026-11-21）：

- **查词槽位**：修复“查词等待中关闭释义卡后，双击任何单词都没反应，直到 AI
  返回”的问题。`_hide_word_card()` 现在会在 `_busy_phase == "lookup"` 时用
  `retire_worker()` 释放 `_worker` 槽位并恢复界面，不再等 `finished` 信号；
  旧请求的信号已断开，迟到结果不会弹卡；
- **单选样式**：`QRadioButton::indicator` 改为显式绘制（5px 圆环 + 白色内点，
  选中用强调色，选中文字加粗提亮），深色主题下选中项清晰可辨，两套主题
  总尺寸一致、不会跳动；
- **按钮补全**：`gui/i18n.py` 从只 patch `QPushButton` 扩展到 `QAbstractButton`，
  覆盖 `QCheckBox`（只看失败 / 自动刷新 / 显示 / 预查生词 / 复习默写）、
  复习评分按钮（忘记 (1) ~ 太简单 (4)）、阅读反馈快捷选项、复习求助快捷原因、
  “查询中…”“不知道”等遗漏文案；快捷选项点击时改为填入按钮当前显示文本，
  低调模式下输入框也不会回填中文；
- **测试**：新增查词槽位释放、单选样式、复选框翻译 3 个用例，
  全量 633 passed，`ruff check` 与 `ruff format --check` 通过。

窗口状态记忆完成（2026-11-21，体验项）：

- **场景**：每次启动窗口都回到 1240x800 居中，用户习惯最大化或拖到副屏后
  需要重新摆一次；
- **方案**：`MainWindow` 关闭时把 `QMainWindow.saveGeometry()` 的 base64 文本
  写进 `config.json` 的 `window` 段，启动时在 `show()` 之前
  `restoreGeometry()` 恢复；没有记录（首次启动 / 配置损坏）则回退
  1240x800。services 层的 `WindowState` 只当不透明字符串保存，仍不依赖 Qt；
- **为什么不用可读的 width/x/maximized**：窗口几何带框架（标题栏、边框），
  而 `setGeometry()` 用客户区坐标，手写换算会**每次启动偏移一个标题栏高度**；
  `saveGeometry()/restoreGeometry()` 由 Qt 负责框架换算、最大化 / 全屏状态和
  多屏兜底（换显示器后旧位置不可见时自动挪回可见区域）；
- **保存时机**：`closeEvent` 在页面脏检查通过后、等待后台线程之前写盘；
  `app.main()` 在 `app.exec()` 返回后再调一次 `save_window_state()`，
  覆盖「导入数据库 → 立即重启」走 `QApplication.quit()`（不触发 closeEvent）
  的路径。写盘失败只记 warning，不阻塞退出；
- **测试**：新增 16 个用例——配置段往返与保留其它段、空 / 损坏快照回退默认、
  几何与最大化往返、关闭被页面拦截时不写盘、`MainWindow` 关闭后重新启动
  能读到快照。全量 649 passed，`ruff check` 与 `ruff format --check` 通过。

复习求助弹窗排版修复（2026-11-22）：

- **现象**：复习时点「模糊 / 忘记」弹出的「记忆帮助」窗口内容显示不全——
  快捷原因按钮只剩 “sed with synonyms / Spelling or s…”，释义和记忆方法也
  被切断；AI 建议返回后正文整体左移，左侧“写下卡住的地方…”和词条标题
  “treat”整行消失（用户截图 870x1311，对应 580x874 DIP、150% 缩放）；
- **根因一（窗口太窄）**：`_fit_to_screen()` 用 `self.sizeHint().width()` 定宽度，
  而 `QScrollArea` 的 sizeHint 不含正文最小宽度，结果宽度停在
  `setMinimumWidth(580)` 的 580；正文滚动区其实需要 677（3 列英文快捷原因
  按钮 + 间距），视口只有 532，横向滚动条又是 `ScrollBarAlwaysOff`，
  右侧 145px 被直接裁掉；
- **根因二（左侧也被裁）**：AI 建议回来后 `ensureWidgetVisible(advice)` 在
  内容比视口宽时会顺带横向滚动（hvalue 72），左侧正文与词条标题被推出视口，
  所以截图中 “treat” 那一行是空白；
- **根因三（构造时量错）**：低调模式下按钮的中文初始文案要等 Show 事件才翻成
  英文（英文更宽），且 `QWidget.minimumSizeHint()` 会缓存上一次结果；
  构造阶段量到的是 438（中文）而不是 677（英文）；
- **修复**：`_fit_to_screen()` 改为按正文 `minimumSizeHint().width()` 加边距与
  垂直滚动条宽度反推窗口宽度，并设为窗口最小宽度（手动拖窄也不会裁）；
  `_build_ui()` 末尾先 `i18n.refresh_buttons(self)` 再量，量之前
  `layout().invalidate()/activate()` 清缓存；放不下时快捷原因按钮由 3 列
  依次退到 2 列、1 列（`_apply_reason_columns`）；建议展示后横向滚动条归零，
  只保留纵向滚动；
- **测试**：新增 1 个回归用例（低调模式 + offscreen：正文最小宽度不超过视口、
  横向滚动条 range 与 value 均为 0）；全量 650 passed，`ruff check` 与
  `ruff format --check` 通过；
- **视觉验证**：按本机 150% 缩放（DPR 1.5）+ 真实字体 / QSS 离屏渲染，
  修复前 870x1308 与用户截图一致，修复后 1103x1211，标题、快捷原因、释义、
  AI 建议全部完整。

查词释义不再重复“原形”（2026-11-22）：

- **反馈**：双击 damage 时释义写成“损害；损坏；破坏（原形就是 damage，此处作名词，
  指被造成的损坏）”；释义卡本来只在词形与原形不同时才显示“原形：X”，两者相同
  还复述一遍纯属噪音；
- **根因**：查词 prompt 要求“meaning_cn 简洁并说明它与原形的关系”，模型于是对
  所有词都补一句词形说明；
- **修复**：改为“词形说明只在 display_form 与 lemma 不同时写（如 went 写成
  ‘去；走（go 的过去式）’）；两者相同（仅大小写不同也算相同）时 meaning_cn 里
  不要出现‘原形’字样”；
  JSON 示例保留 went → go（不同形）作为正例；`PROMPT_VERSION` 升到 `m6-5a`；
- **缓存影响**：`words` 里已缓存的旧释义不会自动改写（沿用“缓存优先、不按
  prompt 版本回填”的既有口径），只有新查的词应用新规则；需要时可单独清理缓存
  行或走“按本句重查”；
- **测试**：新增 1 个 prompt 断言（要求里必须出现“两者相同……不要出现‘原形’
  字样”，旧措辞“说明它与原形的关系”不得回来）；全量 651 passed，`ruff check`
  与 `ruff format --check` 通过。

启动遮罩与延迟导入完成（2026-11-24，体验项）：

- **现象**：用户反馈启动后页面出来太慢，“感觉没启动”。实测（本机热缓存）
  `import english_learner.app` 要 1.5s，其中 openai SDK（openai + pydantic +
  httpx2 + asyncio）约 0.9~1.2s、PySide6 约 0.15s；之后还要构造 5 个页面
  约 0.25~0.35s，到首屏约 2.1s（冷启动更久，且受磁盘缓存 / 杀软扫描影响
  波动到 3~5s）；
- **根因**：`app.py` 顶层 import `gui.main_window`，后者链式 import
  `app_context → ai_client → openai` 与全部页面 / 弹窗模块；这些导入发生在
  `QApplication` 创建之前，用户全程看不到任何窗口；
- **方案**：新增 `gui/splash.py` 的 `StartupSplash`，只依赖 PySide6 与
  `theme` 调色板，无边框、置顶、不进任务栏；`app.main()` 顶层只保留 Qt /
  字体 / 主题 / 配置等轻量导入，建好 `QApplication` 与全局 QSS 后立刻显示遮罩，
  然后才导入 `gui.main_window`、`gui.onboarding`、`gui.workers`、`storage.db`，
  在重导入 / 备份 / 导入库 / 建库 / 构建主窗口之间用 `set_message()` 更新
  阶段文案与进度；主窗口 `show()` 后 `splash.finish(window)` 收起；
- **效果**：`import english_learner.app` 从 1.5s 降到 0.29~0.39s，
  `--version` 从 1.9s 降到 0.4~0.5s，遮罩在 0.5~0.9s 可见；
  重依赖加载移到遮罩显示期间，用户不再面对“双击没反应”；
- **兜底**：启动阶段用 `try/except BaseException` 包住，异常时先关闭遮罩再抛给
  excepthook，避免置顶遮罩压住错误弹窗；配置损坏、导入数据库失败、首次配置
  向导 / `--reconfigure` 弹窗之前先 `hide()` 遮罩，关闭后 `show()` 回来；
- **约束**：重导入必须写在 `main()` 函数体内（模块顶层 import 在 `main()` 之前
  执行，遮罩来不及显示）；`splash.py` 不能 import `gui.main_window`，
  标题 / 副标题在 splash 里复制两份，避免把 openai 带回来；
- **测试**：新增 `test_english_learner_splash.py` 3 个用例——窗口类型与文案 /
  进度收敛、低调主题英文文案、子进程断言 `import english_learner.app` 后
  `openai` 与 `gui.main_window` 不在 `sys.modules`；全量 654 passed，
  `ruff check` 与 `ruff format --check` 通过。

## 5. 验证记录

### 5.1 M0（2026-11-18）

| 检查 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | **18 passed** |
| `ruff check src/english_learner tests` | All checks passed |
| `ruff format` | 已格式化 |
| offscreen 渲染 4 个界面（欢迎、配置、今日、设置） | 布局正常 |

### 5.2 M1（2026-11-18）

| 检查 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | **91 passed**（M1 主体 62 + 字体 11 + 反馈调级及配套 18） |
| `ruff check src/english_learner tests` | All checks passed |
| `ruff format --check` | 已格式化 |
| 临时 DB 连续初始化两次 | 通过（`user_version = 1`，表齐全） |
| offscreen GUI（主窗口 5 页、今日页读库、测评弹窗、反馈弹窗） | 通过 |
| 反馈调级：AI 改级 → 文章原子替换 → 高亮清除、生词保留 | 通过（mock） |
| 反馈调级：AI 失败时旧文章与旧画像不变 | 通过（mock） |

M1 仍未验证 / 需要人工确认：

1. **真实模型端到端**：需要真实 Key 跑完整闭环（测评 → 生成文章 → 查词 → 高亮
   → 阅读反馈调级 → 新文章）。
   代码路径已用 fake completer 覆盖，但真实网关的 JSON 稳定性、文章质量未测。
2. **`response_format` 兼容性**：`AIClient.complete_json` 在识别到
   “不支持 response_format” 时会自动去掉该参数重试一次；真实网关的报错文案
   是否都能被识别，需要实测（识别规则见 `ai_client._json_mode_unsupported`）。
3. **真实窗口排版 / 字体**：offscreen 没有字体库，字号/行距/高亮颜色与内置字体
   实际效果需在真实 Windows 桌面确认。
4. **文章词数**：本地校验放宽到 200~400，prompt 要求 250~350；不同模型可能
   频繁卡在边缘，需要看实际重试率。
5. **反馈调级效果**：AI 是否真的按“至少降一档”执行、新文章生词密度是否明显下降，
   需要真实模型实测；prompt 已把反馈传给写文章的模型，但仍依赖模型遵守。

> offscreen 模式下 Qt 字体库为空，截图里中文是方框，这是**离屏环境限制**，
> 不是应用 bug；真实 Windows 桌面会正常加载微软雅黑。

### 5.3 M2（2026-11-19）

| 检查 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -m pytest` | **122 passed** |
| `ruff check src/english_learner tests` | All checks passed |
| `ruff format --check` | 54 files already formatted |
| SRS 纯函数 | 忘记重置、1/6 天起步、易度下限 1.3、间隔上限 365、掌握阈值 30 天 |
| 复习服务 | 到期过滤、调度落库、`review_logs`、`daily_stats.reviews_done` |
| 复习页 offscreen | 概览 / 翻面 / 评分 / 会话统计 / 无到期禁用开始 |
| 生词本页 offscreen | 筛选 / 搜索 / 编辑释义 / 删除 / 空状态 |

M2 仍未验证 / 需要人工确认：

1. **真实窗口排版与快捷键**：复习卡片的字号、按钮配色，数字键 1~4 在中文输入法
   或按钮焦点下是否稳定触发；
2. **调度节奏体感**：1 / 6 / 15 天……的间隔是否符合真实记忆曲线，是否需要
   调 `services/srs.py` 里的系数；
3. **生词本规模**：几百条词时 `QTableWidget` 的滚动与全量刷新性能；
4. **积压复习**：一轮上限 200 词，积压更多时「再检查一次到期词」的体验。

### 5.4 M3 核心项（2026-11-19）

| 检查 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -m pytest` | **156 passed** |
| `ruff check src/english_learner tests` | All checks passed |
| `ruff format --check` | 60 files already formatted |
| DPAPI | 加密往返、同一明文两次密文不同、旧明文配置可直接读、损坏密文报 ConfigError |
| 导出 | JSON 快照字段/计数、CSV 六表/中文编码、空库、临时文件原子替换 |
| 取消 | 启动前取消、执行中取消丢弃结果、AIError/未知异常翻译、`stop()` 等待 |
| 生词本 | 四种排序、批量删除、脏检查保存/丢弃/取消、300 条列表刷新 |
| 设置页导出 | 按钮可用性、真实写文件、结果/失败/取消状态提示 |

M3 仍未验证 / 需要人工确认：

1. **DPAPI 的跨机器行为**：复制 `config.json` 到另一台电脑/用户后应提示重新配置，
   需在真实双机环境确认错误文案与恢复流程；
2. **关闭窗口的等待体验**：网络请求进行中关闭窗口时最长等待一次 HTTP 超时，
   需要真实弱网环境观察是否可接受；
3. **深色模式 / 安装器**：未实现（可选 M4）。

### 5.5 M3.5（2026-11-19）

| 检查 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -m pytest` | **179 passed** |
| `ruff check` / `ruff format --check` | 通过 / 64 files formatted |
| schema v1 → v2 | 旧库原地升级、旧词条与复习记录保留、新列/`word_forms` 就位 |
| 原形与词形 | went→go 入库、display_form=Went、二次查 went 命中缓存不调 AI |
| 记忆方法 | 查词写入、老词单次生成、失败抛 AIError；释义卡/生词本/复习页展示 |
| 复习求助 | 建议解析、mnemonic 落库、无 advice 报错、跳过/取消不误记评分 |
| 复习日志 | `note / advice` 随评分落库并可导出 |
| 导出 | 当时七张表（新增 `word_forms`）与新增字段全部包含（M3.8 起为八表） |
| 换一篇上下文 | 有提示词时 prompt 含当前文章正文；无提示词时不含（含 builder 兜底） |

M3.5 仍未验证 / 需要人工确认：

1. **真实模型的原形判断质量**：went→go、better→good 等是否稳定；错判时目前没有
   “手动改原形”的入口（只能删词重查）；
2. **记忆方法质量**：联想/谐音是否真的容易记，需真实使用后调 prompt；
3. **复习求助的成本与节奏**：每点一次“忘记/模糊”就多一次 AI 调用，
   若觉得太频繁，可增加“本次复习不再提示”或按等级开关。

### 5.6 M3.6 阅读器悬浮卡（2026-11-19）

| 检查 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -m pytest` | **180 passed** |
| `ruff check` / `ruff format --check` | 通过 / 64 files formatted |
| 布局 | 阅读页无 QSplitter，正文占满；释义卡是页面子控件，默认隐藏 |
| 定位 | 有取词矩形时贴在词下方，越界会翻到上方并夹在页面内 |
| 收起 | 点击正文、滚动正文、按 Esc、点关闭按钮、切文章/切页都会隐藏 |
| 内容 | 卡片宽度 380px，释义内容放滚动区，长内容不截断 |

M3.6 仍未验证 / 需要人工确认：

1. **真实窗口的视觉效果**：阴影、圆角、卡片与单词的相对位置需要在真实桌面看；
2. **offscreen 布局限制**：`cursorRect` 在无窗口的 offscreen 环境下可能尚未计算，
   因此相关单测只验证“记录了矩形 + 卡片夹取”，真实取词位置需人工确认。

### 5.7 M3.7 查词/生词本分离与排版（2026-11-19）

| 检查 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -m pytest` | **181 passed** |
| `ruff check` / `ruff format --check` | 通过 / 64 files formatted |
| schema v2 → v3 | 真实库副本升级成功：13 个旧词全部保留并标记为已加入 |
| 查词缓存 | 新的 `lookup()` 写入 `in_vocabulary=0`，不出现在生词本/复习队列/统计 |
| 加入生词本 | `add_to_vocabulary()` 置 1；重复加入幂等，状态不回退 |
| 生词本排版 | 右侧详情放入 QScrollArea；offscreen 验证无重叠、无横向滚动 |
| 导出 | 导出仍包含全部缓存词（`include_cache=True`） |

M3.7 仍未验证 / 需要人工确认：

1. **真实窗口右侧排版**：滚动条外观、底部按钮位置需要真实桌面确认；
2. **历史自动词条**：升级前的词无法区分“查过”与“真正加入”，全部保留；
   如不需要可在生词本里批量删除。

### 5.8 M3.8 阅读检测（2026-11-19）

| 检查 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -m pytest` | **205 passed** |
| `ruff check` / `ruff format --check` | 通过 / 68 files formatted |
| 出题解析 | 支持 `answer_index` 数字 / “B” / “B. xxx”；不足 3 题判失败并重试 |
| 缓存 | 同一篇文章第二次 `get_or_create` 不再调用 AI |
| 判分 | 本地按下标判分；满分 5/5、3/5、0/5 均正确 |
| 调级约束 | 全对至少升一档、低分至少降一档、每次最多一档、非法等级回退 |
| 失败兜底 | 讲评 JSON 失败不改 profile、题目仍未完成，可直接重试 |
| 存储 | `reading_quizzes` 往返、唯一约束、文章删除级联清理 |
| 导出 | JSON 含题目数组与 total；CSV 第 8 张表 `reading_quizzes.csv` |
| GUI | 缓存题目直接展示、未答完拦截、提交后结果页、已完成直接看结果 |
| 全屏 | 最大化按钮存在；F11 进入全屏、再按 Esc 只退出全屏不关窗 |

M3.8 仍未验证 / 需要人工确认：

1. **真实模型的出题质量**：干扰项是否合理、答案是否唯一、解析是否准确，
   需要真实文章多次实测后调 prompt；
2. **调级体感**：全对必升一档是否过于激进、3/5 保持是否合适，
   建议连续使用一周后看等级变化曲线；
3. **真实窗口排版**：题目选项较长时的换行、结果页多题解析的滚动体验需要
   真实桌面确认；
4. **重复检测**：当前设计是一篇文章一套题、只能提交一次；如果用户中途关闭，
   重开会继续用同一套题（这是有意的缓存行为）。

### 5.9 M3.9 阅读检测第一阶段（2026-11-19）

| 检查 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -m pytest` | **212 passed** |
| `ruff check` / `ruff format --check` | 通过 / 68 files formatted |
| 混合难度 | 5 道选择题覆盖低一档/当前/高一档/高两档；解析缺失难度回退本卷等级 |
| 短答 | 必须写 1~2 句；空短答强制 0 分；AI 给 0/1 分 |
| 错因 | 每题 error_types 与题目对齐；答对强制 none，短答固定 short_answer |
| 证据评分 | 高难度答对权重更高；本地 ratio 与 AI 建议冲突时强证据可压过 AI |
| 连续调级 | 第一次向上只记 pending(1/2)；第二次才升级；降级立即生效 |
| 存储 | schema v5 迁移、profile pending 字段、quiz 新字段往返 |
| 导出 | JSON / CSV 包含短答、错因、自评、建议等级、待定状态、证据强度 |
| 外部验收 | 两轮 GLM-5 复验：第 1 轮发现 1 个 P1 + 2 个 P2，已修复；第 2 轮通过。详见 `VERIFICATION_M3.9.md`（已移除） |

M3.9 仍未验证 / 需要人工确认：

1. **真实模型出题质量**：混合难度的配比是否被模型遵守、短答评分是否稳定；
2. **等级变化体感**：连续两次升级是否太慢/太快，需要连续使用一周观察；
3. **真实窗口排版**：短答输入框、自评下拉、结果页长解析在全屏/小窗口下的体验；
4. **降级策略**：目前降级不等待连续证据，是否会在疲劳答题时误降，需要实测。

### 5.10 M3.10 生词本回显复习求助（2026-11-19）

| 检查 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -m pytest` | **218 passed** |
| `ruff check` / `ruff format --check` | 通过 / 68 files formatted |
| 有求助记录 | 详情显示时间、评分档位、用户输入、AI 帮记内容 |
| 无求助记录 | 显示引导文案；「认识 / 太简单」的空记录不展示 |
| 多条记录 | 最新在前，最多 5 条；更多时提示更早 N 次已省略 |
| 数据层 | 复用 `review_logs.note / advice`，无 schema 变更、导出行为不变 |
| 仓库层 | `list_help_for_word / count_help_for_word` 的过滤、倒序、并列时间、limit 边界有直接单测 |
| 外部验收 | 两轮 GLM-5 **同一 session**：第 1 轮 13 项通过 + 2 个 P3；第 2 轮确认无 P0/P1/P2。详见 `VERIFICATION_M3.10.md`（已移除） |

M3.10 仍未验证 / 需要人工确认：

1. **真实窗口排版**：右侧 360px 面板里长建议的换行与滚动体验需真实桌面确认；
2. **记录时效**：本次求助只有在点「完成」记录评分后才落库；如果用户生成
   AI 建议后直接关窗取消评分，该条建议不会出现在生词本（符合现有评分语义）。

### 5.11 M3.11 Phase 2 / Phase 3（2026-11-19）

| 检查 | 结果 |
|---|---|
| `uv run pytest` | **273 passed** |
| `uv run ruff check` / `ruff format --check` | 通过 / 通过 |
| 本地后验 | 逻辑斯蒂模型 + 先验 + 历史衰减；全对/全错/混合/缺失难度/边界等级单测；简单题不升级、高难题升一档场景回放 |
| 自适应出题 | 3 道当前等级 → 按 2/3 正确率选边界 → 2 选择题 + 2 产出题；第一轮答案先落库、重开回显 |
| 盲评 | 独立调用、prompt 不含当前等级与难度；高于当前 → 正向证据，低于当前 → 负向证据；失败不阻塞 |
| 反作弊 | 选项打乱 + answer_index 重映射；同一天第二次检测进入练习模式，不写画像/证据/历史统计 |
| 每周复盘 | 同一周缓存；AI 只建议；最多一档、置信度 < 0.6 保持；用户确认后才写 profile |
| 迁移 | v5 → v6 原地迁移；旧检测不回填、stage 默认 2、可继续提交；新增 `level_evidence` / `weekly_reviews` |
| 导出 | JSON / CSV 十张表，含两张新表与全部新列 |
| 外部验收 | 4 轮静态审查（同一 session + 新 session）：P2 盲评方向 + 多个 P3 已修复，无 P0/P1/P2；外部 CLI 权限层始终不放行 pytest/ruff，动态检查以开发会话自检 273 passed 归档。详见 `VERIFICATION_M3.11.md`（已移除） |

M3.11 仍未验证 / 需要人工确认：

1. **真实模型出题/审核质量**：自适应边界题、改写题和审核 pass 的实际稳定性；
2. **后验阈值体感**：斜率 1.1、先验 0.4、置信度 0.6、历史衰减 0.75 仍是经验值；
3. **真实窗口排版**：两轮答题、长解析、产出题输入框和每周复盘弹窗需真实桌面确认；
4. **AI 调用成本**：一次完整检测最多 4 次调用（两轮出题 + 盲评 + 讲评）+ 审核，
   真实网关较慢时需要观察体感。

### 5.12 M3.15 AI 调用记录与日志查看（2026-11-19）

| 检查 | 结果 |
|---|---|
| `uv run pytest` | **314 passed** |
| `uv run ruff check` / `ruff format --check` | 通过 / 81 files formatted |
| 迁移 | v6 → v7 新增 `ai_calls` 表与时间/任务索引；旧库启动自动补齐，不影响原有数据 |
| 埋点 | 成功、401、429 重试两次、截断、网关不返回 usage、记录仓库抛异常均有单测；记录失败不改变 AI 返回 |
| 统计口径 | 每次真实 HTTP 尝试一行；失败/降级各自记录；`attempt` 连续；NULL tokens 不计入 SUM |
| 界面 | 设置页今日/累计摘要；用量弹窗范围/任务/只看失败筛选、清空确认；日志查看器筛选与自动刷新（offscreen） |
| 日志读取 | 尾部 256 KB、半行丢弃、无效 UTF-8 容错、轮转文件按修改时间倒序 |
| 导出 | JSON/CSV 十一张表，`ai_calls` 字段可回放 |
| 未验证 | 真实网关的 `usage` 覆盖度、真实桌面下两个新弹窗的排版、日志文件很大时的滚动体验 |

## 7. M1 详细任务（已全部完成）

> M1 目标：跑通「测评定级 → 生成今日文章 → 阅读划词 → 生词入本」，
> 复习留到 M2。每个任务完成即补测试，不要攒到最后。
>
> **状态（2026-11-18）：M1-1 ~ M1-7 全部完成**，验证见 5.2。
> 实际实现与原计划的差异（以实际代码为准）：
>
> 1. 新增 `services/app_context.py`（AppContext 门面）与 `services/ai_protocol.py`
>    （`TextCompleter` 协议），页面/服务只依赖这两个抽象；
> 2. `AnswerSheet` 用选项下标元组（`comprehension` / `vocabulary`），未引入题目 id；
> 3. 查词返回 `LookupResult(word, cached)` 而不是裸 `WordDefinition`，
>    因为加入高亮需要 `word.id`；`WordDefinition.from_word()` 仍保留；
> 4. `AIClient.complete_json()` 在服务端疑似不支持 `response_format` 时
>    自动去掉该参数重试一次，业务层再叠加本地三档 JSON 解析；
> 5. 测评默认固定 B1 套（`DEFAULT_SET_KEY = "b"`），A2/B2 套已写好但 UI 暂不选择；
> 6. “今日待复习”按 M1 约定显示未掌握词数（`WordRepo.count_unmastered`），
>    `StatsRepo.count_due` 已实现并测试，M2 首页直接切；
> 7. 阅读页把“生成/重试”做成标题栏按钮；进入页面且当天无文章时自动生成。

### M1-1 存储层（建议先做）

新增：

```
src/english_learner/models/__init__.py
src/english_learner/models/entities.py      # 领域 dataclass + from_row
src/english_learner/storage/__init__.py
src/english_learner/storage/db.py           # 连接、建表、迁移
src/english_learner/storage/repositories.py # 纯 SQL 仓库
```

- DB 路径：`config_dir() / "data.db"`，构造函数允许传入临时路径供测试。
- 连接：`row_factory=sqlite3.Row`、`PRAGMA foreign_keys=ON`、
  `PRAGMA journal_mode=WAL`。
- 迁移：`PRAGMA user_version`，当前 `SCHEMA_VERSION = 1`；
  初始化可重复执行（`CREATE TABLE IF NOT EXISTS`）。

建议 schema（M1 一次建全，M2 不再迁移）：

```sql
CREATE TABLE IF NOT EXISTS profile (
    id              INTEGER PRIMARY KEY CHECK (id = 1),
    cefr_level      TEXT    NOT NULL,
    vocab_estimate  INTEGER NOT NULL DEFAULT 0,
    strengths_json  TEXT    NOT NULL DEFAULT '[]',
    weaknesses_json TEXT    NOT NULL DEFAULT '[]',
    comment         TEXT    NOT NULL DEFAULT '',
    assessed_at     TEXT    NOT NULL,
    updated_at      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS articles (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    article_date     TEXT    NOT NULL UNIQUE,   -- YYYY-MM-DD，一天一篇
    title            TEXT    NOT NULL,
    content          TEXT    NOT NULL,
    level            TEXT    NOT NULL,
    topic            TEXT    NOT NULL DEFAULT '',
    word_count       INTEGER NOT NULL DEFAULT 0,
    target_words_json TEXT   NOT NULL DEFAULT '[]',
    read_at          TEXT,
    created_at       TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS words (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    lemma           TEXT    NOT NULL COLLATE NOCASE UNIQUE,
    display_form    TEXT    NOT NULL DEFAULT '',
    phonetic        TEXT    NOT NULL DEFAULT '',
    pos             TEXT    NOT NULL DEFAULT '',
    meaning_cn      TEXT    NOT NULL DEFAULT '',
    meaning_en      TEXT    NOT NULL DEFAULT '',
    example_en      TEXT    NOT NULL DEFAULT '',
    example_cn      TEXT    NOT NULL DEFAULT '',
    context_sentence TEXT   NOT NULL DEFAULT '',
    article_id      INTEGER REFERENCES articles(id) ON DELETE SET NULL,
    status          TEXT    NOT NULL DEFAULT 'new',  -- new/learning/mastered
    ease            REAL    NOT NULL DEFAULT 2.5,
    interval_days   INTEGER NOT NULL DEFAULT 0,
    repetitions     INTEGER NOT NULL DEFAULT 0,
    due_date        TEXT,
    created_at      TEXT    NOT NULL,
    updated_at      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS highlights (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id   INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    word_id      INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    start_offset INTEGER NOT NULL,
    end_offset   INTEGER NOT NULL,
    sentence     TEXT    NOT NULL DEFAULT '',
    UNIQUE (article_id, start_offset, end_offset)
);

CREATE TABLE IF NOT EXISTS review_logs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id       INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    rating        INTEGER NOT NULL,          -- 1/2/3/4
    prev_interval INTEGER NOT NULL,
    next_interval INTEGER NOT NULL,
    reviewed_at   TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS daily_stats (
    stat_date    TEXT PRIMARY KEY,           -- YYYY-MM-DD
    article_read INTEGER NOT NULL DEFAULT 0,
    words_added  INTEGER NOT NULL DEFAULT 0,
    reviews_done INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_words_due ON words(due_date);
CREATE INDEX IF NOT EXISTS idx_highlights_article ON highlights(article_id);
CREATE INDEX IF NOT EXISTS idx_review_logs_word ON review_logs(word_id);
```

仓库方法（建议最小集）：

- `ProfileRepo.get() / save(profile)`
- `ArticleRepo.get_by_date(date) / insert(article) / delete_by_date(date) / list_recent(limit)`
- `WordRepo.get_by_lemma(lemma) / upsert(word) / add_highlight(...) / list_highlights(article_id) / list_all(status=None) / count()`
- `StatsRepo.bump(date, article_read=0, words_added=0, reviews_done=0) / get(date) / count_due(today)`

验收：临时 DB 连续初始化两次无异常；CRUD 往返一致；同一天重复插文章触发唯一约束；
同一个 lemma 大小写不同视为同一词。

### M1-2 领域模型

`models/entities.py` 用 frozen dataclass：

- `Profile(cefr_level, vocab_estimate, strengths, weaknesses, comment, assessed_at)`
- `Article(id, article_date, title, content, level, topic, word_count, target_words, read_at, created_at)`
- `Word(...)` 对应 words 表
- `Highlight(article_id, word_id, start_offset, end_offset, sentence)`
- `WordDefinition(lemma, display_form, phonetic, pos, meaning_cn, meaning_en, example_en, example_cn)`
- `AssessmentResult(cefr, vocab_estimate, strengths, weaknesses, comment)`

每个类提供 `from_row(row)`；写 `to_dict()` 只在需要时加，别过度设计。

### M1-3 摸底测评

新增：

```
src/english_learner/services/assessment_bank.py   # 3 套固定题
src/english_learner/services/assessment_service.py
src/english_learner/services/json_utils.py        # parse_json_object 兜底
src/english_learner/gui/assessment_dialog.py
```

题库结构（纯 Python dataclass，便于类型检查和测试）：

```python
@dataclass(frozen=True)
class Question:
    prompt: str
    options: tuple[str, ...]
    answer_index: int

@dataclass(frozen=True)
class AssessmentSet:
    key: str                 # "a" / "b" / "c"
    level_hint: str          # "A2" / "B1" / "B2"
    passage: str             # 150~180 词
    comprehension: tuple[Question, ...]   # 5 题
    vocabulary: tuple[Question, ...]      # 5 题
    translation_prompt: str               # 1 段中译英或英译中
```

流程：

1. 首次测评固定用 B1 套（`level_hint="B1"`），不要一开始就自适应，先保证可复现；
2. 用户作答（选择题 + 翻译文本）；
3. 本地先算出客观题得分，把题目、标准答案、用户答案、翻译一起交给 AI，
   要求只输出评分 JSON（AI 不重新出题）；
4. 结果落库 `profile`；
5. AI 评分失败时，界面允许手动从 A2/B1/B2/C1 选一个等级，**不能卡死流程**。

评分 JSON 契约：

```json
{
  "cefr": "B1",
  "vocab_estimate": 3800,
  "strengths": ["阅读理解", "基础语法"],
  "weaknesses": ["学术词汇", "长难句"],
  "comment": "整体 B1 偏上，建议先扩大阅读量。"
}
```

解析要点：`parse_json_object` 先原样 `json.loads`，失败则去掉 ```json 围栏，
再失败则截取第一个 `{` 到最后一个 `}`。字段缺失时给默认值，`cefr` 必须在
A2/B1/B2/C1 中，否则回退到 `level_hint`。

验收：mock AI 返回合法 JSON → profile 入库；返回带围栏的 JSON → 仍能解析；
返回垃圾 → 抛 AIError，界面出现手动选级入口。

### M1-4 每日文章生成

新增：

```
src/english_learner/services/prompts.py          # 所有 prompt 集中在这里，带版本号
src/english_learner/services/article_service.py
```

接口建议：

```python
def get_or_create_today(profile: Profile, due_words: list[str]) -> Article
def generate_article(level: str, target_words: list[str], topic: str) -> ArticleDraft
def regenerate_today() -> Article
```

生成契约（JSON）：

```json
{
  "title": "The Quiet Power of Small Habits",
  "level": "B1",
  "topic": "psychology",
  "paragraphs": ["...", "...", "..."],
  "target_words": ["resilient", "consistent"],
  "glossary": [{"word": "resilient", "meaning_cn": "有韧性的"}]
}
```

本地校验（不合格就重试一次，仍失败抛 AIError）：

- `title` 非空，`level` 等于请求等级（允许大小写差异）；
- `paragraphs` ≥ 3，合并后词数在 200~400（目标 250~350）；
- `target_words` 里的每个词都出现在正文中（忽略大小写）；
- 段落不能是空串；去掉首尾空白后重新拼接 `content = "\n\n".join(paragraphs)`；
- `word_count = len(content.split())`。

缓存策略：`articles.article_date` 唯一；当天已有则直接返回。
“换一篇” = 删除当天记录后重新生成（UI 需二次确认，避免误删已标生词的高亮）。
注意：删除文章会级联删除 highlights，但 words 保留（生词本不依赖某篇文章）。

UI 触发：进入「今日」或「阅读」页时，若今天没有文章，后台生成并显示
“正在生成今日文章…”；失败显示重试按钮。生成中禁用“换一篇”。

Prompt 要点：

- 明确 CEFR 等级、词数、段落数、主题；
- 要求“自然复现 target_words，每个最多出现 2 次，不要堆砌”；
- 要求只输出 JSON，不加解释；
- 把 prompt 模板和版本号写进 `prompts.py`，便于以后对比效果。

### M1-5 阅读器与划词释义

新增 / 修改：

```
src/english_learner/gui/pages/reader.py          # 替换占位
src/english_learner/gui/widgets/__init__.py
src/english_learner/gui/widgets/word_panel.py    # 释义卡（M3.6 起为悬浮卡）
src/english_learner/gui/widgets/article_view.py  # QTextEdit 子类（双击取词）
src/english_learner/services/dictionary_service.py
```

阅读器实现建议：

- 用只读 `QTextEdit` + `setPlainText(article.content)`；
- 双击：`cursorForPosition(event.pos())` → `QTextCursor.WordUnderCursor`
  → 取选中文本、`selectionStart/End`、所在句子；
- 高亮：`QTextEdit.ExtraSelection` + `QTextCharFormat.setBackground(...)`，
  从 `highlights` 表读取偏移量；加入生词后立即重绘；
- 字号 / 行距用 `QTextBlockFormat` 设置（M1 可先固定 17px / 1.8 倍）；
- 句子边界：以 `.!?` 为界，向前后各找最近的分隔符，限制长度 300 字符。

查词服务：

```python
def lookup(word: str, sentence: str, article_id: int, level: str) -> WordDefinition
```

1. 规范化 lemma：`strip().lower()`，去掉首尾标点；
2. 先查 `words` 表，命中直接返回（不花 token）；
3. 未命中调用 AI，要求“结合上下文给出语境义”，JSON 契约：

```json
{
  "lemma": "resilient",
  "phonetic": "/rɪˈzɪliənt/",
  "pos": "adj.",
  "meaning_cn": "有韧性的；能迅速恢复的",
  "meaning_en": "able to recover quickly from difficulties",
  "example_en": "Children are often more resilient than adults expect.",
  "example_cn": "孩子往往比大人想象的更有韧性。"
}
```

4. 结果写 `words`，`status='new'`，`due_date=today`（M2 复习从今天开始）。

加入生词本：

- `WordRepo.upsert()` 以 lemma 唯一；
- 插入 `highlights(article_id, word_id, start_offset, end_offset, sentence)`；
- `daily_stats.words_added += 1`；
- 重复添加同一位置要幂等（UNIQUE 约束 + `INSERT OR IGNORE`）。

验收（mock AI + 临时 DB）：

- 双击单词 → 加载中 → 释义卡出现；
- 加入生词本 → 正文高亮，重启应用后高亮仍在；
- 同一个词第二次查不调用 AI；
- 标点、数字、超长选中不崩溃（不查或提示“请选择一个英文单词”）。

### M1-6 首页接真实数据

- `TodayPage` 注入 ProfileRepo / ArticleRepo / StatsRepo（或一个 `AppState` 门面）；
- 连续天数：从 `daily_stats` 倒推连续日期，断一天归零；
- 待复习：M1 先显示 `words` 中 `status != 'mastered'` 的数量，M2 改为 `due_date <= today`；
- 累计生词：`WordRepo.count()`；
- 今日文章：存在则显示标题 + “继续阅读”，不存在则显示生成按钮。

### M1-7 集成与测试

新增测试建议：

- `tests/test_english_learner_storage.py`：建表幂等、CRUD、唯一约束、级联删除；
- `tests/test_english_learner_json_utils.py`：围栏 JSON、前后垃圾字符、缺失字段；
- `tests/test_english_learner_assessment.py`：mock AI 评分、解析失败回退、手动等级；
- `tests/test_english_learner_article.py`：合法/非法生成、重试、当天缓存；
- `tests/test_english_learner_reader.py`：offscreen 构造阅读器、双击取词（可只测纯函数）；
- GUI 冒烟：`MainWindow` 带临时 DB 能构造。

手工验收（用真实 Key）：

1. 删除配置 → 首次启动 → 配置 → 连接失败一次（故意填错 Key）→ 修改 → 成功；
2. 完成测评 → 首页显示等级与词汇量；
3. 今日页生成文章 → 进阅读器 → 双击 3 个单词 → 加入生词本；
4. 关闭应用重开 → 文章仍在、高亮仍在、生词本有 3 个词、没有重复调用生成；
5. 断网后打开应用 → 能看缓存文章与生词本，不崩溃。

### M1-8 阅读反馈调难度（M1.5 追加需求，已完成）

用户反馈“第一篇文章生词太多，打击积极性”，因此增加：

- 阅读页「换一篇」右侧新增「调整难度」；
- 弹窗展示当前等级、今日文章、今日生词；提供 4 个快捷选项 + 自由文本；
- 提交后在 TaskWorker 里执行 `LevelFeedbackService.adjust()`：
  1. AI 结合反馈与今日生词重新定级（太难至少降一档）；
  2. 按新等级 + 用户反馈重写文章，今日生词软约束复用；
  3. 原子替换当天文章（旧高亮清除、生词保留），保存新 profile；
- 失败时旧文章与旧画像保持不变，弹窗内显示原因，可重试或取消。

对应测试：`tests/test_english_learner_feedback.py`（12 个用例）+
存储层 `replace_by_date / list_highlighted_words / list_created_on`
+ 文章软约束与“换一篇失败保留旧文”+ GUI 冒烟。

## 8. M2 任务（已完成，记录实际交付）

> 状态（2026-11-19）：全部完成，验证见 5.3。实际实现与原始预告的差异如下。

- `services/srs.py`：简化 SM-2；四档 rating 1=忘记 / 2=模糊 / 3=认识 / 4=太简单；
  忘记时 `repetitions=0, interval=1, ease=max(1.3, ease-0.2)`；
  其余前两次固定 1 / 6 天，之后按易度增长；`interval >= 30` 标记 `mastered`；
  另加 `MAX_INTERVAL_DAYS=365` 上限，避免长期不复习后算出十年间隔；
- `storage/repositories.py`：新增 `ReviewRepo`（log / list_for_word / list_recent /
  count_for_date），`WordRepo` 新增 `save_schedule / update_meaning / delete`；
- `gui/pages/review.py`：概览 → 卡片 → 会话统计三态；空格/回车翻面、1~4 评分；
  一轮最多 200 词，复习记录与 `daily_stats.reviews_done` 同步落库；
- `gui/pages/vocabulary.py`：表格 + 筛选（全部/未复习/学习中/已掌握）+ 搜索 +
  右侧详情编辑中英文释义 + 删除（二次确认，级联清理高亮与复习历史）；
- `gui/pages/today.py`：「今日待复习」改用 `StatsRepo.count_due`；
  新增「开始复习」按钮，通过 `review_requested` 信号跳到复习页；
- 删除 `gui/pages/placeholders.py` 与 `common.PlaceholderPage`（占位页已全部替换）。

## 9. M3 任务（已完成核心项，记录实际交付）

> 状态（2026-11-19）：核心项 1~6 全部完成，验证见 5.4；可选项未做。

1. **数据导出** ✅：`services/export_service.py` + 设置页“数据导出”卡片，
   JSON 快照 / CSV 分表（M3.5 起为七表，M3.8 起为八表，含 `reading_quizzes`）；JSON 原子写入，
   CSV 用 `utf-8-sig`；
   仓库新增 `ArticleRepo.list_all`、`WordRepo.list_all_highlights`、
   `ReviewRepo.list_all`、`StatsRepo.list_all`；
2. **API Key 加密** ✅：`services/secret_store.py` 用 ctypes 调 Windows DPAPI，
   密文前缀 `dpapi:`；旧明文兼容，保存时自动升级；非 Windows / 加密失败回退明文；
3. **请求可取消** ✅：`TaskWorker` 新增 `cancelled` 信号、`cancel()`、`stop()`，
   页面统一 `shutdown()`，主窗口关闭时兜底 `wait()`；
4. **错误兜底与离线提示** ✅：`AIError.kind / retryable / is_offline`，
   网络/超时/429/5xx 可重试；今日页与复习页文案明确“复习离线可用”；
5. **生词本增强** ✅：排序（最新/最早/字母/到期日）、批量删除、
   未保存释义的脏检查（切页 / 筛选 / 搜索 / 排序 / 关闭窗口）；
6. **性能** ✅：生词本重建表格时暂停重绘，300 条词回归测试；
   复习队列上限 200 有测试；导出放后台线程；设置页加滚动区；
7. **未做（可选 M4）**：深色模式、安装器 / 自动更新。
   打包本身已在 M1 完成，`DailyEnglish.spec` 可直接复用。

## 13. M3.9 后续优化阶段（Phase 2 / Phase 3，已完成 → M3.11）

> 第一阶段（M3.9）已经把“AI 直接给等级”改成“AI 出证据 + 本地连续策略”。
> 下面两阶段用于把“单次检测”升级成“长期、可置信的水平估计”。
> **状态（2026-11-19）：Phase 2 / Phase 3 均已完成，实现细节见 1. 当前状态 M3.11
> 与 6.22；外部验收见本文 5.11 节。** 下面保留原始任务书作为对照。

### Phase 2：本地证据模型 + 置信度（✅ 已完成）

目标：让等级变化基于多次观测的后验，而不是两次二值信号。

1. **数据结构**
   - 新增 `level_evidence` 表（或扩展 `reading_quizzes`）：
     `source`（assessment/feedback/quiz/review）、`observed_at`、
     `quiz_id`、`choice_correct/total`、`short_score`、
     `weighted_points`、`evidence_ratio`、`error_type_summary_json`、
     `posterior_json`、`confidence`。
   - `profile` 增加 `level_confidence REAL`、`level_updated_reason TEXT`；
     `pending_level/pending_count` 保留，作为后验未达阈值时的过渡状态。
2. **本地估计**
   - 用简单的 Rasch/逻辑斯蒂模型：
     `P(correct | L, d) = 1 / (1 + exp(k * (index(d) - index(L))))`，
     对 A2/B1/B2/C1 四个候选等级计算似然，再乘当前先验得到后验。
   - 题目难度由 AI 标注（已有 `difficulty`），本地只做算术；
     短答按一道同档/高档题计入。
   - 等级只在后验 MAP 与当前不同且 `confidence >= 0.6` 时改变；
     升级仍可要求连续两次，降级可一次。
3. **历史与长期信号**
   - 讲评 prompt 附带最近 5~10 次检测摘要（文章等级、得分、难度分布、错因），
     让 AI 做趋势判断；本地仍保留最终决定权。
   - 查词/生词本增加 `cefr_band` 或频率档（AI 查词时顺带标注）；
     统计用户查得最多、复习最稳的词档，作为弱证据。
   - 复习评分（`review_logs.rating`）按词档聚合，纳入证据模型。
4. **UI**
   - 结果页显示「B1（置信度 0.62）/ 建议 B2（观察中）」；
   - 今日页可显示等级趋势（最近 4 周），不做复杂图表，先文字/小条形。
5. **验收标准**
   - 纯函数估计器单测：全对/全错/混合难度/缺失难度/边界等级；
   - 两个用户场景回放：连续简单题不应快速升级、连续高难度题应升级；
   - 旧库 v5 → v6 原地迁移，旧检测结果不回填、不阻塞。

### Phase 3：自适应出题与更强诊断（✅ 已完成）

1. **两阶段自适应**
   - 先出 3 道当前等级题；根据正确率再出 2 道高一档或低一档题，
     用“边界探测”替代固定配比；代价是多一次出题调用。
2. **题目质量校准**
   - AI 出题后增加一次“题目审核”pass：检查答案唯一、干扰项合理、
     是否必须读文章才能答；不合格题丢弃/重出。
   - 记录每题历史正确率（本地统计），逐步形成文章题库的难度校准。
3. **更强产出信号**
   - 短答从 1 题扩展到 1 题短答 + 1 题句子改写/翻译（按等级可选）；
   - AI 评分 rubric 固定为“内容 / 语法 / 词汇”三项，减少主观漂移。
4. **盲评与反作弊**
   - 等级评估与讲评分两次调用：讲评模型看到当前等级；
     等级评估模型不看当前等级（blind），减少锚定偏差。
   - 选项随机排序、同一天只允许一次正式检测；重做只练手不调级。
5. **长期复盘**
   - 每周一次 AI 复盘：汇总检测、生词、复习数据，输出“本周水平判断 +
     下周建议”；用户确认后才改等级。
6. **验收标准**
   - 自适应题目的难度选择有单测（mock AI）；
   - 盲评分数与当前等级的相关性可用历史数据回放；
   - 任何 AI 失败都不改画像，用户可跳过/重试。

## 学习统计页（2026-11-24）

**目标**：把已有的本地学习记录变成“看得见的积累”，而不是只有设置页里
几行数字。全部离线聚合，0 次 AI 调用。

**交付**：

- 新增 `services/stats_overview.py`：`StatsOverviewService.build()` 读取
  `daily_stats / words / reading_quizzes`，产出累计数字、26 周热力图、
  90 天累计曲线、近 30 天每日活动、词汇状态拆分、按等级的检测趋势与
  12 个成就；空库返回结构完整的全 0 快照。
- 新增 `gui/widgets/charts.py`：QPainter 自绘热力图、累计面积曲线、
  堆叠柱、词汇分段条、检测折线与热力图图例；颜色全部取
  `theme.py` 新增的 `CHART_*` 调色板，支持 hover tooltip 与低调主题切换。
- 新增 `gui/widgets/achievements.py`：3 列成就徽章网格，未解锁显示进度，
  解锁后切浅强调底 + 强调描边。
- 新增 `gui/pages/stats.py`：侧边栏「统计」页（页面栈索引 4，设置页顺延到 5），
  顶部 4 个累计指标 + 6 张图表卡片；`on_activated()` 时重新聚合。
- 主题测试更新导航期望为 5 个学习入口，并新增图表调色板 key / 热力阶梯
  单调性断言；GUI 冒烟测试更新页面栈数量为 6。

**验证**：

- 新增 `test_english_learner_stats_overview.py`（纯服务口径）与
  `test_english_learner_stats_page.py`（offscreen 页面 / 空态 / 主题切换 /
  失败兜底）；
- 全量 **678 passed**（`uv run pytest`），`ruff check` 与
  `ruff format --check` 通过；
- 图表色用 dataviz 校验脚本在浅色 `#FFFFFF` 与深色 `#252526` 卡片底上
  分别验证分类色与 ordinal 阶梯，无 FAIL；浅色下 aqua / yellow 的
  对比度 WARN 由页面汇总数字与直接标签作为 relief 通道。

**补充修复（同日）**：低调主题下热力图几乎不可见。根因有两个：一是
`HeatmapCalendar` 构造时没有数据，`sizeHint` 只有 1 周宽（46px），
`refresh()` 调 `set_days()` 后只 `update()` 没 `updateGeometry()`，
布局仍停在窄缝；二是暗色 `CHART_HEAT_0` 与卡片底 `#252526` 对比度约
1.05:1，26 周里的空白格完全消失。修复：`set_days()` 补 `updateGeometry()`；
单元格 13→18px、间距 3→4px；低调主题 0 档改为不填色（只保留网格描边），
1~4 档按“从深到浅”排列（`#1C5CAB / #256ABF / #3987E5 / #86B6EF`），
深色卡片上越亮表示越多。新增“26 周宽度”与“暗色空白格描边对比度 ≥1.25:1”
两个回归断言，全量 678 passed。

## 阅读页按钮精简与「换一篇」合并调级（2026-11-25）

**目标**：回译练习基本不用，阅读页不再保留独立入口；「调整难度」不再单独占
阅读页按钮，但保留原来的交互逻辑，入口放进「换一篇」弹窗。

**改动**：

- 阅读页移除「回译练习」「调整难度」两个按钮及其启用/禁用状态机；
  回译服务、弹窗与历史数据保留，阅读页不再有入口；
- 「换一篇」弹窗底部新增「调整难度…」链接按钮：点击后关闭换一篇弹窗，
  由阅读页打开原来的 `LevelFeedbackDialog`，继续走“快捷感受 + 自由文本 →
  重新定级 → 重写文章”的原流程；
- 「换一篇」输入框恢复原来的主题语义：只收集主题/方向，留空由 AI 随机选题，
  不再自动触发调级；`LevelFeedbackService` 也恢复原逻辑（输入即阅读反馈）；
- 弹窗通过 `mode()` 区分 `regenerate` / `adjust`，阅读页据此走
  `ArticleService.regenerate_today()` 或 `LevelFeedbackDialog`。

**测试**：

- 阅读页测试断言两个旧按钮不存在，并覆盖“主题输入 → 普通换一篇”
  “选择调整难度 → 打开原反馈弹窗”“空输入 → 随机换选题”三条分支；
- `RegenerateDialog` 测试补充默认模式与点击调整难度后的 `mode()/result()`；
- 相关测试与 `ruff check` / `ruff format --check` 通过。

## M7.0 真实文章库存储与种子（2026-11-25）

**目标**：为 M7 真实文章自动供给打底——内容进 SQLite、可校验、可导出，
启动时幂等种子；不联网、不改等级、不做供给决策（留给 M7.1）。

**改动**：

- schema v9：`articles` 增加 `source / source_url / source_ref`；`review_logs`
  增加 `mode`；新增 `real_texts`、`real_text_history`、`content_sources` 三张表。
  全部幂等建表 / 加列，不重建表；v8 旧库升级后旧文章默认 `generated`。
- `models/entities.py`：`Article` 来源字段；新增 `RealText` / `RealTextHistory` /
  `ContentSource` 冻结 dataclass；补 `load_json_list` / `dump_json_list` 辅助。
- `storage/repositories.py`：`RealTextRepo`（upsert / list_unread / mark_served /
  record_completion / mark_overridden / expire_abandoned / served_ids / history），
  `ContentSourceRepo`；`Database` 增加两个仓库属性。
- `services/real_text_library.py`：`corpus.json` 加载、字段校验（许可白名单、
  等级、词数、4 道选择题、HTML / Gutenberg 头尾）、`seed_real_texts()` 按
  `corpus_version` 只升不降。
- `AppContext.prepare_startup()` + `MainWindow` 启动调用：只读本地资源，
  内容为空 / 校验失败 / 种子失败只记日志，不阻塞启动。
- `export_service`：JSON / CSV 从 12 张表扩到 15 张，`articles` 导出带来源字段。
- `assets/real_texts/corpus.json`（`version=1`，2 篇 China Daily）与 `NOTICE.md`。

**测试**：新增 `tests/test_english_learner_real_text.py`（加载 / 校验 / 种子幂等
与只升不降 / 历史状态机 / 在线源表 / 生产语料结构）；存储测试补 v8→v9 升级与
来源字段往返；导出测试补三张新表。全量 **694 passed**；`ruff check` /
`ruff format --check` 通过。

**内容**：已入库 2 篇 China Daily（B1 277 词 / B2 445 词，`Personal use`，
仅限本机个人使用）。国内站点实测：China Daily、人民网英文、CGTN、新华网英文、
英文巴士可访问；Gutenberg 不可达（curl 000 / WebFetch 503）。

**待补**：A2 / C1 每档再补 2 篇；随后进入 M7.1。

---

## M7.1 ~ M7.4 交付（2026-11-25）

**目标**：把真实文章从「能入库」推进到「自动供给 → 阅读 → 本地判分 →
反馈驱动下一篇」，并补阅读剂量与语境识别复习；全程离线优先、0 新增 AI 类型。

**改动**：

- `services/real_text_supply.py`：G0~G10 硬门槛（开关 / 当天已有文章 / 每天一次 /
  活跃度 / 降级保护 / 均分 / 生词率 / 回归保护 / 调级保护 / 反馈间隔 / 候选），
  间隔表 success 3 / neutral 7 / struggle 14 / abandoned 10 / skip 7 天，
  候选按新鲜度 / 检测均分 / 生词率贴合度 / 题材差异打分，同分按 hash 确定性打散。
- `services/real_text_feedback.py`：完成 → outcome（struggle > success > neutral），
  写回 `real_text_history`；7 天弃读结算、换回 AI 记 `overridden/skip` 沿用仓库层。
- `ArticleService.serve_real_text()`：文章 + 预置题目 + 供给历史原子写入，
  任一步失败删除当天文章并返回 None，阅读页自动回退 AI 文章。
- `AppContext.prepare_startup()`：种子 → 弃读结算 → 今日决策 → 上架；
  失败只记日志，不阻塞启动；设置页新增「自动安排真实文章」开关。
- `ReadingQuizService.seed_bundled_quiz()` / `_submit_real_practice()`：真实文章
  `stage=2 / practice_mode=True`，提交阶段 0 AI、本地判分、用预置解析讲评，
  不写等级证据、不改画像；完成回写 score / self_report / outcome。
- 阅读页：真实文章 meta、顶部横幅、来源弹窗（`gui/real_text_source_dialog.py`）、
  「换回 AI 文章」（确认 → 原换一篇流程 → `mark_overridden`）；今日页标记真实文章。
- 阅读检测弹窗：真实文章标题 / 说明 / 自评 tooltip 改为练习口径。
- `services/stats_overview.py`：新增 `ReadingVolume`（累计 / 7 天 / 30 天词数、
  打开篇数、约合书本数），统计页新增「累计阅读」数字卡。
- `services/context_review.py`：`build_context_question()` 用挖空例句 + 3 个
  同词性 / 同词档干扰项；干扰项不得出现在原句里，不足 3 个回退看词回忆。
- 复习页：新词优先语境识别，可单卡「切换题型」；`review_logs.mode` 落库
  （context / spelling / recall）并进入 CSV 导出。
- `articles.source='real'` 已接入档内进度 / 难度提示过滤（D7，不污染 M6 口径）。

**测试**：新增 `test_english_learner_real_text_supply.py`（门槛 / 间隔 / 打分 /
outcome）、`test_english_learner_real_text_practice.py`（上架原子性 / 本地判分 /
反馈回写 / 0 AI 断言）、`test_english_learner_context_review.py`（题面 / 干扰项 /
回退 / 编排）；存储、导出、配置、统计、复习页补 mode 与阅读剂量用例。
全量 **748 passed**；`ruff check` / `ruff format --check` 通过。

**验收**：外部独立静态审查 3 轮通过。第 1 轮发现并修复：abandoned 间隔键不一致
（P1）、换一篇 / 调整难度未记 overridden（P2）、取消后残留 overridden 标记（P2）；
第 2 轮把“替换真实文章 → overridden”下沉到 `ArticleService.replace_today()`，
覆盖协作式取消下已写库的场景；第 3 轮确认无 P0/P1/P2。
报告见 `verification/VERIFICATION_M7.1-M7.4.md`，M7.0 报告见
`verification/VERIFICATION_M7.0.md`。

**待办**：A2 / C1 内容补到每档 2 篇；M7.6 内容包导入、M7.7 在线源与手动 URL 可选。

## M8 统计看板深化（2026-11-27）

**目标**：统计页从“做了多少”升级为“学得怎么样、接下来做什么”，把学习效果与
AI 用量从设置页收拢到统计页，并按重要程度重排布局（成就固定最后）。

**改动**：

- `services/stats_overview.py`：`StatsOverview` 新增 `today_active /
  due_forecast / due_today / overdue_words / word_bands / stalled_words /
  real_text`；`ReadingVolume` 增加 `completed_words / completed_articles /
  real_articles / generated_articles`；累计曲线支持 `cumulative_days`
  （0 = 全部历史）；成就增加 `unlocked_on`；`_longest_streak` 只算一次。
- `services/quiz_insights.py`（新增）：近 30 天完成且非练习的检测 → 错因 /
  技能 / 难度正确率 / 不知道比例，复用 `quiz_calibration` 纯函数。
- `storage/repositories.py`：`WordRepo.due_counts / count_overdue /
  count_stalled`；`ArticleRepo.list_reading_volume()`（只投影 4 列，不再读正文）；
  `QuizRepo.completed_article_ids()` 与 `list_formal_completed_light()`
  （不再反序列化答案 / 讲评 / 产出题大 JSON）。
- `models/entities.py`：新增 `QuizSummary` 轻量检测摘要。
- `services/app_context.py`：`stats_overview(cumulative_days=...)` 注入
  `real_text_repo`；新增 `quiz_insights()`。
- `gui/widgets/charts.py`：新增 `DueForecastChart`（未来 7 天负载）与
  `HBarChart`（错因横条），颜色全部取自主题调色板。
- `gui/widgets/achievements.py`：解锁徽章显示“已解锁 · MM-DD”，tooltip 带日期。
- `gui/pages/common.py`：新增公共 `MetricTile`；`StatCard` 支持 `set_caption`。
- `gui/pages/stats.py`：布局重排为「指标卡 → 学习效果 / AI 用量 → 热力图 →
  累计 / 近 30 天 → 检测 / 错因 → 词汇 / 复习负载 → 真实文章 → 成就」；
  新增学习效果、AI 用量、复习负载、错因、真实文章卡；累计曲线窗口切换；
  少数据时收起趋势卡；顶部指标卡最小宽度；低调主题下标题 / 说明 / 指标名
  全部切英文，窗口下拉与图表调色板同步。
- `gui/pages/settings.py`：删除学习效果卡与 AI 用量摘要，只保留运行日志入口。

**测试**：新增 `test_english_learner_quiz_insights.py`；`stats_overview` 补
复习负载 / 逾期 / 词档 / 停滞词 / 严格阅读剂量 / 累计窗口 / 成就解锁日 /
真实文章统计；`stats_page` 补新卡片 / 成就最后 / 折叠 / 窗口切换 / 低调主题；
`metrics_page` 与 `usage_dialogs` 的设置页用例改为统计页目标。
全量 **786 passed**；`ruff check` / `ruff format --check` 通过。

**验收**：外部独立静态审查 2 轮。第 1 轮发现 P2 累计增量口径（首个点已含窗口
第一天，全部窗口下少算最早一天）、P3 未作答稀释“不知道”比例、P3 部分统计字段
未接界面，均已修复并补回归测试；第 2 轮确认无 P0 / P1 / P2。报告见
`verification/VERIFICATION_M8.md`。

**待办**：热力图点击跳转当天文章（需要 MainWindow 路由与 ReaderPage 打开指定日期）。

## 单词发音（2026-12-04）

**目标**：在释义卡、生词本详情、复习卡三处提供单词美式发音；有道在线下载一次，
之后读本地缓存离线播放；失败只提示，再点即重试；不引入系统 TTS 或设置页。

**改动**：

- `services/pronunciation.py`（新增）：固定有道美音 `type=2`；按规范化单词的
  sha1 生成缓存路径（`%APPDATA%/EnglishLearner/audio/youdao-us/`）；下载与缓存
  命中统一用 MP3 头（ID3 / MPEG 帧同步）校验；`.part` 原子写入；失败不写负面
  缓存；超过 200MB 按 mtime 做 LRU 并保留刚写入文件。
- `gui/audio.py`（新增）：共享 `PronunciationPlayer` 单例；`QMediaPlayer` +
  `QAudioOutput` 播放本地 MP3；未命中时用 `TaskSlot` 后台下载；请求代次丢弃
  “worker 已结束、信号仍在队列”的迟到结果；同词在途复用请求；旧播放 / 旧下载
  总会被新请求打断；`FormatError` 时先标记可疑缓存，下次请求该词再删除或改名
  `.bad`；`shutdown()` 收尾线程。
- `gui/widgets/speaker_button.py`（新增）：纯图标小喇叭按钮，QPainter 自绘，
  无 emoji / 图标字体，颜色走 QSS `#speakerButton`，不抢焦点。
- `gui/widgets/word_panel.py`：新增 `pronounce_requested` 信号与图标按钮；
  `gui/pages/reader.py` 连接共享播放器，失败写状态栏。
- `gui/pages/vocabulary.py`：详情音标行新增图标按钮，播放当前选中词。
- `gui/pages/review.py`：复习卡音标行新增图标按钮；看词正面显示，拼写 / 语境
  正面隐藏，翻面或作答后显示。
- `gui/theme.py`：新增 `#speakerButton` 的默认 / hover / pressed / disabled 配色。
- `gui/i18n.py`：不新增按钮文案（纯图标），移除临时用过的“发音”映射。
- `gui/main_window.py` / `app.py`：正常关闭与 `QApplication.quit()` 重启路径
  都会调用 `shutdown_pronunciation_player()`。
- `DailyEnglish.spec`：保留 `plugins/multimedia/windowsmediaplugin.dll` 与
  `Qt6Network.dll`（`Qt6Multimedia.dll` 依赖后者），不收集 QtTextToSpeech。
- 文档：ARCHITECTURE 文件地图与「单词发音」小节；PROGRESS 看板与当前能力。

**测试**：新增 `test_english_learner_pronunciation.py`（13 个）与
`test_english_learner_audio.py`（12 个），并在 reader / review / vocabulary
页面测试中补发音用例。实际运行发音服务 13、播放器 12、生词本 24、复习 41、
阅读 40、主题 21、GUI 冒烟 13，共 **165 个用例全部通过**；
`ruff check` 与 `ruff format --check` 通过；未跑全量。

**验收**：外部独立静态审查。第 1 轮发现 P1（已结束 worker 的排队结果覆盖新词）、
P2（`quit()` 重启路径未收尾下载线程）、P3（坏缓存永久失败、同词重复下载），
均已修复并补回归测试；第 2 轮确认 P1/P2 修复且无新 P0/P1/P2；第 3 轮确认
图标化与 P3 修复。报告见 `verification/VERIFICATION_单词发音.md`。

**遗留（P3 观察）**：同一单词下载在途时再次点击静默复用，不显示“正在下载”；
A→B→A 快速切换时极低概率仍可能有两个旧 worker 争用同一个 `.part`；页面切走
时不会主动 `stop()` 播放。以上不影响主流程，后续按需处理。

## 词组与语法解析 PG1 ~ PG3（2026-12-14）

**目标**：先落短语闭环——数据库能区分单词 / 短语，阅读页拖选 2~6 个词可查短语、
缓存、加入生词本，且双击单词链路逐字节不变；句子解析服务留到 PG4。

**改动**：

- `models/entities.py`：`Word` 增加 `kind` / `extra` 与 `is_phrase`；
  新增 `SentenceNote`（句子解析缓存模型）。
- `storage/db.py`：`SCHEMA_VERSION` 10 → 11；`words` 增加 `kind` / `extra_json`；
  新增 `sentence_notes` 表与文章索引；`if version < 11` 分支幂等补列；
  `Database.sentence_notes` 仓库入口。
- `storage/repositories/sentence_notes.py`（新增）：`get / upsert / list_all`，
  `article_id` 为空时用 `IS` 匹配，写入先查后插 / 更新。
- `storage/repositories/words.py`：upsert / seed 两条 SQL 增加 `kind` / `extra_json`；
  短语类型只升不降，空 extra 不覆盖已有短语信息。
- `services/export_service.py`：新增 `sentence_notes` 表标签、顺序、CSV 列与快照；
  `words` CSV 增加 `kind` / `extra`；构造函数注入 `SentenceNoteRepo`。
- `services/app_context.py`：新增 `sentence_note_repo` / `phrase_service()`；
  导出服务注入句子解析仓库。
- `services/selection.py`（新增）：`Selection`、`normalize_phrase()`、
  `classify_selection()`、`sentence_digest()`；先句子、再短语、最后单词。
- `services/prompts.py`：`PROMPT_VERSION = "pg-1"`；新增 `MEMORY_TASK_PHRASE`
  与 `build_phrase_messages()`（类型 / 语境义 / 结构 / 用法 / 例句 / 易混）。
- `services/phrase_service.py`（新增）：短语缓存优先、旧版按需重查、
  已入本不自动覆盖、失败抛 `AIError`、**不写 word_forms**。
- `gui/widgets/article_view.py`：新增 `selection_released` 信号与
  `selection_rect()`；左键释放时取选区并把 `U+2029` 换成空格。
- `gui/widgets/selection_toolbar.py`（新增）：单按钮浮条、选区锚点定位、
  4 秒自动收起。
- `gui/widgets/explanation_panel.py`（新增）：短语卡（类型 / 语境义 / 结构 /
  用法 / 例句 / 易混 / 加入生词本 / 按本句重查）与加载 / 出错状态。
- `gui/explain_controller.py`（新增）：选区 → 浮条 → 短语查询的编排器；
  独立 `TaskSlot`，与查词 / 生成槽位互不争用；页面通过窄回调解耦。
- `gui/pages/reader.py`：接入解释 controller；切文章 / 缩放 / Esc / 单击 /
  滚动 / 取消 / 关闭窗口都会收起浮层；`_start_enrich()` 增加 `kind == "word"` 守卫。
- `gui/pages/vocabulary.py`：短语详情显示结构 / 用法 / 易混，隐藏发音按钮。
- `gui/widgets/word_panel.py`：短语（防御性场景）隐藏发音按钮。
- `gui/theme.py` / `gui/i18n.py`：浮条 QSS（只用 palette 占位符）与英文按钮文案。

**测试**：新增 `test_english_learner_selection.py`、`test_english_learner_phrase_service.py`、
`test_english_learner_explanation_panel.py`；扩展 storage / export / reader /
vocabulary 测试。实际运行全量 `uv run pytest -q` 全部通过；
`ruff check` 与 `ruff format --check` 通过。

**未做**：PG4 句子解析（句子按钮当前只给状态栏提示）、PG5 复习 / 统计口径收口、
PG6 语法联动。

**验收**：外部独立静态审查（报告见 `verification/VERIFICATION_PG1-PG3.md`）。
第 1 轮发现 P2：`_on_cancel_clicked()` 在短语取消分支之前无条件清空
`_real_override_ref`，并行生成真实文章替换时可能丢失 overridden 标记；
已将清理移到真正取消主槽位之后，并补三条取消路径的回归测试。
第 2 轮复验确认 P2 修复且无新 P0/P1/P2，验收通过。

## AGENT.md 精简与开工链路收口（2026-12-14）

**目标**：把 `AGENT.md` 从“CLAUDE.md 全文迁移”整理成只放长期有效约定的
工程上下文，删除与 PROGRESS / HISTORY 重复的里程碑流水账，并消除新旧计划
文档之间的开工歧义。

**改动**：

- `AGENT.md`：216 行 → 约 126 行；删除 M0~M8 / M6.x / M7.x 历史状态；
  保留项目简介、命令、开工协议、文档索引、硬性约定 1~11、测试策略、环境注意；
  当前状态只保留“唯一看板 / 当前阶段 / 当前计划”三条。
- 线程规则补充 `TaskSlot`：新代码优先用槽位包装，由槽位统一持有线程、
  忙闲配对、取消与回收。
- 开工协议与文档索引：当前计划只指向 `PHRASE_GRAMMAR.md`；
  `AI_TASKS.md` 标为历史参考，`M7_REAL_TEXT.md` 标为可选排期。
- `PROGRESS.md`：顶部阅读指南与第 5 节同步，不再从 AI_TASKS / M7 取里程碑。
- `AI_TASKS.md` / `M7_REAL_TEXT.md`：顶部与正文统一改为历史 / 可选口径，
  删除“执行以本文为准”“从 M7.0 开始”等旧指令。
- `PRODUCT.md`：同步当前状态，新增 PG 里程碑行。

**验收**：外部独立静态审查（报告见 `verification/VERIFICATION_AGENT.md`）。
第 1 轮发现 P2（旧计划可能被当作当前执行依据）与 P3（线程规则未提 TaskSlot）；
第 2 轮确认修复，但发现 PROGRESS 顶部与两份旧计划正文残留旧口径；
第 3 轮确认全部消除、验收通过。文档改动未跑测试，仅做静态一致性检查。

## 词组与语法解析 PG4 ~ PG5（2026-12-14）

**目标**：完成句子解析闭环，并把短语进入生词本后的复习 / 统计 / 导出链路收口。

**PG4 句子解析**：

- `services/prompts.py`：`PROMPT_VERSION = "pg-2"`；新增 `MEMORY_TASK_SENTENCE`
  与 `build_sentence_messages()`（主干 / 成分 / 语法点 / 直译 / 自然翻译 /
  可模仿句型，限定 `chunks ≤6`、`grammar_points ≤3`）。
- `services/sentence_service.py`（新增）：`SENTENCE_ANALYSIS_VERSION = 1`；
  本地校验（≥3 词、≤400 字符、拒绝中文）→ sha1 → 按
  `(article_id, sentence_hash)` 查 `sentence_notes` → 未命中才调 AI →
  严格校验必填字段后落库；`SENTENCE_TIMEOUT_SECONDS = 90`，
  `temperature=0.2`、`max_tokens=15000`、`task="句子解析"`。
- `services/app_context.py`：新增 `sentence_service()`。
- `gui/widgets/explanation_panel.py`：新增 `SentencePage` 与
  `show_sentence()`；`QStackedWidget` 增加句子页。
- `gui/explain_controller.py`：实现 `_start_sentence_explain()`、
  `_on_sentence_ready()`、`_on_sentence_failed()`；与短语共用槽位、浮条、
  定位和取消；新选区到来时先取消旧任务，迟到结果按选区类型丢弃。
- `models/entities.py`：修正 `SentenceNote.from_row()` 把版本 0 误当成 1 的
  问题（只应在列为 NULL 时回退 1），保证旧版缓存能触发重解析。

**PG5 生词本 / 复习 / 统计兼容**：

- `gui/pages/review.py`：短语自动回退看词回忆（沿用 `build_spelling_prompt`
  返回 None）；背面新增只读「结构 / 用法 / 易混」区块；词性显示为「短语」；
  所有发音入口对短语隐藏，`_pronounce_current()` 增加防御判断。
- 语境挖空继续由 `context_review.build_context_question()` 对含空格词形返回
  None，短语不会出语境题。
- `gui/pages/stats.py` / `gui/pages/today.py` / `gui/widgets/charts.py`：
  「累计生词」文案改为「累计词汇」，提示明确包含单词与短语；口径仍为
  `words.in_vocabulary = 1`，不拆分数。
- `services/stats_overview.py`：同步文案与注释，成就说明改为「累计词汇」。
- 生词本短语展示、导出 `kind / extra`、`sentence_notes` 均为 PG1 / PG3 已有，
  本次补回归测试。

**测试**：

- 新增 `tests/test_english_learner_sentence_service.py`：AI 调用参数、缓存命中、
  按文章隔离、`force` 重解析、版本升级、非法输入、缺字段、JSON 失败、
  AI 失败不落库、chunks / grammar 截断、学习者记忆注入。
- `tests/test_english_learner_explanation_panel.py`：句子卡字段、加载、
  空字段隐藏。
- `tests/test_english_learner_reader.py`：句子按钮接线、句子卡渲染、
  迟到结果丢弃、失败卡。
- `tests/test_english_learner_review_page.py`：短语看词回忆、发音隐藏、
  背面结构 / 用法 / 易混、语境题回退。
- `tests/test_english_learner_stats_overview.py`：短语计入累计词汇。
- 实际运行全量 `uv run pytest -q`（939 个用例）全部通过；
  `ruff check` 与 `ruff format --check` 通过。

**外部验收后的修正**：

- 句子卡 `takeaway` 前缀重复：prompt 示例改为裸句型，`normalize_takeaway()`
  在落库前剥掉模型自带前缀；渲染端复用同一函数，旧缓存（version=1）也不会
  重复显示，无需升版本触发重解析；
- 同类型新选区的迟到结果：增加请求代次与内容比对双重守卫，旧句子 / 旧短语
  不会渲染到新选区；`shutdown()` 同时失效代次并清空选区；
- 2 词 `Make it.` 的死路：句子判定与服务层共用 `MIN_SENTENCE_WORDS = 3`，
  不再弹出必然失败的「解析句子」；
- 统计 / 周复盘文案统一为「累计词汇 / 新增词汇」，累计曲线图例与每日活动
  tooltip 同步；`BUTTON_EN` 补「词汇 / 新增词汇」，低调主题下指标按钮不再漏译。

**未做**：PG6 语法联动（检测错题深链句子解析、周复盘语法统计），属于可选增强，
需触碰阅读检测契约，等首版真实使用后再排期。

**外部验收**：`verification/VERIFICATION_PG4-PG5.md`。共 3 轮（全量 → 复验 →
收尾），第 3 轮确认无 P0/P1/P2，验收通过。第 1~3 轮发现并修复：takeaway 前缀
重复（含旧缓存渲染路径）、同类型新选区迟到结果、`Make it.` 必然失败入口、
`shutdown()` 未失效请求；第 3 轮后的 P3 文案 / i18n 修正未再追加轮次。

## 类大小口径调整与阅读检测服务拆分（2026-12-14）

**背景**：按 AST 统计，项目里有 7 个类超过旧的“约 500 行”约定；其中
`ReadingQuizService` 约 1088 有效行、47 个方法，混合了出题、判分、调级与落库。

**改动**：

- `AGENT.md` 第 11 条：类大小改为**有效代码行**（去掉空行、纯注释）
  ≤700；500~700 为观察区，若有两个以上不相关职责或方法数 >30 仍应拆分；
  超过 700 行必须先拆分再继续加职责。
- 新增 `services/quiz/generator.py`：`QuizGenerator`，承接两轮出题、题型 /
  角度抽样、题干避让、题目审核、选项打乱与薄弱技能。
- 新增 `services/quiz/grader.py`：`QuizGrader` 与 `GradedSubmission`，
  承接并行盲评 + 讲评、JSON / 缺分数重试、产出题解析与本地证据。
- 新增 `services/quiz/level_resolver.py`：`LevelResolver` 与
  `LevelResolution`，承接后验观测、连续证据策略、讲评文案与画像字段合并。
- `services/quiz/service.py`：`ReadingQuizService` 缩到约 452 有效行 / 16 个
  方法，保留编排、缓存、第二轮推进、提交、真实文章练习与落库；保留
  `generate_stage_one` / `generate_stage_two` / `_pick_*` / `_avoid_stems` /
  `_weak_skills` 门面，旧调用与测试无需改动。
- `services/quiz/__init__.py`、`services/reading_quiz_service.py` 与
  `ARCHITECTURE.md` 同步分层说明。

**验证**：`uv run pytest -q` 全量 939 个用例通过；`ruff check` 与
`ruff format --check` 通过。外部独立静态验收第 1 轮确认无 P0/P1/P2，
报告见 `verification/VERIFICATION_READING_QUIZ_SPLIT.md`。

**后续**：按同一口径，下一批候选是 `ReviewPage`（约 1088 有效行）、
`ReadingQuizDialog`（约 937）、`StatsPage`（约 849）。

## 查词释义格式改版 m9-2a：去英文义项、每义项一条短例句（2026-12-17）

**背景**：用户反馈 AI 查词同时返回中文义项与英文义项释义，信息重复；希望只保留
中文义项，并为每种意思各配一条短例句示例。

**改动**：

- 查词 prompt（`PROMPT_VERSION` → `m9-2a`）：`meanings` 数组每项改为
  `{pos, meaning_cn, example_en, example_cn, in_context}`，不再返回
  `meaning_en` 与顶层单一例句；每个义项配一条 ≤12 词的 en+cn 短例句，并明确
  "义项只写中文，不要英文释义"；预取与短语 prompt 同步去掉 `meaning_en`。
- `format_meanings` 改为三元组（中文义项, 英文例句, 例句中文翻译）：例句按义项
  位次编号串成单行（`1. ... 2. ...`，与释义同一存储口径），第 N 条例句对应第 N
  个义项；某义项缺例句跳过但编号不错位；旧扁平格式仍兜底（忽略 `meaning_en`）。
- `DEFINITION_VERSION` 2→3：未入生词本的旧缓存词条下次查词自动重查一次升级；
  已入生词本的保留用户编辑、仅提示「按本句重查」；`words.meaning_en` 列与旧数据
  保留，界面不再展示。
- GUI 删除英文义项释义行（复习卡、阅读释义卡、短语解析卡、复习求助弹窗、
  `wordMeaningEn` QSS）；例句标签按编号拆行显示；`meaning_text.display_meaning_text`
  复用于例句。
- 拼写题与语境识别题适配编号例句串：`models.entities` 新增 `split_sense_text` /
  `strip_sense_mark`，两处题面都拆成单条例句、取第一条能挖空的并剥掉编号，
  不再出现多空与 `N. ` 前缀；记忆方法 / 复习求助 prompt 例句行只带第一条例句。

**验证**：`uv run pytest -q` 全量通过（946 个用例）；`ruff check` 与
`ruff format --check` 通过。

**外部验收**：`verification/VERIFICATION_M9-2A_DEFINITION_FORMAT.md`。共 2 轮
（全量 → 复验），复验确认无遗留 P0/P1/P2，验收通过。第 1 轮发现并修复：语境
识别题兜底分支整串挖空编号例句（P2）、mnemonic / 求助 prompt 残留英文释义行与
整串例句、求助弹窗义项串未拆行（P3）；`split_sense_text` 拆分启发式边界记录为
遗留观察项。

## v0.3.1 修正：生词本详情展示例句、移除复习状态行（2026-12-17）

**背景**：查词释义改版后每个义项都带例句，但生词本详情没有例句区块；详情里的
复习状态行（状态 / 易度 / 间隔 / 下次复习）与列表列重复，用户要求去掉。

**改动**：

- `gui/pages/vocabulary.py`：详情面板「中文释义」下方新增只读「例句」区块
  （`wordExampleEn` + `wordExampleCn`，按编号拆行显示，支持选中复制；无例句时
  标题与标签一并隐藏）。
- `gui/pages/vocabulary.py`：删除 `_srs_label` 及填充逻辑，原位置改为分割线
  （`QFrame` + `divider` 样式），隔开释义区与原文 / 出处 / 记忆方法区。
- `tests/test_english_learner_vocabulary_page.py`：新增编号例句逐行展示、无例句
  隐藏两个用例；原状态行断言改为断言无 `_srs_label` 且详情区有一条分割线。

**验证**：`uv run pytest -q` 全量通过（948 个用例）；`ruff check` 与
`ruff format --check` 通过。

## 每日文章主题池加入金融经济类并加大占比，移除 travel（2026-12-17）

**背景**：用户对金融、经济内容更感兴趣，要求主题池加入相关主题且比例偏高。
原池 8 个主题（science / psychology / history / technology / health /
environment / culture / travel）没有任何金融经济类；随后用户要求去掉 travel。

**改动**：

- `services/article_service.py`：`TOPICS` 调整为 12 项——移除 `travel`，新增
  5 个金融经济类主题：`economy`（宏观经济与日常经济现象）、`business`
  （商业与公司故事）、`investing`（投资与金融市场）、`personal finance`
  （个人理财）、`money`（货币与金融史），占比 5/12 ≈ 42%；与非金融主题
  交错排列，避免连续多天同领域。轮换仍是按日期序号对 `len(TOPICS)` 取模，
  “换一篇”的随机避开逻辑不变，金融类多占随机备选池的比例属预期效果。
- `tests/test_english_learner_article.py`：新增
  `test_topics_pool_weights_finance`，断言 5 个金融主题都在池内且占比
  ≥ 1/3，防止后续误删；原“换一篇”用例中写死的当日主题（history）改为按
  `TOPICS[日期序号 % len(TOPICS)]` 动态计算，池子增删主题不再需要改断言。

**验证**：`uv run pytest tests/test_english_learner_article.py -q` 通过
（41 个用例，含新增 1 个）；`ruff check` 与 `ruff format --check` 通过。
按测试策略本次为单模块改动，未跑全量。

## 单实例控制：禁止多开，重复启动时唤醒已有窗口（2026-12-17）

**背景**：应用此前可以多开，多个进程同时读写同一个 SQLite / 配置 / 备份目录，
存在互相覆盖与重启导入数据库争抢文件的风险。

**改动**：

- 新增 `gui/single_instance.py`：`SingleInstanceGuard` 用 `QLockFile`（锁文件
  `数据目录/app.lock`，`setStaleLockTime(0)` 只按进程存活判断过期）保证互斥；
  持有锁的实例通过 `QLocalServer` 监听唤醒通道（名称由锁路径哈希推导，隔离
  不同数据目录 / 用户），重复启动的实例通过 `QLocalSocket` 发消息并等待 ack，
  已运行实例收到后把主窗口还原并置前，随后第二个实例直接退出；唤醒失败时
  弹出提示。模块同时维护当前守卫引用，供重启流程释放 / 恢复。
- `app.py`：`QApplication` 创建后、样式 / 遮罩 / 建库之前调用
  `acquire_single_instance()`，失败直接 `return 0`；配置向导取消、启动异常、
  正常退出三个出口释放实例锁；主窗口创建后登记到唤醒回调。
- `gui/pages/settings.py`：「导入数据库 → 立即重启」在拉起新进程前先
  `release_single_instance()`，避免新进程被旧进程持有的锁挡住；拉起失败时
  `restore_single_instance()` 重新拿回锁再提示手动重启。
- 新增 `tests/test_english_learner_single_instance.py`：覆盖互斥获取 / 释放、
  幂等释放、唤醒回调触发、无实例时通知返回 False、通道名随锁路径区分、
  重启前释放与失败恢复。

**验证**：`.venv/Scripts/python.exe -m pytest tests/test_english_learner_single_instance.py -q`
通过（6 个用例）；`ruff check` 与 `ruff format --check` 通过。按测试策略本次为
单模块改动，未跑全量。

## 美式音标速查弹窗与三处入口（2026-12-18）

**背景**：用户希望把常用音标（中文近似提示 + 例词 + 记忆小窍门）内置到应用里，
并指定按美式音标呈现。已核对 17 个元音 + 24 个辅音共 41 个符号与例词均正确；
弹窗内额外注明“长/短不只是拖长音”与 KK 音标符号差异。

**改动**：

- 新增 `services/phonetics_reference.py`：纯数据模块（不依赖 PySide6），定义
  `PhoneticEntry` / `PhoneticGroup`、17 个元音、24 个辅音、`PHONETIC_GROUPS`
  与 4 条 `PHONETIC_TIPS`。
- 新增 `gui/phonetics_dialog.py`：`PhoneticsDialog(QDialog)` 只读展示元音表、
  辅音表与记忆小窍门；例词旁 `SpeakerButton` 复用共享 `pronunciation_player()`
  播放美式发音，失败写入底部状态栏；底部「关闭」按钮。
- `gui/widgets/phonetics_button.py`（后续调整）：新增 `PhoneticsChartButton`
  图标按钮，`QPainter` 自绘「/ə/」（schwa，最具代表性的音标），不设
  font-family、颜色取调色板，随字体链与两套主题变化；不抢焦点。
- `gui/widgets/word_panel.py`：新增 `phonetics_help_requested` 信号与音标行
  「/ə/」图标按钮，控件只发信号不创建窗口。
- `gui/pages/reader.py`：释义卡信号连到 `_on_phonetics_help_requested`，打开
  模态 `PhoneticsDialog(parent=self)`。
- `gui/pages/vocabulary.py`：详情音标行新增「/ə/」图标按钮（短语详情下仍可用）。
- `gui/pages/settings.py`：阅读卡片后新增「音标表」卡片与「打开音标表」按钮
  （表单场景保留文字按钮）。
- `gui/theme.py` 新增 `QLabel#phoneticSymbol`、`QPushButton#phoneticsChartButton`
  样式（后者与小喇叭同一套状态色）；`gui/i18n.py` 补充
  「打开音标表」低调模式英文翻译（图标按钮无文字，不需要翻译条目）。
- 新增 `tests/test_english_learner_phonetics.py`：覆盖数据完整性、弹窗渲染、
  例词点读成功 / 错误状态、图标按钮形态、三处入口（11 个用例）。
- 外部独立验收通过（第 1 轮无 P0/P1/P2），报告见
  `verification/VERIFICATION_PHONETICS.md`。

**验证**：`uv run --no-sync pytest tests/test_english_learner_phonetics.py -q`
通过（11 个用例）；相关既有测试
`test_english_learner_reader.py`、`test_english_learner_vocabulary_page.py`、
`test_english_learner_settings_export.py`、`test_english_learner_theme.py`
通过；`ruff check` 与 `ruff format --check` 通过。按测试策略
本次为单模块相关改动，未跑全量。

**后续调整（2026-12-18，入口按钮改图标）**：用户反馈低调主题下生词本详情
音标行的「Phonetic chart」文字链接太显眼，要求改为图标。阅读页释义卡与
生词本详情两处入口统一换成 `PhoneticsChartButton`（自绘「/ə/」），设置页
入口保留文字按钮；验证同上（phonetics / vocabulary / theme / reader 共
113 个用例通过，ruff 通过）。

**后续调整（2026-12-18，例词标注完整音标）**：用户要求速查表例词右侧标注
该词完整音标（如 pen /pen/）。`PhoneticEntry` 新增 `example_phonetic` 字段，
41 个例词补齐美式音标（与表内符号体系一致：/goʊ/、/ɛ/、/ɝ/，双音节词标
主重音，如 father /ˈfɑðɚ/、teacher /ˈtitʃɚ/）；弹窗例词列渲染为
「单词 + 音标 + 喇叭」，音标用 `wordPhonetic` 弱化样式、可选中复制；
测试新增「例词音标斜杠包裹且包含本行符号」断言与渲染抽查
（/pɛn/、/ˈfɑðɚ/、/ˈmɛʒɚ/），`tests/test_english_learner_phonetics.py`
11 个用例通过，ruff 通过。

## 查词音标口径统一改为美式（2026-12-18）

**背景**：用户发现生词本里 loan 的音标是英式 /ləʊn/（双元音 /əʊ/ 是英式
记号），而应用产品口径是美式英语（v0.3.3 的音标速查表也是美式符号体系）。
根因：四处产出音标的 prompt（查词 / 预取 / 短语 / 文章难词表）都只写
「用国际音标」，未指定口音，模型默认返回英式 DJ 音标。

**改动**：
- `services/prompts.py`：四处 prompt 明确要求美式英语音标
  （General American，/oʊ/ 不写 /əʊ/、/ɛ/ 不写 /e/、儿化用 /ɝ/ /ɚ/、
  不用长音符 /ː/，以 loan /loʊn/ 为例）；短语 prompt 原本没有音标规则，
  补一条（编号顺延至 9）；`PROMPT_VERSION` 递增为 `m9-3`。
- 新增 `services/phonetic_style.py`：`to_american()` 兜底规范化，把模型
  偶尔带回的英式记号（əʊ、ɒ、ɜː、eə/ɪə/ʊə、独立 e、长音符）转换成
  速查表符号体系；纯字符串替换、幂等，套在四个 AI 返回解析点上
  （查词 `_request_definition`、预取、短语、文章 glossary）。
- `DEFINITION_VERSION` 3 → 4、`PHRASE_DEFINITION_VERSION` 1 → 2：
  未入生词本的旧缓存词条双击时自动重查；已入生词本的词条保留用户
  可能编辑过的释义，卡片提示「音标可能是英式」并由用户点
  「按本句重查」手动刷新。
- 三处「旧版缓存」提示文案同步更新（`word_panel` / `explanation_panel` /
  `explain_controller`），对音标口径场景也说得通。
- `tests/test_english_learner_phonetics.py` 新增 `to_american` 两组用例
  （英式→美式 8 例、美式与 /eɪ/ 不变 8 例）。

**验证**：相关测试 166 个用例通过（phonetics 13 + dictionary + phrase +
prefetch + enrich + reader + learner_memory + explanation_panel + article），
`ruff check` 与 `ruff format --check` 通过。按测试策略未跑全量。

**后续调整（2026-12-18，存量音标本地迁移 v12）**：用户指出上一轮修复只覆盖
新查的词，生词本里已有的英式音标没有刷新入口（已入本的词条不自动重查，
「按本句重查」入口只在阅读页双击时出现）。由于英式→美式记号转换是确定性
字符串替换，无需调 AI：新增 v11 → v12 数据库迁移，启动时对全部
`words.phonetic` 跑一遍与 `to_american` 同语义的 SQL REPLACE 链（占位符
`@EI@` 保护 /eɪ/ 不被独立 /e/→/ɛ/ 误伤），只改音标一列——释义、例句、
`definition_version`、`in_vocabulary` 全部不动，已入生词本的词条同样
零成本转换。`phonetic_style` 与 db.py 迁移两处规则注释互指，要求同步维护。
一次性脚本比对两份实现对 16 组音标输出完全一致（含 eə、ɜː、ɒ、长音符、
美式原样、空串）。`tests/test_english_learner_storage.py` 新增
`test_migrate_v11_database_converts_phonetics_to_american`。涉及 schema
迁移，按测试策略跑全量：969 个用例通过（进度 100% 后进程在 Qt 退出阶段
segfault，属 offscreen 环境已知现象，不影响用例结果），ruff 通过。

**后续调整（2026-12-18，复习页音标表入口 + 牛津式 "(r)" 记号补全）**：
用户要求复习页答案信息行（音标 + 词性 + 小喇叭）也加音标表入口，并从
截图发现 officer 的音标 /əˈfɪsə(r)/ 是牛津式英式双标记号——"(r)" 表示
美式带 r，v12 的转换规则没覆盖。改动：
- `gui/pages/review.py`：音标行小喇叭右侧新增 `PhoneticsChartButton`
  （与阅读释义卡同款自绘「/ə/」），点击弹出模态 `PhoneticsDialog`。
  按钮常驻显示：音标表是通用参考、不含当前词信息，正面点开也不泄题。
  这是音标表第 4 处入口（设置页 / 阅读释义卡 / 生词本详情 / 复习页）。
- `services/phonetic_style.py` 补牛津式规则：ə(r)→ɚ、eə(r)/ɪə(r)/ʊə(r)→
  ɛr/ɪr/ʊr、ɜː(r)→ɝ、其余元音后的 (r)→r（如 kɑː(r)→kɑr）。
- `storage/db.py`：UPDATE 抽成模块级常量 `PHONETIC_AMERICAN_UPDATE`
  （v12/v13 分支共用一份 SQL），升 v13 重跑同一幂等 UPDATE——防 v12
  已经执行过的库错过新增的 "(r)" 规则（美式记号不命中任何规则，重跑无害）。
- 测试：to_american 补 5 组 "(r)" 用例（officer/here/car/teacher/fair，
  其中 fair 期望值曾漏写重音符「ˈ」属用例笔误已修正）；迁移测试补 3 条
  牛津式数据并把 user_version 断言更新为 13；phonetics 新增
  `test_review_page_opens_phonetics_dialog`（monkeypatch 假弹窗，断言
  parent 是复习页）。一次性脚本交叉验证 SQL 与 Python 两份实现 19 组
  输出完全一致。全量 pytest 970 个用例通过（Qt 退出阶段 segfault 同前，
  不影响结果），ruff check / format 通过。

**后续调整（2026-12-18，复习页音标表入口改为翻面后显示）**：用户反馈
语境题正面（例句挖空 + 选项，还没翻面）不该出现音标表入口——「/ə/」图标
在干净的题面上容易被误当成音标。改为与音标行同步显隐：`review.py` 的
`_apply_word` 默认隐藏，看词回忆正面（本来就有音标行）与各题型翻面后
跟随 `_phonetic_label` 显示（拼写 / 语境 / 双阶段默写正面全部隐藏），
共 8 处显隐点同步。测试：语境题用例补「正面隐藏 → 答题翻面后显示」
断言，拼写正面用例补隐藏断言，phonetics 入口用例改为 `start_session`
后点击（贴近真实路径）。review_page + phonetics 57 个用例通过，
ruff check / format 通过（GUI 显隐单模块改动，按测试策略未跑全量）。

## 发布 v0.3.4（2026-12-18）

- 版本号 0.3.3 → 0.3.4（pyproject.toml + `__init__.py`），`uv lock --offline`
  同步（无依赖变化）。
- 本版包含：查词音标口径统一美式（prompt + to_american 兜底）、存量音标
  本地迁移（v12/v13，含牛津式 "(r)" 记号）、复习页音标表入口（翻面后显示）。
- 打包 Windows 单文件 exe：第一次失败（PyInstaller 删除旧 exe 时
  PermissionError，文件被瞬时占用），确认无进程后手动删除重打包成功；
  `--version` 冒烟输出 english-learner 0.3.4。
- 产出 `dist/DailyEnglish-v0.3.4.exe`（SHA256
  793606639e7ede3b880217439b6c55c996f57668b52c9d56a3cd8f20ad59fd70）
  + `.sha256` + `RELEASE_NOTES_v0.3.4.md`；v0.3.4 与主 exe 建立硬链接，
  桌面快捷方式指向的 `dist\DailyEnglish.exe` 路径不变，无需改动。
