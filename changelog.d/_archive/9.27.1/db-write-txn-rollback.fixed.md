# 三个写方法纳入 write_txn，失败不留悬挂事务；BEGIN 语义不再吞锁错误
set_repo_profile / set_ssh_key / prune_history / rebuild_fts 统一 BEGIN IMMEDIATE + rollback；_begin_immediate 改用 in_transaction，锁超时/悬挂事务原样上抛
@verify tests.test_rev25_db_hardening::TestMixinWritesRollback/TestBeginImmediateSemantics + DB 相关 122 例回归
