# 复审结论

## 发现

- [P1] `gcm/git/service.py::_repository_state` / `_sync_inner`（约 L1206–L1255、L1474–L1520）— **invalid 判定过宽，探测失败会把合法仓库当坏目录整体删除**
  - 触发场景：`rev-parse --is-bare-repository` 返回非 0 且 stderr 不是 `dubious ownership/safe.directory` 时一律判 `invalid`，随后 `_sync_inner` 走 `_prepare_invalid_repo`；当 `spec.local_path` 为空（常规 `root/folder_name`）时直接 `shutil.rmtree(repo_dir)`。以下都是可达的：① 目录内 `.git` 存在但 git 报错（`.git` 损坏/半损坏、`--separate-git-dir` 目标丢失、`.git` 是无效文件）——改动前这类目录走 `_update` 并如实报错、**不删**；② Windows 长路径：`_git_out` 未带 `_LONG_PATH_FLAG`（`-c core.longpaths=true`），而 clone/fetch/merge 都带；③ `.git` 被临时占用/权限拒绝时 `rev-parse` 非 0。此外 `--show-toplevel`/`--absolute-git-dir` 与 `Path.resolve()` 字符串不等即判 invalid（subst/8.3 短名/符号链接解析差异都会落入同一删除路径）。
  - 证据：`if bare_rc != 0: return "invalid"` 只对 `bare_rc == -1 or self._trust_error(bare_err)` 放行到 `unknown`，其余任何失败都判 `invalid`；`_prepare_invalid_repo` 注释也明说"进入本函数已明确 invalid，不会把探测失败送到这里"，但阻塞条件并不可靠。本修复目标（超时/safe.directory 不删）只覆盖了这两类。
  - 最小修法：`_repository_state` 只在 stderr 明确是 `not a git repository`（且目录无 `.git` 入口）时返回 `invalid`，其它非 0 一律 `unknown`；`_git_out` 加 `-c core.longpaths=true`（可复用 `_LONG_PATH_FLAG`）；路径比较不匹配也返回 `unknown`，或删除前要求 `not (repo_dir / ".git").exists()`。

- [P2] `gcm/git/service.py::_resolve_remote_ref` / `_update`（`remote_name = remote_ref.split("/", 1)[0]`）— **构造的 `remote/merge` 对合法 git 配置会变成非法 ref**
  - 触发场景：分支跟踪本地分支（`branch.x.remote = .`、`merge = refs/heads/main`，`git branch --set-upstream-to` 可达）。`for-each-ref %(upstream)` 返回 `refs/heads/main`，不满足 `refs/remotes/` 前缀，落到 `_configured_remote_ref` 生成 `./main`；`git merge --ff-only ./main`、`rev-parse --verify ./main` 失败 → `_update` 报「合并失败（远端提交数无法判定）」。改动前 merge 用 `@{upstream}`（即 `main`）可成功。remote 名含 `/` 时 `split("/",1)` 同样拆错（`foo/bar` → `foo`）。
  - 最小修法：`for-each-ref` 改用 `%(upstream:short)` 直接拿可用短名；`remote_name` 从 `git config --get branch.<b>.remote` 读，不再切割 ref；remote 为 `.` 时 fetch 目标按本地 ref 处理或跳过。

- [P3] `gcm/git/service.py::_probe_mirror` / `_resolve_clone_url` — `self.mirror_probe_timeout <= 0`（配置为 0）时返回/告警「已用尽时间预算」，把配置问题误报为预算耗尽，排查方向会被带偏。最小修法：先区分 `configured <= 0`（直接跳过探测）与 `remaining <= 0`（预算耗尽）。

## 验证过的点

- `_repository_state` 的 `unknown` 分支：探测超时（`_git_out` 异常 → `-1`）与 `dubious ownership/safe.directory` 均返回 `unknown`；`_sync_inner` 对该状态直接落 `FAILED` 并保留目录，不进入 `_prepare_invalid_repo`，这部分目标成立。
- 预算：`sync()` 用 `time.monotonic()` 生成唯一 `budget_deadline`，透传到 clone 主/降级链、镜像探测、precheck、update/fetch/merge/rebase、hook；`run_git_ui` 每轮把 `attempt_timeout` 裁到剩余预算、`remaining <= 0` 时不 spawn、超时重试与网络错误重试都过 `_budget_retry_allowed`；`_bounded_network_timeout` 的 `<=0` 在 `_precheck_reachable`、`_resolve_clone_url`、`_fetch_remote`、`_update_bare_mirror` 调用前均有拦截，边界（等于 0/负数/`min()`）处理一致，单调时钟用法正确（`wall_started` 只用于毫秒日志）。
- `_probe_mirror`：被预算裁剪过的失败与零超时不写健康缓存，不会一次预算耗尽把前缀记黑；`default_runner` 下限 0.05 与裁剪后的 timeout 一致。
- `_head_sha`/`_remote_head`：`--verify` + `^[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?$` 正确覆盖 SHA-1/SHA-256，修掉空 bare 仓库 `rev-parse HEAD` 回显 `HEAD` 的误判；调用处均传入解析后的 `remote_ref`。
- `_update` 按 `_repository_state` 的真实形态路由（bare 不再看 `self._mirror`）；`_update_bare_mirror` 的镜像回退加 `remote_name == "origin"` 守卫，非 origin remote 不会被改写到源站；空仓库 fetch/merge 失败不再静默落成「空仓库（暂无提交）」；`_merge_remote` 的无法判定/合并失败路径不再被吞成成功。
- `_divergence_info`/`_detect_conflict` 新增参数有 `@{upstream}` 默认值，旧调用点不受影响。
- `_prepare_invalid_repo` 对 `spec.local_path` 非空路径先做可见项检查再调 `_safe_rmtree_partial`，比原实现更保守（不误删含 `.git` 加用户文件的目录）；`_rmtree_readonly` 的 `onerror` 先清只读位再重试，异常由外层 `suppress` 收敛到「清理失败」分支；`_safe_rmtree_partial` 改 `contextlib.suppress` 语义等价。
- 新加/改动的 `subprocess` 调用均带 `text=True, encoding="utf-8"`，符合仓库的编码 AST 守卫。
- **需要在 diff 外核对**（给定内容无法验证）：`_git_out` 返回二元组→三元组后所有调用点与测试是否已同步（旧 `rc, out = self._git_out(...)` 会 `ValueError`，影响 `tests/test_g80*` 等）；`CloneWorker` 的 budget 透传；`CAT_BUDGET` 的定义与 `errors.classify_error` 归类改动不在 diff 内，预算失败目前只靠 `_classify_failure` 的文本分支；`_clone` 的 on_line 包装是否把 `run_git_ui` 的预算 warn 写进 tail（决定 `_classify_failure` 预算分支能否命中）。

## Verdict: CHANGES_REQUIRED

（仅基于给定 diff 复审，未运行测试；P1 需修复后才能满足「探测失败不删有效目录」的目标。）
