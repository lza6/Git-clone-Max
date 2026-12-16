# 复审结论（第 2 轮）

## 发现

- [P3] `scripts/ui_click_acceptance.py:~240` 的 `verify_late_result_logged` 断言没有把本次调用与前面 check 11 的日志分开，存在误判为通过的风险。证据：check 11 走的是同一个处理函数 `_on_file_verify_checked`（文件 SHA 匹配的路径），通常也会写入包含「校验通过。SHA256」的日志；check 13 只在整个 `win.log.snapshot()` 中查找任一包含该文字的条目，所以即使迟到结果完全没有写日志，只要此前 check 11 写过，断言仍会通过。最小修法：在 check 13 执行前记录 `before = len(win.log.snapshot())`，执行后断言 `after == before + 1`，并且新增的那一条文本包含「校验通过。SHA256」。

- [P3] `tests/test_publish.py:~318` 的 `test_release_docs_match_tag_trigger` 没有确认手动 `workflow_dispatch` 确实能触发打包。证据：文档断言包含「推送 `v*` tag（或手动 `workflow_dispatch`）」，但测试对 `packaging` 只断言它包含 `startsWith(github.ref, 'refs/tags/v')` 且没有 `needs:`；`workflow_dispatch` 事件的 `github.ref` 通常是 `refs/heads/<branch>`，如果 `ci.yml` 的 `packaging.if` 只有 `startsWith(...)` 而没有 `|| github.event_name == 'workflow_dispatch'`，手动触发实际不会运行 `packaging`，而新测试仍会通过（本轮 diff 未包含 `ci.yml`，静态无法核实）。最小修法：在 `test_tag_push_reaches_packaging_only` 中补上 `assertIn("github.event_name == 'workflow_dispatch'", packaging)`；如果 `ci.yml` 不支持手动触发，就把文档断言改成只写 tag。

## 上轮发现核对

- [P2] CLAUDE.md 中的 `_ACCEPTED_OVERSIZED` 与 dev_metrics 导出的 `ACCEPTED_OVERSIZED` 不一致 → 已修复：`CLAUDE.md:249` 已改为 `ACCEPTED_OVERSIZED`。同一批还把 `tests/test_g84_quality_gates.py:69` 的断言从硬编码 3 个元素的 `EXPECTED_OVERSIZED` 改为与 `dev_metrics.ACCEPTED_OVERSIZED` 整体比对；`quality_baseline.json` 和 `dev_metrics.py` 不在本轮 diff 内，两者是否同为 6 项只能根据测试结果确认（如果基线仍是旧 3 项，这条会变红，不会悄悄通过）。

- [P3] 4 个预算耗尽测试把时钟固定，但没有断言 `run_git_ui` 确实被调用 → 已修复：`test_empty_repo_fetch_budget_exhaustion_reports_budget`、`test_empty_repo_merge_budget_exhaustion_reports_budget`（≥2 次）、`test_update_fetch_budget_exhaustion_reports_budget`、`test_bare_mirror_fetch_budget_exhaustion_reports_budget` 都加入了 `seen` 列表并断言其非空/长度，而且 fake_run 会真实执行一次命令。四个用例的 `time.monotonic` 补丁是全局的 stdlib `time`，但在单线程单元测试窗口内没有副作用路径。

- [P3] `verify_click_disables_button` 没有验证 gate 未放开期间按钮持续禁用 → 已修复：check 11 用 `threading.Event` 的 gate 把 worker 卡在 `_slow_verify` 中，点击后执行 `QTest.qWait(150)` 再断言禁用，然后 `gate.set()`，再等 `wait_until` 恢复；如果实现改为按值导入 `verify_by_sha256` 导致 patch 失效，这条会变成红色失败，不会误判通过。

- [P3] `test_publish` 未断言 packaging 无 `needs` / 其它 job 的 skip-if 覆盖完整 → 已修复：`TestReleaseWorkflowTriggers.test_tag_push_reaches_packaging_only` 断言 tag 入口、`packaging` 无 `needs:`、job 集合等于 6 个具名 job，并逐个断言非 packaging job 的 `if` 包含 `github.event_name != 'push' || !startsWith(github.ref, 'refs/tags/v')`。该断言依赖 `ci.yml` 中的表达式字面完全一致，这属于守卫的刻意严格（改了工作流条件就必须复审），不作为缺陷。

新增测试与文档（`tests/test_core.py` 的 `TestRepositoryBudget` 16 例、`TestGitStateRecovery` 13 例、`TestReleaseWorkflowTriggers` 3 例、CLAUDE.md / architecture.md 行数口径、9.27.2 changelog 条目）数量与 changelog 声明一致，未发现逻辑性错误或新增回归。

## Verdict: PASS

（仅两条 P3 测试断言隔离度建议，不阻塞；`ci.yml` 与 `quality_baseline.json` 不在本次 diff 内，相关条件一致性按测试执行结果确认。）
