# Agent 管理 Agent · 外部实践扫描 backlog（2026-11-30）

> **backlog 只是候选，未经主控评估不执行。** 本文件不改变任何代码、配置、测试或发布状态；
> 条目进入里程碑前须按 `policy.md` 分级并重新评估适用性。前一轮 `agent-backlog-20261126.md`
> 已登记项不重复立项（GitHub Immutable Releases 等旧结论仍成立）。
>
> **状态回填（2026-12-17）**：B1 faulthandler、B3 `core.longpaths`、B5 MCP 结构化输出均已随
> v9.26.0（2026-11-30 当晚，commit `fc15c02`）交付；B5 的 2026-07-28 协议版本仍按
> `agent-backlog-20261201.md` C 节挂起。下表保留为当时裁决快照。

## 0. 采集元信息

| 项 | 值 |
|---|---|
| 来源轮次 | explorer 子代理 1 轮（独立上下文） |
| WebSearch | 本环境全部返回空结果（仅回显提示语）——本轮判断基于 WebFetch 抓取的一手文档 + 仓库现状 |
| WebFetch | 一手来源：docs.python.org / learn.microsoft.com / sqlite.org / modelcontextprotocol.io / github.com（winget-create、artifact-signing-action） |
| 证据等级 | 「已验证」= 抓取到原文；「静态知识」= 未抓到一手来源，已逐条标注 |
| 主控结论 | Top 3 均为代码改动，在 v9.25.0 刚发布后执行会强制触发新版本，**本轮不执行代码项**；全部作为下个里程碑候选，其中 B1/B3 建议列入下个修复批次 |

## 1. Backlog

| 编号 | 方向 | 来源 | 对 Git-clone-Max 的适用性 | 收益 | 风险 | 验证方式 |
|---|---|---|---|---|---|---|
| B1 | 运行时原生崩溃栈（`faulthandler`） | https://docs.python.org/3/library/faulthandler.html | `gcm/__main__.py` 启动点 + `gcm/app/exc_dump.py`；现装 `sys.excepthook` / `threading.excepthook` / Qt 消息 handler，Qt 内 segfault 与访问违例无记录 | 硬崩留 Python 栈（`all_threads=True`）；Windows 上 `enable()` 同时接管原生异常 | 输出**不脱敏**（含用户路径）→ 必须独立 `crash.log` 且不进诊断包；`__fastfail`（0xC0000409）仍抓不到 | 子进程 `ctypes.string_at(0)` 触发访问违例，断言 crash.log 有栈、error.log 未污染；删 `enable()` 该例变红 |
| B2 | WER LocalDumps 本机取证 | https://learn.microsoft.com/en-us/windows/win32/wer/collecting-user-mode-dumps | 补 B1 抓不到的原生崩溃；前轮已登记暂缓，本轮补一手文档与一条新限制 | 零代码拿 `.dmp`（DumpType=2 全量） | 文档明写「应用自带崩溃报告时该功能不收集」——与本项目已装 hook 是否互斥**必须先实测**；无 PDB 只能定位模块+偏移 | 5 行 `os.abort()` 程序按 `HKLM\...\LocalDumps` 配置跑通；再指向 Git-clone-Max.exe 验证互斥性 |
| B3 | Windows 深路径（`core.longpaths`） | https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation ；`core.longpaths` 本身未抓到原文（静态知识） | `gcm/git/service.py` 全部 git 子进程——全库 `grep core.longpaths` 无命中 | 深目录 + 长路径仓库不再撞 260 字符（文档原句即"克隆含长文件名的仓库到长名文件夹"） | 开启后本项目自身 `pathlib` 操作可能跟着踩坑；只影响 git 侧 | 本地 `file://` remote 构造 >260 深度仓库：默认失败、加 `-c core.longpaths=true` 成功，失败信息可读 |
| B4 | WAL 在非本地数据目录的失效检测 | https://sqlite.org/wal.html | `get_data_dir` 默认 `%APPDATA%`（Roaming 可被域漫游重定向）；`repo_db.py` 已开 WAL | 提前发现"WAL 不支持网络文件系统"硬约束，避免间歇锁错被当并发 bug | 只加检测分支；**不要**改默认数据目录（那是迁移） | 构造 UNC 路径传入：警告并回退 `journal_mode=DELETE`；本地路径仍 WAL、`busy_timeout` 不变 |
| B5 | MCP 协议版本 + 结构化输出 | https://modelcontextprotocol.io/specification/2026-07-28/server/tools | `gcm/mcp_server.py` 现声明 `protocolVersion: 2025-03-26`，工具只返回 text | 升 2026-07-28 后可声明 `outputSchema` + `structuredContent`；工具列表已静态有序 | 老客户端忽略新字段；schema 与 `--json` 输出易成双真相，须共用定义 | 契约测试：每个 tool 的 `structuredContent` 过其 `outputSchema`；两次 `tools/list` 字节一致 |
| B6 | winget 提交自动化 | https://github.com/microsoft/winget-create | `packaging/winget/` + `gen_winget_manifest.py --check` 已覆盖生成/校验，缺"提交" | 每版少一步手工 | 需 `public_repo` PAT；上游 PR 延迟 | tag 触发 workflow 先 dry-run，连跑两版观察清单漂移再决定 submit |
| B7 | 代码签名优先级上调 | https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/overview ；https://github.com/Azure/artifact-signing-action | 前轮判 P3 理由不完整：SAC **强制模式**下未签名未知 exe 直接被拦（"下载完打不开"）；Artifact Signing 有官方 Action `@v2`（OIDC 免密钥） | 决定便携 exe 在多少新 Win11 机器上可启动 | 资格与价格未确认；签名不立即产生信誉；CI 需存凭据 | 30 分钟资格判定（不通过即归档）；同一台 SAC 机器对比签名前后启动 |
| B8 | MCP 长任务标准（Tasks 扩展） | https://modelcontextprotocol.io/specification/latest | 现为自定义 job_id 轮询 | 未来客户端原生轮询/取消 | 2026 客户端支持面未知，现在改是为未验证需求写代码 | 不改代码，仅记录触发条件：主流客户端声明支持后再评估 |
| B9 | git 文案漂移防御 | 项目内证据：`gcm/app/errors.py` 关键词表；**无 2026 一手来源** | `classify_error` 决定"能否自动重试"，被 UI/重试队列/SSE 三处共用 | git 升级改文案后 429/5xx 判定失配会让整条重试链静默失效 | 需真实样本，收集成本先于收益兑现 | 每个关键词分支挂真实 git 输出样本做表驱动测试；新增分支必须先加样本 |

## 2. Top 3（下个里程碑建议）

1. **B3 `core.longpaths`**——改动最小（`build_clone_cmd` / `_update` 的 `-c` 参数各一处 + 一个 `file://` 深路径用例），失败面是用户可见的"克隆到一半报错"；风险仅限 git 侧。
2. **B1 `faulthandler`**——约 15 行，落在现有 `exc_dump` 旁，补已知盲区（0xC0000409 类闪退只剩退出码）；关键约束（分文件、不脱敏、不进诊断包）必须写进代码注释。
3. **B5 MCP 协议升级 + `structuredContent`**——纯增量，解决"服务端声明停在 2025-03-26"的版本漂移。

## 3. 不建议（本轮评估后明确不做）

- **自动安装型更新框架**（Velopack/WinSparkle/Squirrel.Windows）：Velopack 未列 Python 支持；WinSparkle 须随包分发 DLL + appcast + EdDSA 私钥；Squirrel.Windows 维护者短缺；Windows 运行中 exe 不可替换，与"便携 exe 双击即用"冲突。现有"检查 + 跳转下载 + Release body 取 sha256"已是正确位置。
- **改 SQLite 存储策略**：WAL + busy_timeout=30s + 备份 quick_check 已达标；32 并发瓶颈在 git 子进程而非 DB。
- **自研克隆断点续传**：`git clone` 本身不可续传；现有半成品清理重克隆 + 弱网降级已覆盖。
- **遥测**：无服务端；本地 sync_history rollup 已够。
- **Scoop 清单**：winget 已覆盖同一人群，多通道多一份漂移。
- **MCP 工具列表重排 / hint**：静态有序 + 注解 + 服务端强制只读，2026 规范已满足。
- **GitHub Immutable Releases**：前轮已 P2 登记，结论成立，不重复立项。

## 4. B7 签名资格判定（2026-11-30 执行，出自一手文档 16 页）

**裁决：归档不申请。** 重启条件 = 下列两条同时满足：①许可证问题已修正；②有可举证的声誉
（单版本下载数百量级，或可填进申请表的媒体/社区引用）。

| 维度 | 结论 | 依据 |
|---|---|---|
| 格式支持 | 通过。PE/Authenticode（`<authenticode-sign>` ≡ SignTool）；onefile 无专属限制；PyInstaller 无 Windows 签名选项 → 顺序必须是 打包→签名→再算哈希/health_check | docs.signpath.io/artifact-configuration、pyinstaller.org/usage |
| 资格 | **不达标**，卡在「可执行程序需可验证声誉」（申请必填 Reputation 字段） | signpath.org/terms、/apply |
| 构建来源 | 强制 trusted build：仅 GitHub Actions workflow artifact、GitHub 托管 runner、启用后只能 CI 提交 | docs.signpath.io/trusted-build-systems/github |
| SmartScreen | 签名首版**仍会警告**（微软 2026 文档：哈希/证书信誉需积累数周数百次干净安装）；EV 不再绕过 | learn.microsoft.com/…/smartscreen-reputation |
| 免费额度 | OSS 计划免费；无公布配额数字（未确认，不作结论）；每次签名请求 ≤100 文件、每次发布人工批准 | signpath.org、docs.signpath.io/editions-explained |
| 附带发现 | **MIT 声明与 PyQt6（GPLv3/商业双授权）冲突** —— 分发合规问题独立存在，已立 beads 工单（改 GPLv3 / 商业授权 / PySide6 三选一，需用户拍板） | riverbankcomputing.com/commercial/license-faq |

签名接入工作量（若将来重启）：首次约 0.5–1 人日（README 政策段 + 申请表 + artifact config + CI 重排），此后每次发布多一次人工审批。
