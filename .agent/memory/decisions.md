---
topic: decisions
updated: 2026-12-16
owner: memory-keeper
---
# 关键决策与理由（decisions）

> 记录「为什么这样做」，避免下一个人推翻后重犯。

## D-01 引用环：改弱引用，而不是继续关 GC

**背景**：CI 连续 80+ 次红灯，Linux/macOS `exit 139`（SIGSEGV）。
**根因**：Qt 控件由**引用环**维持 → 只能等循环 GC → 循环 GC 在任意分配点
（含 `processEvents()` 内部）销毁控件与子定时器 → `activateTimers` 解引用已释放对象。
**曾用的临时处置**：`ci_run_fast.py` 整轮 `gc.disable()` —— 能绿，但是绕过。
**最终决策**：打断环本身（Panel owner 弱引用、信号改用绑定方法、
扫描/剪贴板/拖拽改弱引用、**`_layout_timer` 的 lambda 改绑定方法**），
然后**移除 `gc.disable()`**。恢复正常 GC 后 CI 三平台全绿。
**关键教训**：守卫必须覆盖**生产路径**（`show()`），不能只覆盖方便测试的路径。

## D-22 deleteLater 之后的 QThread wrapper：close 路径必须过 sip.isdeleted

**背景**：统计中心对话框（`StatisticsDialog`）聚合完成后关闭即闪退（0xC0000409）。
**根因**：`_Aggregator.finished → deleteLater` 执行后 C++ 对象已删、Python wrapper
仍在 `self._agg_thread`；`closeEvent → t.isRunning()` 对已删 wrapper 抛 RuntimeError，
PyQt6 在虚函数里把未捕获异常升级为 abort。`_run_scorecard_async` 的 `old.isRunning()`
是第二入口（周期切换路径）。
**证据链**：截图审计脚本固定在 `dialog_statistics` 后中止、后 4 个对话框从未被截到
——"产出 34 张图"掩盖了这一点，与「只存图不断言」是同一种假绿。
**决策**：生命周期判断统一 `sip.isdeleted(t)` 先行；`wait()` 去上限（运行中析构 =
进程硬崩，宁可关闭时等一次聚合）。守卫 `tests/test_rev22_fixes.py`。
**教训**：`deleteLater` 是"对象会消失"的承诺——任何持有 wrapper 的出口
（closeEvent / 周期切换 / 析构）都必须先问 `sip.isdeleted`。

## D-02 Webhook 审计只记 `scheme://host`

`redact(url)` 只按**已知参数名**打码，而 Webhook 密钥常在**路径**里
（Server酱 `/<KEY>.send`、Telegram `/bot<TOKEN>/`）或自定义参数（`?k=SECRET`）。
实测三种形态全部明文落盘。决策：审计只记 `scheme://host` —— 排障只需知道「发往哪个服务」。

## D-03 幂等用「锁内查重+占位」

「先查后写」在 40 并发下实测发了 13 次。改为锁内一次性「查重 + 占位」，
发送失败再撤销占位（否则一次失败 = 整个窗口内再也不发）。

## D-04 引导清单「只提示一次」且放在向导提前 return 之前

原实现每次启动都弹；且放在 `first_run_done` 提前 return 之后 → 老用户永远看不到。
现用 `settings.checklist_prompted` 控制，并放在提前 return 之前。
**标记在弹窗成功后才写**（原先是先写，弹窗失败就永不提示）。

## D-05 僵尸字段守卫用 AST，不用文本匹配

文本匹配会被自己的 changelog 命中（字段名就写在变更日志里）→ 假绿。
AST 只统计 `Attribute` / `Name` / `getattr(obj, "名字")`，注释与字符串不算。

## D-06 硬件敏感用例：只跳过用例，不排除模块

早期按**整模块**排除 `test_scanner_perf` / `test_mem_baseline` →
连带砍掉 13 条与硬件无关的正确性用例、覆盖率 81.26%→80.76%。
现改为模块照跑、由 `GCM_FAST_SUITE=1` 让那两个**用例自己** `skipIf`。

## D-07 不新增 `.agent/` 内容重复的文档

`.agent/` 只放**记忆、规则、技能索引**；架构/契约/数据模型等权威内容仍在
`docs/architecture.md` / `docs/agent-contract.md` / `docs/data-model.md`。
`.agent/` 里只写指针，避免同一事实存在两份而漂移。

## G71（v9.8.0）队列可观测性 / 事件流 / 诊断包

- **D7 事件总线采用进程内单例 + 有界环形缓冲**，不引入消息队列/文件日志作为主通道：
  桌面单机工具没有常驻服务端；跨重启审计继续用 `app.log` / `progress.json`。
  事件发布永不阻塞/抛出，慢订阅者丢最旧并计数（`stats.dropped`）。
- **D8 SSE 由 GUI 进程托管**（设置页「本地 API / 事件流」，默认关、仅回环）：
  独立 `--serve` 是另一个进程，EventBus 不互通；若强行让 `--serve` 读 GUI 事件，
  需要文件桥/DB 表，复杂度和一致性风险高于收益。文档必须写明这一边界。
- **D9 错误是否可自动重试只由 `app/errors.classify_error` 判定**：
  429/5xx/网络 → true；401/403/404/磁盘满/平台限制 → false。
  UI 分类、重试队列、SSE `task_error` 共用，禁止再写第二份关键字表。
- **D10 所有 JSON 持久化统一 `util/atomic_io.write_text_atomic`**：
  唯一 tmp（pid+tid）+ flush/fsync + 目录 fsync + 替换退避；失败上抛。
  旧模块的固定 `*.json.tmp` 写法视为缺陷，不得新增。
- **D11 诊断包只含已打码文本**（报告/事件/日志尾部），明确排除
  `settings.json`、数据库、仓库内容；zip 用唯一临时文件 + `os.replace`。
- **D12 长函数拆分按「纯映射/纯构建」优先**：
  `_update` 拆出 fetch/merge/bare 三段；`_launch` 引擎参数映射拆到
  `engine_factory`；下载页控件搭建拆到 `download_layout`。
  不拆高度耦合的控制流，避免为了行数制造回归面。

## G72（v9.8.1）加固决策

- **D13 日志打码放在 Formatter 层**：覆盖 args/异常堆栈与所有 applog 出口；
  用廉价子串预判避免每条日志跑全部正则。
- **D14 原子写用 mkstemp O_EXCL + 白名单 winerror 重试**：只对瞬时占用退避，
  其它权限错误立即失败，避免把真错误拖成数秒。
- **D15 SSE 续传优先 Last-Event-ID**：replay 仅兜底；历史缺口发
  `history-truncated` 注释帧；并发上限 16 + 30s 写超时防线程堆积。
- **D16 重试 jitter 可注入**：生产默认 50%–100% 抖动；测试注入 identity 保证确定性；
  单 tick 上限 50，剩余下轮。

## G73（v9.8.2）DLQ 决策
- **D17 重新入队必须保留完整 spec**：dropped 存 url/folder/ref/local_path；
  否则 @v1/@v2 会克隆到同一目录。
- **D18 attempts 重置为 0**：下一次失败从 1 开始，避免入队即超限。
- **D19 不提供批量 redrive**：防止一次点击造成重试风暴；单条操作。

## G75（v9.9.0）视觉系统决策

- **D20 颜色只有一个来源**：`theme.current_palette()` 必须已包含强调色预设
  （`apply_accent_preset` 写模块状态），因为自绘 delegate / 日志高亮 / 托盘图标都读它。
  反例（实测过）：只让 `_themed_qss` 应用预设 → 批次条是旧 Primer 蓝、行内进度条是新青。
- **D21 强调色预设深/浅成对**（`{"teal": {"dark","light"}}`，按底色亮度选取）：
  同一十六进制无法同时满足"深底够亮 / 浅底够暗"，旧实现让浅色主题焦点环只有约 2:1。
- **D22 状态不用字符符号**：✓ ✕ ⚠ ⊘ 在微软雅黑缺字形（G74 踩过 tofu），
  改 `status_pill.draw_shape` 的几何图形；形状必须互不相同才算色盲可辨，颜色只做二次编码。
- **D23 齿条与批次总览条并存（这是定案，不再"待拍板"）**：
  `StatusStrip` = 进程运行态（并发/活跃/累计成功失败/用时，跨批次累计、结束停表）；
  `BatchOverview` = 本批次完成度（已完成 x/y · 成功率 %）。
  为什么不合并：①两者回答不同问题；②`batch_total_lbl` 的文本契约被
  `tests/test_g46_nav_batch.py:59` 与托盘计数逻辑复用，合并会丢信息或改契约；
  ③`status_strip.py` / `batch_overview.py` 的模块 docstring 已互写边界。
  **若将来仍要合并**：必须迁移那两条断言并在提交信息说明，不许静默删。
- **D24 主按钮是反相块（cta）而非强调色填充**：强调色只用于"正在发生"（进度/焦点/活跃），
  主操作靠明度反差立起来；这是与"GitHub 皮肤"划清界限的关键一笔（守卫 `TestAntiGenericAesthetics`）。
- **D25 字体只用系统内置**（Bahnschrift / 微软雅黑 UI / Cascadia Mono）：不打包 ttf、不联网下载；
  CI 无这些字族 → 仅断言 QSS 字族链，存在性断言条件跳过。
- **D26 僵尸配置字段一律「删」而非「接线」**（2026-10-24，`Settings.depth` 定案）：
  该字段从未被读取，接上要新增「UI → settings → 引擎默认值」一条链路，还得证明不与既有
  `fetch_depth` 参数链冲突；而深度的真实来源（`depth_spin`）本就是**每批操作参数**，不该持久化。
  **判据（可复用）**：一个设置字段若「写进 JSON 但没有任何消费点」，先问「它描述的是全局偏好
  还是单次操作参数」——后者就不该活在 `Settings` 里。
- **D27 守卫必须先「红」再「绿」**（2026-10-24）：修守卫时正确顺序是
  「收紧口径 → 跑出红并确认它点名了目标 → 再改代码 → 跑绿」。反过来（先修代码再收紧）永远
  无法证明守卫有效。本项目已有先例：`depth` 被同名函数参数放行了很久，每次 CI 都绿。
- **D28 仓库卫生守卫的三条设计原则**（2026-10-24，`test_g79_repo_hygiene`）：
  ①断言对象是 **`git ls-files`（索引）**而非磁盘 —— 本地留大文件做对照是合理的；
  ②根目录用**白名单**而非黑名单 —— 新增顶层条目必须显式登记；
  ③模块规模用**集合相等**而非阈值 —— 阈值拦不住「又多第 4 个 801 行文件」。
- **D29 拆分提交时不要用 `git reset` 撤销已做的索引手术**（2026-10-24，v9.10.0 事故：
  38 张截图名义出库、实际仍在索引，CI 三平台红）：
  `git rm --cached <path>` 只改索引；随后 `git reset`（mixed）会把索引重置回 HEAD，
  **静默回滚**这次手术。而"已被跟踪"的文件**不受 `.gitignore` 约束**（ignore 只对 untracked 生效），
  所以下一次 `git add -A` 会把它们原样带回。
  **正确做法**：要重新挑文件时用 `git restore --staged <path>` 逐条取消暂存，或直接提交当前索引
  （`git commit` 不带 `-a` 只提交已 staged 的），或先提交再用 `--amend`。
  **事后校验（必做）**：`git ls-tree -r HEAD --name-only | grep <path>` —— 看**提交树**而不是工作区。
- **D30 「本地跑过守卫了」不能替代「干净检出上的结果」**（同日）：
  本轮守卫断言的是 `git ls-files`（索引），而索引恰好会被本地临时 git 操作污染。
  凡断言"仓库状态"的守卫（索引、文件集合、行数），**必须以 CI / 干净检出为准**；
  本地绿只说明"此刻的索引恰好符合"。这类守卫的价值恰恰在于它能在别人手里也复现。
- **D31 验证输出必须落进版本控制里的文档/JSON，不能只留在本机 `*.log`**（2026-10-24，G79b 复验）：
  G79 的 `evidence/G79-hygiene.json` 写「慢集 129 OK / 68.9s」，但仓库里唯一的 `.g79_slow.log`
  是**修复之前**那次 `FAILED (failures=1, errors=1)` —— 绿色那次跑过、却没有任何持久化证据，
  事后无法复核（等效于"没跑"）。同轮还暴露第二种折扣：**过期结论不连带清理** ——
  `CLAUDE.md` §6 在 9.4.5 移除 `gc.disable` 之后仍写「未根治、要改造 42 个测试文件」，
  计划文档据此排了整整一个版本（v9.13）。**一条过期结论会派生出一整轮无效工作。**
  **纪律**：①「跑过一次就过」的验证，命令 + 输出尾部必须写进 `docs/验证记录-*.md` 或 `evidence/*.json`；
  ②修好某个结论时，**同一次提交里**全仓 grep 该结论的派生引用（文档/计划/排期）并一起更新；
  ③`*.log` 只能是过程物，不能是唯一证据。
- **D32 不要在同一工作区并行跑多个带 shell 的子代理；提交前必看 `git status --porcelain`**
  （2026-10-24，G79b 实测事故）：本轮并行启动了 3 个「只读」审计子代理，期间工作区里 `docs/` 下
  **16 个被跟踪文件（全部非 ASCII 文件名）被静默删除**（`git status` 显示 D）。发布物不受影响
  （取自提交树），但**若未察觉就 `git add` 提交，会把 16 份文档一起删掉** —— 与 2026-10-16
  「台账被删」同类。受控实验已排除 `build_portable_zip --check` / `publish_release --dry-run` /
  `health_check`（含拉起 exe）/ `PyInstaller`（每次前后快照 42→42，零删除），剩余唯一无法审计的是
  子代理的 shell 活动。**纪律**：①「只读」是提示词约束，不是权限约束 —— 需要并行时用隔离工作树
  （`isolation: worktree`）或干脆串行；②任何 `git add` / 发布前先 `git status --porcelain`，
  出现意料之外的 `D` 先 `git checkout -- <path>` 恢复；③恢复后必须跑守卫族确认（本轮 32 项 OK）。

## v9.12.0（Rev7 C1 批）接线与门禁收口

- **D33 区分 `by_user` 与内部调整，是「用户设置 ⟷ 自适应」唯一自洽的方案**（2026-11-01）：
  并发有两个来源 —— 用户显式设置、引擎按网络状况自适应。此前 `set_concurrency(n)` 只改线程池，
  `_adapt_max` 不跟着变，于是用户把 8 改 3、连续成功后又被顶回 8（C-25）。
  但若让 `set_concurrency` 无条件同步天花板，`_adapt_result` 把并发减半时会把天花板**永久压低**，
  「网络恢复后回升」就永远不可能发生。
  **决策**：`set_concurrency(n, by_user=True)` 同步天花板 + 立刻补满待发队列；
  `by_user=False` 只动线程池（自适应减半/回升、跨会话恢复走这条）。
  **判据**：任何"同一个 setter 有两种语义"的地方，都必须把语义写进签名，不能靠调用顺序隐式区分。

- **D34 流控上限必须由**能不能跑**派生，不能拍一个数**（2026-11-01）：
  `_BATCH_START_LIMIT=64` 而线程池上限最多 32 —— 超出的 worker 已经构造完（各持 Service + env 字典）
  在 Qt 队列里干等。这不是"保守"，是纯浪费：内存占用、以及"取消后多久真停"都被放大。
  现 `batch_start_limit() = min(硬上限, pool.maxThreadCount())`，且补投改为**补满到上限**
  （原实现每次只补一个，用户运行中调高并发永远追不上）。
  **连带**：`tests/test_g43_engine` 的流控断言随之更新（基准换成派生值，**精确相等不变**）。

- **D35 硬编码覆盖构造参数属于「可配置性伪装」，比没有这个参数更糟**（2026-11-01）：
  `SyncEngine(host_concurrency=9)._host_concurrency == 4`（`__init__` 末尾又赋值一次），
  加上 `set_host_concurrency()` 零生产调用点、设置页无控件 —— 三重失效叠加。
  用户以为可调、文档写着可注入、测试全绿，而实际恒为 4 且「0=不限流」不可达。
  **纪律**：新增构造参数后，必须有「传非默认值 → 断言属性真的变了」的用例，
  否则该参数随时可能被后人在同函数里覆盖掉而无人发现。

- **D36 `discard()` 的契约是「让本引擎彻底安静」，不是「停我能想到的那个定时器」**（2026-11-01）：
  它只停了 `_retry_timer`，`_progress_timer`（100ms）与 `_stuck_timer`（30s）继续跑 ——
  每次 `_launch` 替换引擎都留一对活定时器，旧引擎的过期进度会 emit 给已换过引擎的 UI。
  **改法**：`_stop_buffers()` + `_stuck_timer.stop()` 一并调；**测试必须在有 QApplication 的
  环境里断言 `isActive()`**（无 QApplication 时定时器不真正启动，会假绿）。

- **D37 文档数字必须有守卫，否则「顺手修」不会发生**（2026-11-01）：
  `CLAUDE.md` §0 写着「过期文档比没有文档贵」，v9.11.0 时仍有 **6 处**模块行数、
  1 处超长函数数、1 处测试文件数、1 处技能包数同时过期而无任何测试变红。
  **决策**：`scripts/doc_drift_check.py` 做 6 类断言（容差 ±5 行的只有"会随每次编辑漂移"的行数表），
  配 `tests/test_doc_drift_guard.py` 的 6 条**反向自检**（monkeypatch 成坏数据必须报错）——
  没有反向自检的守卫等于永远返回 0 的代码，本项目在 `TestG69_18NoMainWindowRefCycle` 上吃过这个亏。

- **D38 函数规模用「集合相等」而不是「小于上限」**（2026-11-01）：
  `< 21` 拦不住「又多了第 21 个 101 行函数」，也拦不住「偷偷拆掉一个却没人更新文档」。
  与 `test_g79_repo_hygiene` 的超限模块断言同一范式：**增删都要显式登记**。

- **D39 「设置 → 消费方」的映射只允许有一份实现**（2026-11-01，真机实测事故）：
  `MainWindow.__init__` 手写着 20 行 settings→SyncEngine 参数列表，`engine_factory.build_sync_engine`
  又有第二份。两份慢慢漂移，启动期那份漏了 `host_concurrency` / `time_budget` /
  `concurrency_state_path` —— 用户改设置后**重启**：控件回填正确（从 settings 读）、
  引擎仍是默认值（从漏项列表读）。当时 27 条单测全绿，因为它们改的是**运行中**引擎
  （走 `_launch` → 工厂），恰好绕开启动路径。
  **纪律**：①同一个映射只留一处，第二份一律删（本次启动期改走工厂，主窗 `__init__` -19 行）；
  ②验证「用户改了设置有没有用」必须走**改→落盘→重启→读引擎**全链，不能只断言运行中生效；
  ③合并两处映射时要显式处理「只在某一侧成立的前置条件」（本次是 `_last_batch_ctx`：
  空闲引擎不能挂重投队列，否则启动即自动重投、污染 host 列，见 G67-3）。

## G83（v9.17.0）三条决策

**D-G83-1 自适应间隔不新增设置项**：退避只作用于既有 `auto_update_minutes`，
无变更才退（1.5×，封顶 4×），有变更行为与旧版完全一致。回滚 = 删
`gcm/app/adaptive_interval.py` + main_window 三处接线。曾考虑按 host 分组退避
（beads-planning-xpg），当前全局单一 streak 已覆盖主场景。

**D-G83-2 零断言守卫复用 `_gcm_audit` 扫描器**，不重写：AST 分析已验证，
接入为 `scripts/zero_assert_scan.py` + `tests/test_g83_zero_assert.py`。
修复 8 个零断言测试时坚持「补真实断言」而非 skipTest——变异自检锁死。

**D-G83-3 版本残留教训 → bump_version.py 立项**：v9.17.0 一次 bump 漏了
3 处（contract schema / plugin.json / 重写 _restart_auto_update_timer 丢 stop），
全被守卫抓出（守卫有效但发现滞后）。教训：改共享方法必须跑全部调用方模块
（`test_g374_376` 锁 timer 行为）；版本载体 7+ 处手改必漏。

## Rev14 收尾轮（2026-11-05）三条决策

**D40 批量 `tr()` 迁移只允许「纯插入」，且必须用索引版本做双向核对**：
本轮把 70 处可见文案批量包进 `tr()` 时踩了两个坑 —— ①`ast` 的 `col_offset` 是
**UTF-8 字节偏移**，含中文的行直接当字符下标用就会错位（把 `)` 插进字符串/标识符里），
必须先 `len(line.encode()[:col].decode())` 换算；②修复错位时用「删掉 `tr(` 与某个 `)`」
的规则会**误伤合法的 `tr()` 包裹**（`setX(tr("x"))` 的双括号正好匹配规则），而且
`i18n_coverage` 不会红（那些字面量此后就是"未包裹的中文"，棘轮只比对总数）。
**纪律**：①批量改写前后各跑一次 `ast.parse` 断言；②改写后立刻用
`git show :<path>` 的索引版本比对 `tr()` 键集合，**丢一个都要复原**；③复原同样要走
「索引行 ← 候选行」的精确替换，不要用正则猜。判据是**行为可观测**：`set_language("en")`
后页签必须变成英文（本轮正是靠这一条发现 33 处被误删）。

**D41 验收工具的数据洞会让「视觉验收」变成假绿**：`ui_screenshot_audit.py` 的种子
不建真实目录、不给 `head_sha`/`duration_ms`，于是管理页 HEAD/大小两列与进度页耗时列
在**所有截图里永远是空**——四轮 UI 迭代都"看过了"，但没人发现这三列可能根本没渲染。
**纪律**：种子必须覆盖**每一列**的数据形态（真实目录 + sha + duration），否则截图
只证明了布局，没证明数据。

**D42 「可滚动」不豁免裁切断言**：小屏下「下载位置/克隆模式」被切到只剩 6px，
因为它在可滚动区里，所以历轮都认为"滚一下就能看到"而不算缺陷。但用户第一眼看到的是
一个只有一条边的输入框 —— **第一屏的控件必须完整，滚动只用于第二屏之后**。
判据：`visibleRegion == rect` 必须覆盖**首屏所有可交互控件**，不只是主操作区。

**D43 打 tag 必须放在**最后一次**内容提交之后**（2026-11-06，本轮踩到）：
先 `git tag v9.18.8` → 推 → 再把发布结论回填进文档 → 提交后发现 tag 落后一个提交，
于是用了 `git push -f origin v9.18.8` 把标签前移 —— **这违反了「禁止任何等效强制推送」**。
实质影响很小（被移动的标签是我几分钟前刚创建、无人引用的；`main` 两次都是快进），
但规则是硬的。**纪律**：①把 tag 当作"内容定稿后的最后一步"，先跑完收尾文档再打；
②发布结论这类回填文档**应在打 tag 之前**写完；③万一标签打早，宁可<b>不动标签</b>
（tag 指向倒数第二个提交也无妨，或补一个 `v9.18.8.post1`），也不要 force 改标签。

**D44 批量改写「把函数包一层」时，必须同时守卫它的**参数个数**（2026-11-06，真崩溃）**：
批量把可见文案包进 `tr()` 时，`QMessageBox.warning(self, "保存失败", str(e))` 被切成了
`tr("保存失败", str(e))` —— 而 `tr(key)` 只接受 1 个位置参数。它不报编译错，只在
**运行到该错误路径**时抛 `TypeError`，PyQt6 在槽里遇到未捕获异常直接 `abort`
（实测退出码 `0xC0000409`）。六处（导出 CSV/元数据/PNG、导入元数据、保存备注、
保存清单）全都只在「外部失败」时才触发，所以跑通主流程的测试永远发现不了。
**纪律**：①批量改写前先枚举目标调用的**参数个数分布**，只包单参或已知安全的位置；
②改完立刻加一条 AST 守卫（`tr()` 只能有 1 个位置参数），让下一次同类迁移直接红；
③「只在错误路径上炸」的缺陷必须**主动制造失败**去验（如让文件被占用、目录只读）。

## B 批（2026-11-26，用户批准；v9.24 候选池）

- **D45 调度去重从「结果反推」升级为「账本抢占」**：`last_run_at` 是展示状态，
  不是调度账本 —— 手工运行会污染判断，注入时钟跨天时 `mark_run` 写真实日期会让
  `already_ran` 恒 False（`test_catchup_claims_single_slot_across_ticks` 实测复现）。
  决策：`scheduled_runs(queue_id, slot_key)` 主键 + `INSERT OR IGNORE` 抢占；
  slot_key 由 `window_slot` 确定性生成（窗口日期 + 起止，跨零点凌晨归前一日窗口）；
  启动失败**保留槽位、本窗口不再重试**（审查 MAJOR-3：`mark_run("error: …")` 已把
  本窗口计为「今天跑过」，若同时 `release_slot` 放行重试，会变成每 60s 一次的失败
  风暴；失败原因从 `last_status` 与日志读取，槽位记录保留可审计；`release_slot`
  只留作测试/人工修复）。`already_ran` 保留为展示兜底，但边界与 `is_due`
  统一为半开区间（旧 `<= en` 会把恰在 end 的启动算作本窗已跑）。
  **R2 补充（窗口实例身份）**：跨零点窗的「身份」按 `[start_dt, end_dt)` 实例算，
  唯一来源 `queue_scheduler._window_bounds` —— 槽位日期、周几归属、补跑宽限、
  `already_ran` 全部由它推导。此前按「时刻」判断，07:00 的补跑被记成当晚 22:00
  的槽位，把整个夜间窗口静默跳过；凌晨 01:00 跑过又误拦当晚 22:00。`days_of_week`
  一律指窗口的开始日（周五夜熬到周六凌晨仍属周五）。
- **D46 补跑必须有上界**：`on_missed=run_once` 旧语义「窗后任意时刻补一次」——
  桌面软件几天不开机时会补一个陈旧窗口。决策：窗口结束 6 小时内才允许补
  （`CATCHUP_GRACE_HOURS`，参考 dagu catchup_window）；未传 `end` 的旧调用保持原语义。
- **D47 静默清理用 `contextlib.suppress`，不写 `except ...: pass`**：B 批新增恢复/防呆
  模块后 except 总数 797→821（一次性登记，CLAUDE.md §3），但 pass-only 必须不涨 ——
  对端断开、残留文件清理这类「失败无补救意义」的分支改用 `suppress(OSError)` 并注释；
  路径护栏内的失败方向已显式区分：home 受保护子目录判定失败 → 不额外拒绝
  （误拒会挡住正常清理），**整体判定异常 → 保守拒绝**（升级为删除事故更贵）。
- **D48 B5 编目的定位是「确定性事实出口」，不是「知识索引产品」**：用户 Rev21 D3 曾
  暂缓 3a，本次经拍板重启，但边界收死：只读 DB、零 LLM、零网络；画像为空显式
  `not_probed`（探测不到 ≠ 没有）；不做摘要生成、不做向量、不做技能生成。
  未来任何「接 LLM」提议都必须先过付费 API 红线（policy.md §1）与 repo-to-skill
  自评（主流工具 95.5% vs 100%，增益不成立）两道反证。

## Rev23（2026-11-30，UIUX 审查计划 B4+B5 落地）

- **D49 启动组用两列等宽网格，否决计划书建议的「四项一行/三列」**：四列在 1024
  宽度下每列约 180px，而最长复选框文本「监听剪贴板（检测到仓库地址自动提示）」
  约 230px —— 会换行或横向溢出，正是 G74 实测修掉的同类回归（多列撑出横向滚动、
  右侧被裁）。决策：9 个复选框全部收进两列等宽网格（`setColumnStretch(0/1, 1)`），
  关窗/防休眠/完成睡眠 3 项不再整行 span，睡眠倒计时与「批次完成后让电脑睡眠」同排
  填补右列末位；组内 margins/spacing 10/18 顺手收敛到 8/16。守卫
  `tests/test_rev23_fixes` 锁「组内复选框不得整行 span」并带反向自检，防止将来
  新增项再留右列空白。
- **D50 折叠态过滤入口选「工具」菜单命令，不临时显示被让位的工具行**：Rev14 F1
  的让位决策（34px 给结果表）不推翻；「更多」按钮只在折叠态承接工具入口，而菜单栏
  在任意窗口高度可达，故入口挂「工具 → 过滤进度…」（弹输入框预填当前过滤词，留空
  确认清除）。复用 `progress_panel.progress_filter` 与既有 200ms 防抖链路；不引入
  QWidgetAction 内嵌输入框（菜单内编辑交互别扭且成本高）。
- **D51 定时队列一次 tick 至多启动一批**：引擎单实例，连续 launch 会让第二批
  `discard()` 掉第一批（静默取消+表格覆盖）。未抢占的到点队列保持未 claim，引擎
  空闲后的下个 tick 补跑。守卫 `TestQueueRunnerSingleBatch`。
- **D52 host 退避只由可重试失败抬升**：`classify_error().retryable` 为唯一判据；
  404/403/磁盘满/平台限制与 host 健康无关，不得连带惩罚同 host 正常仓库
  （`_host_backoff_signal`，接线级守卫进 test_rev24_fixes）。
- **D53 MCP 升到 2025-06-18（同代协商），不实现 2026-07-28 无状态 dual-era**：
  新版删除 initialize、要求 server/discover+resultType+per-request _meta；在没有任何
  在用 modern 客户端可实测前不写（不为未验证需求写代码）。已铺垫：未知方法回
  -32601 使 modern 客户端探测即时回退。触发条件记录在 backlog/report。
- **D54 bulk（扫描/导入）不回写 last_sync_at**：只有引擎同步刷「最近同步」；
  重扫不得把「从未同步」洗成「刚同步」（R1 评审采纳）。

## Rev26（2026-12-16，预算贯穿 / Git 状态恢复 / 校验异步 / tag 触达打包）

- **D55 时间预算耗尽归独立类别 `CAT_BUDGET`（不可重试，`action_kind=open_settings`）**：
  预算不是网络故障，自动重投只会撞同一份预算；`sync()` 生成唯一单调 deadline，
  贯穿 clone 降级 / 镜像探测 / update / 空树 / 子模块 / merge / hook 收尾，
  不每步重置。`_is_budget_text` 中英文识别（自带 `.lower()`），单源仍在
  `app/errors.classify_error`。守卫：`tests.test_core.TestRepositoryBudget`(16)。
- **D56 `_repository_state` 五态，未知永不清理**：git 探测超时 / 异常 / `safe.directory`
  或 `.git` 存在且目录里有用户文件 → `unknown`，`_sync_inner` 直接 FAILED 不碰目录；
  `invalid` 只在「无用户文件可清」（`.git` 半成品 / 仅 `.git` 残片 / 父仓库子目录）时
  才允许清理重建。`_git_out` 带 `-c core.longpaths=true`；`_rmtree_readonly` 兜底清只读位。
  动机：任意 git 失败都判 invalid 会删掉用户目录（独立复审 D1-P1）。
- **D57 `_update` 按真实仓库形态路由，不按 `self.mirror` 开关**：bare →
  `_update_bare_mirror`（镜像回退仅 `origin`）；worktree → fetch/merge；空仓库先 fetch
  再判 ff/EMPTY；`_resolve_remote_ref` 用 `%(upstream:short)`（`remote=="."` 返回分支短名，
  不再拼出 `./main`）；`_head_sha/_remote_head` 加 `--verify` + 40/64 hex 校验，
  空 bare 的 `HEAD` 回显不再当提交。
- **D58 下载文件校验用后台 daemon 线程 + `file_verify_checked` 信号**：哈希在
  `gcm-verify-download` 线程，结果回 GUI 线程；关窗后 `_can_show_modal` 叠加
  `not _close_requested`，迟到结果只落日志；`_emit_log` 关闭后直接 return 不再武装
  渲染定时器（G69-18 同型崩溃防线）。线程启动失败要恢复按钮/状态并告警。
- **D59 CI 的 tag push 只跑 `packaging`**：5 个测试 job 在 tag 上 skip-if，`packaging`
  无 `needs:`；`gen_winget_manifest --check-version` 忽略不可复现的 `InstallerSha256`；
  `RELEASE_CHECKLIST` 明确先推 main 再 `git tag && git push origin vX`。
- **D60 windows-latest 快集静默退出的处置（根因未定案，不删/不跳测试）**：
  先加诊断可见性——`ci_run_fast.py` 装 `sys.excepthook` 槽异常打印钩子（PyQt6 6.11
  无自定义 hook 时槽内未捕获异常会静默终止进程，本地 exit 127 / CI exit 1），并设
  `QT_FORCE_STDERR_LOGGING=1`（Qt 无控制台时 qWarning/qFatal 写 OutputDebugString，
  abort 无遗言；本地 qFatal 实测验证）。加后 main 连续两轮全绿；不为此把 tag
  `v9.27.2` 挪动（Immutable Releases），也不为了绿而改测试。
- **D61 像素基线按「当前代码产物」重定 40 张**：旧基线（0d21097）与其自身代码不一致
  （同 commit 临时工作树复跑同样差 31.8%，旧 1440×900 缺常驻快捷填充行），
  结论是基线过期而非画面回归；重定并留 known-issues 记录，不反向改 UI 去迁就旧图。
