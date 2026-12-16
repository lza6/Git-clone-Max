# 复审结论（第 2 轮）

## 发现

- [P3] `gcm/git/service.py:867-870` + `:987-994` `mirror_probe_timeout <= 0` 时仍报「已用尽时间预算」（D1-P3 未真正消除）— 触发场景：设置里将镜像探测超时配成 0（settings.json 手工值或旧配置）。证据：`_bounded_network_timeout(configured, None)` 返回 `max(0.0, configured)`，即 0；把截止点设在未来时返回 `min(max(0.0, configured), remaining)`，也是 0。随后 `_probe_mirror` 命中 `probe_timeout <= 0`，返回 `False, 0, tr("已用尽时间预算")`；`_resolve_clone_url`（`~:1029-1032`）、`_update_bare_mirror`、`_fetch_remote` 中对 `_bounded_network_timeout(...) <= 0` 的前置判断也输出「单仓时间预算已用尽…」。这条文案还会进入 clone 输出尾部，`_classify_failure`（`~:151-157`）最先匹配「时间预算 / time budget」，把普通网络失败误判为预算耗尽。最小修法：只在 `budget_deadline is not None and remaining <= 0` 时认定为预算耗尽。配置 `configured <= 0` 时，要么夹到一个最小值（如 1.0s），要么返回单独的「镜像探测超时配置无效」文案，不再复用预算文案；调用方的前置判断也改为直接看剩余预算。

## 上轮发现核对

- D1-P1 `_repository_state` 判定过宽 + `_git_out` 缺 longpaths → 已修复。证据：`_git_out` 现为 `["git", *_LONG_PATH_FLAG, *args]`，并返回 `(rc, stdout, stderr)`；`_repository_state` 在 `rc == -1`（超时/异常）或 stderr 命中 `dubious ownership` / `safe.directory` 时返回 `unknown`；其余判定失败只会在「有 `.git` 且除 `.git` 外无其他条目」或「无 `.git`」时返回 `invalid`，其余返回 `unknown`；`_sync_inner` 对 `unknown` 直接失败、不动目录，并给出明确报文；`_prepare_invalid_repo` 只接收 `invalid`。`local_path` 非空分支在存在 `.git` 之外条目时一律拒绝清理，`_has_user_entries` 读目录失败时按「有」处理。带用户文件的合法仓库或探测失败目录不再进入递归删除路径。
- D1-P2 本地 upstream 拼出 `./main` / 手剥 `refs/remotes/` → 已修复。证据：`_resolve_remote_ref` 改用 `for-each-ref --format=%(upstream:short)`；unborn/无 ref 时走 `_configured_remote_ref`，其中 `remote == "."` 返回分支短名（`main`），其他返回 `<remote>/<merge 短名>`；`_update`、`_merge_remote`、`_remote_head`、`_detect_conflict` 统一使用解析后的 `remote_ref`，`remote_name` 由 `remote_ref` 推导，镜像逻辑仅在 `remote_name == "origin"` 时启用；fetch/merge/rebase 命令全部改用 `remote_ref`/`remote_name`，不再硬编码 `origin/{branch}` 或 `@{upstream}`。
- D1-P3 `_probe_mirror` 配置超时 <=0 报「已用尽时间预算」 → 未完全修复，见上方 P3。预算裁剪路径已处理好（`clipped and not ok` 不写健康表；仅在剩余预算 <=0 时停止探测），但配置 `configured <= 0` 仍落到同一条预算文案分支。

## Verdict: CHANGES_REQUIRED

仅剩一处 P3：给 `configured <= 0` 加单独分支，或改由剩余预算是否耗尽来取代 `_bounded_network_timeout(...) <= 0` 来判定预算耗尽即可，其余修复均成立、无新增 P0/P1/P2。
