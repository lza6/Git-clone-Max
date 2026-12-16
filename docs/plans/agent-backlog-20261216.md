# Agent 管理 Agent · 外部实践扫描 backlog（2026-12-16）

> **backlog 只是候选，未经主控评估不执行。** 前轮 `agent-backlog-20261201.md` 已登记项不重复
> （C1 Python 3.14 补丁对齐仍挂起；C2 auto 主题高对比度已随 v9.27.0 交付〔DS-1，仅余 cuz 真机高对比目检〕；
> C3 AGENTS.md 指针已执行，2026-12-17 扩为非 Claude agent 最低阅读清单）。

## 采集元信息

| 项 | 值 |
|---|---|
| 来源 | explorer 子代理 1 轮（独立上下文；WebFetch 10 次，9 成功 1 次 404、1 次重定向后未继续；WebSearch 2 次返回空） |
| 本地交叉验证 | 改动前快照：`.github/workflows/ci.yml`（359 行，0 处 `permissions:`，6 处 `actions/checkout@v7` 未设 `persist-credentials`；C4/C5 执行后 380 行）、`gcm/app/updater.py:57-65`、`gcm/app/release_fetch.py:124-140`、`gcm/ui/update_flow.py:118-155`、`docs/RELEASE_BODY.md` |
| 一手来源 | docs.github.com（actions secure-use、workflow-syntax、rest/releases/assets）、github.com/actions/checkout/releases、github.com/actions/runner-images、docs.python.org/3.14/whatsnew |

## 候选与主控裁决

| ID | 候选 | 关键事实 | 裁决 |
|---|---|---|---|
| C4 | ci.yml 最小权限 + checkout 不保留凭据 | 工作流无 `permissions:` → token 权限取决于仓库默认设置；6 处 checkout 均未设 `persist-credentials: false`，token 落 `.git/config`，而所有 job 后续步骤都不需要 git 写权限 | **本轮已执行（2026-12-16，commit `5f853c1`）**：顶部 `permissions: contents: read` + 6 处 checkout 加 `persist-credentials: false`；run 49814105071 / 49828638777 验证通过 |
| C5 | 其余 5 个 job 加 `timeout-minutes` | 仅 `packaging` 有 30 分钟上限；其余 5 个 job 无上限，而本项目已知 Qt 槽异常/qFatal 可静默退出、事件循环可能挂死（本轮 CI 故障即例） | **本轮已执行（2026-12-16）**：`test`/`e2e-smoke`/`fast-smoke`/`perf-baseline` 设 30，`slow` 设 40 |
| C6 | 更新校验按 Release asset `digest` 取哈希，而非 body 首个 64 位 hex | `extract_release_sha256` 取 body 第一个 sha256；`RELEASE_BODY.md` 同时列 exe 与 zip 两个哈希 → 用户在「校验我下载的文件」里选 zip 时永远拿 exe 的哈希比对，必然“不一致” | **已执行（2026-12-17，v9.27.3，beads-planning-268 closed）**：`ReleaseAsset` 补 `digest` 字段（`sha256:<hex>` 去前缀）；`updater.release_asset_digests` 优先 API digest、null 回退 body 同扩展名行；`check_latest_with_sha(..., digests_out=)` 仍五元组；`update_flow.expected_sha_for_file` 按所选文件：同名 → 同扩展名 → body 首个 sha。真实 Release API 确认 digest 形如 `sha256:<64hex>`；真实 v9.27.2 zip：旧逻辑 mismatch → 新逻辑 match |
| C7 | Actions 引用固定到 commit SHA | 可变 tag 理论上可被上游重指；Dependabot 已月更 github-actions | **不做**：需要逐条核对 40 位 SHA 来源，维护成本高于本仓库威胁面（个人仓库、无常驻 secrets、发布走本地脚本）；观察项，若将来加入 pull_request_target / secrets 类 job 再启用 |
| C8 | `dependency-review-action` / attestation 消费 / pip 缓存钉版 | 依赖仅 PyQt6 一个且 Dependabot 月更；attestation 无消费者（上轮已裁决）；pip 安装耗时以秒计 | **不做**：证据不足或增量可忽略，不单列 |

## 明确不建议（本轮评估后不做）

- runner `-latest` 镜像钉版：当前全绿，钉版反而错过安全更新。
- Python 3.14 free-threading / PEP 649 / `compression.zstd`：对 PyQt6 桌面无收益或已在使用等价做法。
- checkout v7 新特性迁移：未用 `pull_request_target`/`workflow_run`，已在 `@v7`。

## 停止判定

本轮新增候选 5 条，收敛为 2 条已执行（C4/C5）+ 1 条已执行（C6，2026-12-17，v9.27.3）+ 2 条不做；无未评估新增项 —— 扫描循环收敛。
未覆盖：PyQt6/Qt 6.11 测试与 offscreen/`QThread` 生命周期的一手来源本轮未抓取，下轮可专开一轮读 Qt 6.11 发布说明与 PyQt6 changelog。
