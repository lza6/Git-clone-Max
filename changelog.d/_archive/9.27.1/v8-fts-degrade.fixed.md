# 无 FTS5 的 SQLite 首次启动不再崩溃（v8 迁移失败可降级）
迁移到 v8 前先固化并提交 user_version=7；新库/旧升级库 FTS 建表失败后停在 7 → 降级 LIKE 并继续 v9，不再每次启动撞同一异常
只读连接修正类属性兜底（__dict__ 判断），不再白抛 FTS 查询
@verify tests.test_rev25_db_hardening::TestFtsDegradesOnFreshAndUpgradedDb（v0 首启 + 重开）
