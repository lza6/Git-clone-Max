"""Rev25（5vj 高危项）：keyring 字段隔离、FTS 首启降级、写事务回滚、BEGIN 语义。

每条都对应一个已核实的真实缺陷（前轮审计 file:line）：
- keyring 所有加密字段共用 `github_token` 单槽 → 后写覆盖（proxy 在最后，凭据串台）；
- 新库/旧升级库 FTS 建表失败时 `user_version` 回滚到 0/6 → `v_now==7` 降级判据
  永不成立 → 应用每次启动都撞同一异常；
- 三个 mixin 写方法无 rollback → 失败后事务悬挂，后续写提交边界错乱；
- `_begin_immediate` 吞全部 OperationalError → 锁失败/悬挂事务被伪装成正常。
"""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class _FakeKeyring(types.ModuleType):
    def __init__(self) -> None:
        super().__init__("keyring")
        self.data: dict[tuple[str, str], str] = {}

    def set_password(self, service: str, user: str, value: str) -> None:
        self.data[(service, user)] = value

    def get_password(self, service: str, user: str) -> str | None:
        return self.data.get((service, user))


class TestKeyringFieldIsolation(unittest.TestCase):
    def setUp(self) -> None:
        self.fake = _FakeKeyring()
        self._patch = mock.patch.dict(sys.modules, {"keyring": self.fake})
        self._patch.start()
        self.addCleanup(self._patch.stop)
        self._backend = mock.patch("gcm.db.settings._get_backend",
                                   return_value="keyring")
        self._backend.start()
        self.addCleanup(self._backend.stop)
        self.tmp = Path(tempfile.mkdtemp())
        from gcm.db.settings import SettingsStore
        self.store = SettingsStore(self.tmp / "settings.json")

    def test_fields_do_not_overwrite_each_other(self) -> None:
        s = self.store.load()
        s.token = "ghp_TOKEN"
        s.host_tokens = {"gitlab.com": "glpat-A", "gitee.com": "gtoken-B"}
        s.notify_webhook_token = "webhook-C"
        s.alert_im_token = "im-D"
        s.proxy = "http://user:pass@127.0.0.1:7890"
        self.store.save(s)

        s2 = self.store.load()
        self.assertEqual(s2.token, "ghp_TOKEN")
        self.assertEqual(s2.host_tokens, {"gitlab.com": "glpat-A", "gitee.com": "gtoken-B"})
        self.assertEqual(s2.notify_webhook_token, "webhook-C")
        self.assertEqual(s2.alert_im_token, "im-D")
        self.assertEqual(s2.proxy, "http://user:pass@127.0.0.1:7890")
        # 每个字段有独立槽（token 沿用旧槽名）
        self.assertIn(("Git-clone-Max", "github_token"), self.fake.data)
        self.assertIn(("Git-clone-Max", "settings.host_tokens.gitlab.com"), self.fake.data)

    def test_legacy_token_slot_still_reads(self) -> None:
        self.fake.data[("Git-clone-Max", "github_token")] = "ghp_LEGACY"
        (self.tmp / "settings.json").write_text(
            json.dumps({"token": "enc:v1:keyring"}), encoding="utf-8")
        s = self.store.load()
        self.assertEqual(s.token, "ghp_LEGACY")

    def test_legacy_shared_slot_proxy_is_migrated(self) -> None:
        """旧版单槽最后写 proxy：token 位解出的是代理串，必须迁回 proxy。"""
        proxy = "http://user:pass@127.0.0.1:7890"
        self.fake.data[("Git-clone-Max", "github_token")] = proxy
        (self.tmp / "settings.json").write_text(
            json.dumps({"token": "enc:v1:keyring"}), encoding="utf-8")
        s = self.store.load()
        self.assertEqual(s.token, "")
        self.assertEqual(s.proxy, proxy)
        self.assertEqual(self.store.undecryptable_fields(), ())


class TestFtsDegradesOnFreshAndUpgradedDb(unittest.TestCase):
    def test_fresh_db_without_fts_still_opens(self) -> None:
        from gcm.db.repo_db import Database
        tmp = Path(tempfile.mkdtemp())
        with mock.patch("gcm.db.repo_db.migrate_to_v8",
                        side_effect=sqlite3.OperationalError("no such module: fts5")):
            db = Database(tmp / "repos.db")
            try:
                self.assertFalse(db._fts_ready)
                ver = db._conn.execute("PRAGMA user_version").fetchone()[0]
                self.assertEqual(ver, 9, "降级后必须继续推进到当前 schema 版本")
                self.assertEqual(db.search_repos("anything"), [])
            finally:
                db.close()
            # 再次打开（模拟第二次启动）不得再抛
            db2 = Database(tmp / "repos.db")
            try:
                self.assertEqual(db2._conn.execute(
                    "PRAGMA user_version").fetchone()[0], 9)
            finally:
                db2.close()

    def test_transient_lock_is_not_degraded(self) -> None:
        """锁冲突不是「模块缺失」：必须上抛并停在 7，否则永久丢 FTS 且不再重试。"""
        from gcm.db.repo_db import Database
        tmp = Path(tempfile.mkdtemp())
        with mock.patch("gcm.db.repo_db.migrate_to_v8",
                        side_effect=sqlite3.OperationalError("database is locked")):
            with self.assertRaises(sqlite3.OperationalError):
                Database(tmp / "repos.db")
        conn = sqlite3.connect(str(tmp / "repos.db"))
        try:
            self.assertEqual(
                conn.execute("PRAGMA user_version").fetchone()[0], 7,
                "暂时性失败不得被固化成降级版本")
        finally:
            conn.close()

    def test_v9_failure_leaves_version_at_8(self) -> None:
        """v9 失败必须上抛；user_version 停在 8，不得回退成 7（会被误判 v8 降级）。"""
        from gcm.db.repo_db import Database
        tmp = Path(tempfile.mkdtemp())
        with mock.patch("gcm.db.repo_db.migrate_to_v9",
                        side_effect=sqlite3.OperationalError("disk I/O error")):
            with self.assertRaises(sqlite3.OperationalError):
                Database(tmp / "repos.db")
        conn = sqlite3.connect(str(tmp / "repos.db"))
        try:
            self.assertEqual(
                conn.execute("PRAGMA user_version").fetchone()[0], 8)
        finally:
            conn.close()


class _FailingConn:
    """在匹配的 SQL 上抛错；其余调用透传到真实连接（C 连接无法 mock 属性）。"""

    def __init__(self, real, needle: str) -> None:
        self._real = real
        self._needle = needle

    def execute(self, sql, *args, **kwargs):
        if self._needle in sql:
            raise sqlite3.OperationalError("disk I/O error (injected)")
        return self._real.execute(sql, *args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._real, name)


class TestMixinWritesRollback(unittest.TestCase):
    def setUp(self) -> None:
        from gcm.db.repo_db import Database
        self.tmp = Path(tempfile.mkdtemp())
        self.db = Database(self.tmp / "repos.db")

    def tearDown(self) -> None:
        self.db.close()

    def test_profile_ssh_prune_leave_no_transaction(self) -> None:
        from gcm.models import RepoSpec
        repo_id = self.db.upsert_repo(
            RepoSpec(owner="o", repo="r", url_https="https://github.com/o/r.git"),
            str(self.tmp / "clones" / "o__r"))
        from gcm.app.knowledge import RepoProfile
        for needle, call in (
            ("UPDATE repos SET profile_json",
             lambda: self.db.set_repo_profile(repo_id, RepoProfile())),
            ("UPDATE repos SET ssh_key",
             lambda: self.db.set_ssh_key(repo_id, "C:/k")),
            ("DELETE FROM sync_history",
             lambda: self.db.prune_history()),
        ):
            with self.subTest(needle=needle):
                real = self.db._conn
                self.db._conn = _FailingConn(real, needle)
                try:
                    with self.assertRaises(sqlite3.OperationalError):
                        call()
                finally:
                    self.db._conn = real
                self.assertFalse(real.in_transaction,
                                 "失败后不得留下悬挂事务")


class TestBeginImmediateSemantics(unittest.TestCase):
    def setUp(self) -> None:
        from gcm.db.repo_db import Database
        self.tmp = Path(tempfile.mkdtemp())
        self.db = Database(self.tmp / "repos.db")

    def tearDown(self) -> None:
        self.db.close()

    def test_lock_conflict_raises_instead_of_silent_pass(self) -> None:
        self.db._conn.execute("PRAGMA busy_timeout=50")
        other = sqlite3.connect(str(self.tmp / "repos.db"), timeout=0.05)
        try:
            other.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.OperationalError):
                self.db._begin_immediate()
        finally:
            other.rollback()
            other.close()

    def test_existing_transaction_is_not_restarted(self) -> None:
        self.db._conn.execute("BEGIN IMMEDIATE")
        self.assertTrue(self.db._conn.in_transaction)
        self.db._begin_immediate()  # 不得抛 "cannot start a transaction within a transaction"
        self.assertTrue(self.db._conn.in_transaction, "外层事务必须保持")
        self.db._conn.rollback()
        self.assertFalse(self.db._conn.in_transaction)

    def test_inner_write_txn_does_not_commit_outer(self) -> None:
        from gcm.db.txn import write_txn
        conn = self.db._conn
        conn.execute("BEGIN IMMEDIATE")
        try:
            with self.db._lock, write_txn(self.db):
                conn.execute("CREATE TEMP TABLE _probe(x)")
                conn.execute("INSERT INTO _probe VALUES (1)")
            self.assertTrue(conn.in_transaction, "内层提交权越界会把外层提前提交")
        finally:
            conn.rollback()
        self.assertFalse(conn.in_transaction)


if __name__ == "__main__":
    unittest.main()
