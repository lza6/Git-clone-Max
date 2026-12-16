# Rev26 深度审查（四轨验收之后）

- 版本：9.27.2（基线 `main` @ `20dff8b`）
- 日期：2026-12-16
- 证据标签：`已验证` = 本轮实跑观察；`静态确认` = 读代码确认；`待验证` = 缺环境/权限。

## 1. 按钮与交互

| 项 | 结论 | 证据 |
|---|---|---|
| 「校验我下载的文件…」点击链路 | `点击 → 禁用按钮 → 后台线程 SHA-256 → 信号回 GUI → 恢复按钮 → 弹结论`，成功/不一致/不可读都走同一条恢复路径。`已验证` | `scripts/settings_groups.py:495-498`；`scripts/ui_click_acceptance.py` 25 项全 PASS（`evidence/ui-click-rev26.json`） |
| 计算期间按钮保持禁用 | gate 卡住后台线程 150ms，按钮持续禁用；放开后恢复。`已验证` | `verify_click_disables_button` / `verify_click_restores_button` |
| 结论弹窗 | sha 匹配 → info；不匹配 → warning；按钮先恢复再弹。`已验证` | `verify_click_match_modal` / `verify_mismatch_warns` |
| 关窗期间迟到的结果 | `_close_requested` 置位后 `_can_show_modal()` 为 False：不弹模态，只新增一条日志（`logs_before → +1`）。`已验证` | `verify_late_result_no_modal_after_close` / `verify_late_result_logged`；`gcm/ui/main_window.py:1884`、`:1416` |
| 重复点击 | `_verify_file_running` 入口拦截；文件对话框为模态。`静态确认` | `gcm/ui/update_flow.py:127` |
| 没有基准值 | 不弹文件选择器，直接提示先点「检查更新」。`静态确认` | `gcm/ui/update_flow.py:129-138` |
| 「更多 ▸」折叠入口 / 快捷填充 | 900×480 折叠后菜单项可用；1440×900 常驻 chips 可点；1024×768 紧凑档只留「快捷填充：[编辑][历史]」。`已验证` | `folded_more_menu_available`；`reports/ui-rev26/*.png` 目检 |
| 关闭流程 | 有任务时先问，选 No 时在 `_close_requested = True` 之前返回；确认后关本地 API、停扫描器、关线程。`静态确认` | `gcm/ui/main_window.py:3528-3607` |

## 2. 逻辑正确性

| 项 | 结论 | 证据 |
|---|---|---|
| 探测失败不删目录 | `_repository_state` 返回五态；`unknown`（超时/异常/`safe.directory`/已有 `.git` 且带用户文件时 git 报错）→ `_sync_inner` 直接 FAILED，不动目录。`invalid` 只留给「无 `.git` 的半成品 / 只剩 `.git` 残片 / 父仓库子目录」。`已验证` | `tests/test_core.py::TestGitStateRecovery` 13 例；`gcm/git/service.py:1219-1275` |
| 长路径探测 | `_git_out` 带 `-c core.longpaths=true`（与 clone/fetch/merge 同口径）与 `CREATE_NO_WINDOW`。`静态确认` | `gcm/git/service.py:1212` |
| 更新路由 | `_update` 按真实形态：bare → `_update_bare_mirror`（镜像回退仅 origin）；worktree → fetch/merge，与 `self.mirror` 开关无关。`已验证` | `test_bare_mirror_updates_without_mirror_setting` / `test_mirror_setting_updates_existing_worktree_for_real` |
| 空仓库 | 空裸仓 `rev-parse HEAD` 回显 `HEAD` 的坑已由 `_SHA_RE` + `--verify` 拦下，报 `empty` 且 head 为空；空 worktree 先 fetch，远端有提交则 ff 检出。`已验证` | `test_empty_mirror_clone_reports_empty`；`_head_sha`/`_remote_head` |
| upstream 解析 | `%(upstream:short)`；本地 upstream（`remote=.`）返回分支短名而非 `./main`；unborn 分支读 `branch.<b>.remote/.merge`。`已验证` | `test_local_tracking_upstream_resolves_to_branch_name` / `test_unborn_branch_reads_configured_upstream` |
| 单仓时间预算 | `sync()` 生成唯一单调 deadline，贯穿 clone 降级/镜像探测/更新/空仓恢复/子模块/合并；超时裁剪git 命令与重试等待；预算结局归 `CAT_BUDGET`（不可重试、`open_settings` 动作）。`已验证` | `TestRepositoryBudget` 16 例；`test_g71_event_stream` CAT_BUDGET 用例 |
| 预算测试非假绿 | 四个预算耗尽用例断言 `run_git_ui` 真被调用（`seen` 非空 / ≥2），证明命中 post-step 分类而非入口短路。`已验证` | `tests/test_core.py:565-660` |
| CI 触发 | tag push 只跑 `packaging`：job 集合==6、packaging 无 `needs:`、其余 job 都有 skip-if、`workflow_dispatch` 可触发。`已验证` | `tests/test_publish.py::TestReleaseWorkflowTriggers`（12 例文件全绿） |
| winget 清单校验 | `--check-version` 忽略 `InstallerSha256`（PyInstaller 非可复现），版本或 URL 漂移仍失败。`已验证` | `tests/test_g80_winget_manifest.py` 8 例；真实 `--check-version` OK |

## 3. 人因与放置

- 「校验我下载的文件…」在 设置 → 04 关于与更新，紧跟检查更新；按钮文案与 tooltip 明确「用发布方公布的 SHA256 校验下载到的安装包/zip」。`静态确认` + 截图 `reports/ui-rev26/tab_settings_1440x900.png`。
- 未拿到基准值时的提示明确指向「检查更新」，不会让用户对着空期望值猜。`静态确认`。
- 下载中心在 1440×900 有常驻快捷填充行、10 行以上结果；1024×768 紧凑档隐藏 chips 但保留编辑/历史入口，7 行结果；受 560 高度以下折叠规则约束。`已验证` + 目检 `download_deep_1440x900.png` / `download_deep_1024x768.png` / `download_light_1440x900.png`。
- 四主题截图 40 张无 tofu、无明显裁切；基线已按当前代码重定并 verify exit 0。`已验证`。

## 4. 闭环接线

- 分类唯一来源：`gcm/app/errors.classify_error` → `failure_panel.categorize_failure/failure_category_label` 委托它；`CAT_BUDGET` → `时间预算用尽` + 建议文案 + `action_kind="open_settings"`，`failure_panel.py:256`/`error_dialog.py:57` 已有消费分支。`静态确认` + 测试。
- 下载中心镜像测速、网络诊断、自检等既有按钮真点击仍通过（25 项含 selftest/diag/mirror/export/backup 等）。`已验证`。
- 验证下载文件：按钮（settings_groups）→ `verify_downloaded_file`（update_flow）→ `file_verify_checked` 信号 → `_on_file_verify_checked` → `on_file_verified`（先恢复 UI 再展示）。`已验证`（真点击 + 真 64MB 哈希压力检查）。

## 5. 容错与故障路径

| 故障 | 行为 | 证据 |
|---|---|---|
| 文件不可读/哈希失败 | `OUTCOME_UNREADABLE` → warning「文件校验无法完成」；按钮已恢复 | `test_unreadable_file_shows_warning_and_restores_button` |
| 线程启动失败 | 恢复 `_verify_file_running=False`、按钮启用、清状态栏、warning | `test_thread_start_failure_restores_button_and_clears_status` |
| 窗口可见性检测抛错 | `_can_show_modal` 捕获 → False → 走日志 | `gcm/ui/main_window.py:1880-1886` |
| `_git_out` 探针抛异常/超时 | 返回 `(-1,"","")` → `unknown`，不删目录 | `test_probe_timeout_is_unknown_and_preserves_repo` |
| git 安全目录拒绝 | `_trust_error` → `unknown`，提示 `safe.directory` 命令 | `test_safe_directory_refusal_is_unknown_not_invalid` |
| 预算裁剪的镜像探测 | 被裁剪且失败不写健康缓存，避免把好镜像记黑 120s | `test_budget_clipped_mirror_probe_does_not_poison_health` |
| 只读对象文件 rmtree 失败 | `_rmtree_readonly` 清只读位重试；仍失败 → 明确「无法清理残留目录」 | `_prepare_invalid_repo`；`TestSyncDoesNotDeleteArbitraryDirs` |

## 6. 稳定性与压力

- 快集（终轮）：**Ran 2536 · 0F · 0E · skip6 · coverage 81%**（`evidence/rev26-fast-r2.log`）。
- 校验异步 64MB 压测：直接哈希 53.9ms；点击到恢复 77.7ms；后台哈希期间 GUI 心跳最大停顿 **14.3ms**（p95 11.1ms）；按钮禁用/恢复/弹窗全成立（`evidence/rev26-bench-verify-async.json`）。
- 500 条结果回灌基准：p50 6.526ms / p95 8.975ms / max 10.934ms / over_100ms 0（`evidence/rev26-bench-result-flush.json`）。
- dist exe（隔离数据目录）：真克隆 `octocat/Hello-World` → 二次运行 `fetched` → `--fetch-release cli/cli` 真下载 `gh_2.107.0_windows_amd64.msi` **15,630,336B** 头 `d0cf11e0a1b11ae1` → GUI 启动存活/退出无崩溃/建库（`evidence/exe-e2e-rev26.json` 11/11）。
- 健康检查（终版产物）：`started_ok=true`，`smoke_ms=1803`，exe 43,993,253B sha `efbf94ed…` / zip 84,303,856B sha `4fbcb644…`（`evidence/v9272-health-local.json`）。

## 7. 剩余边界（非缺陷）

- 许可证（`y94`）、多显示器/拔屏（`13k`）、NVDA/撤销链路（`cuz`）仍需人工或用户拍板。
- 数据目录迁移 / 清理历史 / 导入元数据仍在 GUI 线程同步执行（Rev26 只线程化了文件校验）。
- 「校验我下载的文件…」的期望 sha 不落盘：重启后需先点一次「检查更新」。
- offscreen 环境无法替代真机 DPI/触摸/读屏验证。

## 8. 结论

未发现未关闭的 P0/P1。复审两轮（域 1 三轮）后四域全部 PASS；驳回项与修复项见 `evidence/acceptance-rev26.json`。
