# Rev25.1 修复复审

## Summary
复审范围：R1–R4 的修复是否成立，以及修复本身是否引入新缺陷。逐条对照提供的当前工作区代码片段与新增测试。

- **R1 成立**：兜底成功后 `asset = None`，后续不再触碰 `rel.get_assets()`，改用公开下载 URL；上传响应已按远端 size 校验，坏代理上无剩余调用。“直连兜底后再走坏代理”的原始失败模式已消除。
- **R2 成立**：`started = not db._conn.in_transaction` 精确记录归属，嵌套时内层退出不 commit；`_begin_immediate` 的提前 return 与之自洽，docstring 同步改写。
- **R3 成立**：`test_v9_failure_leaves_version_at_8` 断言异常上抛且 `user_version=8`，与 `repo_db` 中“升版写在迁移末尾、失败即上抛”的实现顺序一致；`_missing` 收窄后 transient locked 不再误判降级。
- **R4 成立**：`_looks_like_proxy` 判断在前、清空 token 在后，迁移只在 `not s.proxy` 时发生；GitHub token 不可能以 `http://` 等开头，误判面为零。删除无调用点的 `_decrypt_or_keep` 无残留引用（由 26 项测试通过佐证）。

## 判定：PASS

## 非阻塞说明
- `gcm/db/txn.py` 的 except 分支仍无条件 `rollback()`，嵌套时会把外层事务一并回滚——与本轮确立的“提交权归开启者”不对称。本项目的嵌套用法都是异常上抛穿透到最外层，结果与“外层自己回滚”等价，故不构成缺陷；只有将来出现“外层捕获内层异常后继续写”的调用者才需改成 SAVEPOINT。
- draft 状态下公开下载 URL 与 `asset.browser_download_url` 同为 404，两条路径行为一致，非本次引入。

限制：本次仅依据提供的代码片段与实跑结论复审，未在工作区逐文件比对全文。
