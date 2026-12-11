## Summary

审查范围覆盖 `gcm/db/txn.py`（新增，diff 未附但已存在于工作树）、`repo_db.py` 迁移与事务、三个 mixin 的写路径、`settings.py` keyring 分槽、`publish_release.py` 直连兜底，以及两个新测试文件。方向正确：v8 前固化 `user_version=7` 确实修掉了「降级判据恒假 → 每次启动崩」的死锁；`_FtsDegradesOnFreshAndUpgradedDb` 与 `TestMixinWritesRollback` 这两条**能在旧代码上红**（已核对旧实现无 rollback、v1–v7 DDL 会随 rollback 一起回退），不是摆设。keyring 分槽的 save/load 两侧对称（load 已全走 `_decrypt_tracked(field, …)`，`host_tokens.{k}` 与 save 侧完全一致），DPAPI/xor 路径不依赖槽名，未受影响。

三个问题值得改：发布脚本有一条必崩路径；`_begin_immediate` 的注释许诺了它没做到的事；新测试恰好漏掉了用户点名的那半个保护。

## Critical Issues

**1. `scripts/publish_release.py:564` — 兜底成功后立刻用坏链路，未捕获异常直接崩**

```python
except Exception as e:
    print(f"[WARN] PyGithub 上传失败...")
    if not _direct_upload(...): return 1
    asset = next((a for a in rel.get_assets() if a.name == ARTIFACT_NAME), None)
```

触发条件恰恰就是兜底的动机：代理慢 → PyGithub 900s 超时 → 直连上传成功 → 紧接着 `rel.get_assets()` 又走同一条坏代理。这次调用**不在任何 try 里**，PyGithub 再超时时异常直接穿到 top-level，脚本以 traceback 退出，而资产其实已经传上去了。`_upload_portable`（:250）里的同名调用在 `main` 的 try/except（:572）内，主产物这处不在。

**2. `gcm/db/repo_db.py:190-196` — 注释宣称修掉的问题没有修掉**

```python
Rev25：...此前的 `except ... pass` 会把「事务已悬挂」伪装成「已在事务中」，
让 write_txn 提交不属于它的事务。
if self._conn.in_transaction:
    return
```

`in_transaction` 为真时静默返回，`txn.py` 的 `else: db._conn.commit()` 照样会提交一个不是它开的事务。旧代码用异常判断，新代码用状态判断，**语义完全等价**——真正修掉的只有「锁超时被吞」这一半。目前没有嵌套调用点（我核过 `repo_db` 里所有 `write_txn` 都是叶子），所以还不是现存 bug；但 `_lock` 是 RLock，嵌套时不会阻塞，将来在 `write_txn` 体内调另一个 `write_txn` 方法（比如 `upsert_repo` 里顺手调 `add_sync_history`）就会提前提交外层。

## Required Changes

**R1 — 修 `publish_release.py:564`。** 最小改法：把那段 `next(...)` 包进 `try/except Exception: asset = None`，或直接删掉——`_direct_upload` 已经用 `size == path.stat().st_size` 校验过内容完整性，这次 `get_assets()` 的唯一产出是一行日志和一个可能因 API 缓存而误报的 `return 1`。

**R2 — `txn.py` 记录「是不是我开的」。** 三行：

```python
started = not db._conn.in_transaction
db._begin_immediate()
...
else:
    if started: db._conn.commit()
```

`_begin_immediate` 侧保持现在的 `in_transaction` 早退（对已有事务不重启是对的），提交责任收回到开启者手里。这样 :194 的注释才成立。

**R3 — 补 v9 失败测试。** `TestFtsDegradesOnFreshAndUpgradedDb` 只覆盖 v8 失败。diff 里第二个 `conn.commit()`（`repo_db.py:104`）的全部意义是「v9 失败时 `v_now` 必须是 8 而不是 7，否则被误判为 v8 降级」——删掉那行，现有测试仍然全绿。这条保护是本次改动的一半，零覆盖。

```python
with mock.patch("gcm.db.repo_db.migrate_to_v9",
                side_effect=sqlite3.OperationalError("disk I/O error")):
    with self.assertRaises(sqlite3.OperationalError):
        Database(tmp / "repos.db")
conn = sqlite3.connect(tmp / "repos.db")
self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 8)
```

**R4 — keyring 升级迁移缺失（`settings.py:169-175`）。** docstring 写「token 沿用旧槽（兼容历史数据）」，但历史数据的实际内容是：旧版 `save` 顺序里 proxy 最后写，所以 `github_token` 槽里躺的是**代理 URL**。升级后：

- `token` 从旧槽解出 → 得到 `http://user:pass@127.0.0.1:7890`，所有 API 请求带这个 Authorization；
- `proxy`/`host_tokens`/`notify_webhook_token`/`alert_im_token` 改读新槽 `settings.*` → 全空。

净效果：用户凭据看起来「还在」（设置页有个值），实际是错的，且代理凭空消失。影响面有限（`_detect_backend` 在 DPAPI 可用时不会走到 keyring，Windows 打包产物走 `dpapi_ctypes`），但 Linux/macOS 源码运行是这条路径。要么加一次 `_migrate_legacy_keyring_slot()`（新槽为空时**只**回填 proxy——它是唯一可能被写进旧槽的合法值，其余字段回填只会复制错值），要么在 `_keyring_user` docstring 里把「旧槽内容不可信」写清楚并在 `undecryptable_fields()` 里暴露。

## Suggestions

`repo_db.py:153` 的 `except sqlite3.OperationalError` 粒度仍然太宽。`database is locked`、`disk I/O error`、`database or disk is full` 都是 `OperationalError`，且都可能发生在 `CREATE VIRTUAL TABLE` 这一句上。一旦命中，`_mark_v8_degraded` 把 `user_version` 推到 9，**永远不再重试建表**——一次并发写锁就能把这个用户的 FTS 搜索永久降级。判据收窄到 `"no such module"` / `"no such tokenizer"` 才走降级，其余 `raise`，代价只是多两行字符串匹配。

`settings.py:244` 的 `_decrypt_or_keep` 已无调用点（`load` 全部改走 `_decrypt_tracked`），且签名里没有 `field`、内部用默认 `"token"`。它是「下次有人拿它处理 proxy 就静默解错槽」的陷阱，删掉或补 `field` 参数。

`publish_release.py:222` 的 `-X POST` 配 `-L`：301/302 时 curl 会保持 POST 但丢弃 body（要 `--post301/--post302` 才重发）。GitHub 上传当前返回 201 不重定向，所以没炸；去掉 `-L` 或补那两个开关都是零成本加固。`--retry-all-errors` 需 curl ≥ 7.71，本机 8.18 没问题，换机器跑才需要注意。

`history_prune.py:88` 的 `_prune_counter = 0` 从锁内移到了锁外，与并发 `add_sync_history` 的递增存在竞态。后果只是「偶尔少 prune 一次」，不值得为它动结构——但知道它在那儿。

## Verdict

**CONDITIONAL PASS。** 迁移原子性、mixin rollback、`in_transaction` 三个方向都对，测试能真红；R1 是一条会打断发布的现存崩溃路径，必须修；R2 的注释与实现不符，要么改代码要么改注释，别留着；R3 是本次改动的核心保护却零覆盖。R4 按影响面排在最后，但它在 Linux/macOS 上是数据可见的。
