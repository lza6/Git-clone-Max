# 复审结论

## 发现

- [P2] `tests/test_g84_quality_gates.py:70` 与 `CLAUDE.md:250` 对同一符号有两种拼写 — 触发场景：`tests/test_g84_quality_gates.py:70` 断言中用的是 `_load("dev_metrics").ACCEPTED_OVERSIZED`，而同一 diff 里 `CLAUDE.md:250` 写的是「已在 `_ACCEPTED_OVERSIZED` 登记」（该句为未改动上下文）。证据：diff 内两处必然有一处与实际模块不符。若 `scripts/dev_metrics.py` 实际导出的是 `_ACCEPTED_OVERSIZED`，新测试会在属性访问处抛 `AttributeError`，这条测试直接失败（而非断言失败），CI 变红；若实际导出的是 `ACCEPTED_OVERSIZED`，则是 CLAUDE.md 过期描述。最小修法：核对 `scripts/dev_metrics.py` 中的定义名，统一到实际名（若为测试笔误改测试，若为文档笔误改 CLAUDE.md 那一行的名字）。注意旧的 `EXPECTED_OVERSIZED` 字面量是 3 个模块，基线却声称 6 个文件超 800 行，本次改动同时改变了断言覆盖范围，必须确认改动后基线集合与登记集合确实相等，而不是靠改名绕开。

- [P3] `tests/test_core.py:384` 起 `TestRepositoryBudget` 的预算耗尽类测试没有断言 `run_git_ui` 确实执行过 — 触发场景：`test_empty_repo_fetch_budget_exhaustion_reports_budget`、`test_empty_repo_merge_budget_exhaustion_reports_budget`、`test_update_fetch_budget_exhaustion_reports_budget`、`test_bare_mirror_fetch_budget_exhaustion_reports_budget` 都把 `gcm.git.service.time.monotonic` 固定为 `deadline + 1`（整次调用已经过期），只断言最终 message 为「单仓时间预算已用尽」。同一套件中 `_sync_inner` 与 `_clone` 的入口 deadline 判断已被证实存在（`test_exhausted_precheck_*`、`test_budget_exhausted_during_mirror_probe_*` 就依赖它），如果 `_update` / `_update_bare_mirror` 入口处也有同样判断，这些测试会在进入 fetch/merge 之前短路并仍然通过，无法证明「单步执行后分类为预算错误」这条新逻辑存在；删掉 post-step 判断它们照样通过。对比 `test_merge_budget_exhaustion_does_not_start_rebase` 与 `test_unknown_commit_count_merge_budget_exhaustion_reports_budget` 用了 `seen` 记录命令，说明作者知道需要这一形状。最小修法：在这四个测试里用 `fake_run` 记录调用并断言 `len(seen) >= 1`（或让假时钟在首次 `run_git_ui` 之后才返回过期时间，例如 `side_effect=[t0, t0, deadline+1, ...]`）。

- [P3] `scripts/ui_click_acceptance.py:196` `verify_click_disables_button` 只验证「点击后曾处于禁用」，没有验证「gate 未放开期间一直禁用」 — 触发场景：`wait_until(lambda: not win.btn_verify_file.isEnabled(), 2)` 在同步 click 返回时通常立刻为真（按钮在线程启动前已被禁用）；若 `mock.patch("gcm.util.hashfile.verify_by_sha256")` 因为 `update_flow` 采用 `from ... import` 形式而失效，或日后实现改为在 GUI 线程直接计算，后续 `wait_until(isEnabled, 5)` 同样立即为真，检查全部通过，而 `_slow_verify`/`gate` 从未真正阻塞过任何东西。最小修法：在点击后、`gate.set()` 前插入 `QTest.qWait(150)` 再断言 `not isEnabled()`，把「后台线程阻塞期间按钮保持禁用」变成可失败的断言。

## 验证过的点

- 新增 `TestGitStateRecovery` 的多数用例走真实 git（bare mirror 二次同步、半成品 `.git` 被真实 clone 替换、worktree 在 `mirror=True` 下真正更新并落盘、空裸仓报 `empty`、unborn 分支按 `branch.<name>.remote/merge` 解析 upstream），没有把被测分支 mock 掉，也没有依赖绝对日期。
- `test_merged_uses_origin_ref` / `test_configured_upstream_*` 覆盖了「@{upstream} 不存在 → 回退 origin/main」与「配置了 upstream → fetch/merge/count 都走 upstream」两条互斥路径，命令参数断言（`seen[0][-1] == "origin/main"`）落在真实分支上。
- `test_run_git_ui_absolute_deadline_caps_command_timeout` 用真实子进程（`sys.executable` + sleep 30）验证 deadline 确实裁剪了单命令超时，断言 elapsed < 3s 且输出含「时间预算」，不是纯 mock。
- `unknown` 状态两个用例（`_git_out` 返回 -1 / 128 dubious ownership）在 `_sync_inner` 层断言了未推送文件与 `.git` 保留，对得上「不得当 invalid 删除目录」的目标。
- `CAT_BUDGET` 覆盖完整：`tests/test_c2_ux.py` 把它纳入 `action_kind_for` 闭包，`tests/test_g71_event_stream.py` 断言 `retryable=False`、`action_kind="open_settings"`、英文输入同样归类；`docs/agent-contract.md:375` 的 category 列表与 `retryable=false` 描述与此一致。
- `tests/test_g58_mirror_failover.py` 的 lambda 已适配 `**kw`，`_clone` 新关键字参数不会让旧打桩失效。
- `mirror_probe` 缓存隔离：`test_budget_clipped_mirror_probe_does_not_poison_health` 在用例开头 `reset_cache_for_tests()`，且断言终态为 `None`，不向后续用例留下"https://m"的污染记录。
- `TestVerifyFlowNonBlocking` 用真实 `MainWindow` 与 `QTest`，线程启动失败路径通过 patch `update_flow.threading.Thread` 强制抛错来验证按钮恢复、状态栏清空与警告弹窗；`_close_requested` 两条用例走的是生产槽 `on_file_verified`/`_emit_log`。
- 文档内部数字无矛盾：CLAUDE.md 与 architecture.md 的超 800 行集合（main_window 3734 / service 2436 / engine 1865 / zh 1363 / en 1368 / progress_table 808）一致，`settings_actions.py` 347、`update_flow.py` 262 仅出现在 architecture.md，未与 CLAUDE.md 残留旧值冲突。
- 本 diff 不含 `gcm/__init__.py`；`docs/agent-contract.md` 已升 9.27.2，需确认代码侧版本已经同步（否则 version 来自 `gcm.__version__` 的守卫会拦）。

## Verdict: CHANGES_REQUIRED

---

跳过项与风险：未运行任何测试或 `scripts/dev_metrics.py`（只读复审，无工具），因此 `ACCEPTED_OVERSIZED` 的真实符号名、`_update`/`_update_bare_mirror` 是否有入口 deadline 判断均属推断；`ACCEPTED_OVERSIZED` 属性名若不匹配，影响是测试直接报错而非行为缺陷。
