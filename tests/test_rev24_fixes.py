# -*- coding: utf-8 -*-
"""Rev24 批次守卫：B3 长路径 · B5 MCP 结构化输出 · 全量审计修复批。

B3 背景：agent-backlog-20261130 Top-3。Windows 上 clone 含长文件名（>260 字符
全路径）的仓库会报 `Filename too long` 并使整次克隆失败；git 侧开
`-c core.longpaths=true` 即修复。守卫两层：命令组装含该参数；真实 file:// 深路径
仓库在 Windows 上「裸 clone 必败、service 命令必成」。

审计修复批（2026-11-30 全量逐行审计落地项）：engine 预检/退避/去重、队列单批、
分类链单源、DB 导入事务/时间戳、告警时间格式、release 末次重试、空仓库复活、
归档路径、CLI 旗标顺序、HTTP Content-Length、UI 撤销接线/并发标签/end_bulk。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class TestLongPathFlagWiring(unittest.TestCase):
    """clone 命令必须携带 -c core.longpaths=true（工作树物化点）。"""

    def _cmd(self) -> list[str]:
        from gcm.git.service import GitService
        from gcm.models import RepoSpec
        svc = GitService(Path(tempfile.mkdtemp(prefix="gcm_rev24_cmd_")))
        spec = RepoSpec("o", "r", url_https="https://github.com/o/r.git")
        return svc.build_clone_cmd(spec)

    def test_clone_cmd_has_longpaths(self):
        cmd = self._cmd()
        pairs = list(zip(cmd, cmd[1:]))
        self.assertIn(("-c", "core.longpaths=true"), pairs,
                      "clone 命令缺少 -c core.longpaths=true")

    def test_flag_is_valid_git_syntax(self):
        """参数顺序合法：git -c <k=v> clone ...（-c 必须紧贴 git 之后）。"""
        cmd = self._cmd()
        self.assertEqual(cmd[0], "git")
        self.assertEqual(cmd[1:3], ["-c", "core.longpaths=true"])


@unittest.skipUnless(os.name == "nt", "MAX_PATH 限制仅 Windows")
class TestLongPathCloneE2E(unittest.TestCase):
    """真实 E2E：深路径仓库「裸 clone 必败、service 命令必成」。"""

    def _git(self, args: list[str], cwd: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=120)

    def test_deep_path_repo_clone(self):
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_lp_"))
        src = tmp / "src"
        src.mkdir()
        deep = src
        for i in range(4):
            deep = deep / ("d" * 55 + str(i))
        deep.mkdir(parents=True)          # Python 自动使用扩展路径，可创建
        (deep / "f.txt").write_text("x", encoding="utf-8")

        linux_flag = ["-c", "core.longpaths=true"]
        r = self._git([*linux_flag, "init", "-q"], src)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self._git([*linux_flag, "add", "."], src)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self._git([*linux_flag, "-c", "user.email=t@t", "-c", "user.name=t",
                       "commit", "-qm", "x"], src)
        self.assertEqual(r.returncode, 0, r.stderr)

        # 阴性对照：显式关闭 longpaths 的裸 clone 必须失败（证明路径真的超限）
        neg = tmp / "neg"
        r = self._git(["-c", "core.longpaths=false", "clone", "-q",
                       src.as_uri(), str(neg)], tmp)
        self.assertNotEqual(r.returncode, 0,
                            "深路径克隆竟然成功——测试仓库路径未超 260 字符")

        # 阳性：service 构建的命令（含 -c core.longpaths=true）必须成功
        from gcm.git.service import GitService
        from gcm.models import RepoSpec
        svc = GitService(tmp / "out")
        dest = tmp / "out" / "deep_clone"
        spec = RepoSpec("a", "b", url_https=src.as_uri(), folder_name="deep_clone")
        cmd = svc.build_clone_cmd(spec, repo_dir=dest, url_override=src.as_uri())
        r = subprocess.run(cmd, cwd=str(tmp), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
        self.assertEqual(r.returncode, 0, f"service 克隆失败：{r.stderr[-600:]}")
        self.assertTrue(dest.joinpath("d" * 55 + "0").exists(),
                        "克隆成功但深路径目录缺失")


# ---------------------------------------------------------------------- B5 MCP

def _write_db(data_dir: Path) -> None:
    from gcm.db.repo_db import Database
    from gcm.models import RepoSpec
    db = Database(data_dir / "repos.db")
    spec = RepoSpec(owner="alice", repo="demo",
                    url_https="https://ghp_secret@github.com/alice/demo.git",
                    folder_name="alice__demo")
    db.upsert_repo(spec, local_path=str(data_dir / "alice__demo"), host="github.com")
    db.close()


def _validate(schema: dict, value) -> list[str]:
    """outputSchema 用到的 JSON Schema 子集校验（type/required/properties/items）。"""
    errs: list[str] = []
    t = schema.get("type")
    if t == "object":
        if not isinstance(value, dict):
            return [f"期望 object，得到 {type(value).__name__}"]
        for key in schema.get("required", []):
            if key not in value:
                errs.append(f"缺少必需键 {key}")
        for key, sub in (schema.get("properties") or {}).items():
            if key in value:
                errs.extend(_validate(sub, value[key]))
    elif t == "array":
        if not isinstance(value, list):
            return [f"期望 array，得到 {type(value).__name__}"]
        for item in value:
            errs.extend(_validate(schema.get("items") or {}, item))
    elif t == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            errs.append(f"期望 integer，得到 {type(value).__name__}")
    return errs


class TestMcpB5(unittest.TestCase):
    """B5：版本协商 + structuredContent/outputSchema + 未方法错误 + 列表确定性。"""

    def _run(self, data_dir: Path, reqs: list[dict]) -> list[dict]:
        import io
        from unittest import mock

        from gcm.mcp_server import run_stdio
        buf = io.StringIO()
        payload = "\n".join(json.dumps(r) for r in reqs) + "\n"
        with mock.patch("sys.stdin", io.StringIO(payload)), \
             mock.patch("sys.stdout", buf), \
             mock.patch("sys.stderr", io.StringIO()):
            rc = run_stdio(data_dir, allow_export=False)
        self.assertEqual(rc, 0)
        return [json.loads(line) for line in buf.getvalue().splitlines() if line.strip()]

    def test_initialize_echoes_supported_and_falls_back(self):
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_mcp_"))
        out = self._run(tmp, [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-03-26"}},
            {"jsonrpc": "2.0", "id": 2, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "id": 3, "method": "initialize",
             "params": {"protocolVersion": "2099-01-01"}},
        ])
        versions = [o["result"]["protocolVersion"] for o in out]
        self.assertEqual(versions, ["2025-03-26", "2025-06-18", "2025-06-18"])

    def test_structured_content_conforms_to_output_schema(self):
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_mcp2_"))
        _write_db(tmp)
        out = self._run(tmp, [
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "list_repos", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "status", "arguments": {}}},
        ])
        tools = {t["name"]: t for t in out[0]["result"]["tools"]}
        for resp, name in ((out[1], "list_repos"), (out[2], "status")):
            with self.subTest(tool=name):
                result = resp["result"]
                self.assertIn("outputSchema", tools[name])
                self.assertIn("content", result, "CallToolResult 缺规范必填的 content")
                text_payload = json.loads(result["content"][0]["text"])
                self.assertEqual(result["structuredContent"], text_payload,
                                 "content 文本与 structuredContent 必须是同源双写")
                errs = _validate(tools[name]["outputSchema"],
                                 result["structuredContent"])
                self.assertEqual(errs, [], f"{name} 的 structuredContent 不合 schema")
                # 既有顶层字段原位保留（老消费方不受影响）
                self.assertIn("count" if name == "list_repos" else "status", result)

    def test_unknown_method_returns_mcp_error(self):
        """2026-07-28 客户端先探 server/discover：必须立即拿到 -32601 而不是超时。"""
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_mcp3_"))
        out = self._run(tmp, [
            {"jsonrpc": "2.0", "id": 9, "method": "server/discover", "params": {}},
        ])
        self.assertEqual(out[0]["error"]["code"], -32601)

    def test_tools_list_deterministic(self):
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_mcp4_"))
        out = self._run(tmp, [
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        ])
        self.assertEqual(json.dumps(out[0]["result"], sort_keys=True),
                         json.dumps(out[1]["result"], sort_keys=True))

    def test_empty_db_status_shape_matches_real_db(self):
        """空数据目录与真实库对 status 必须返回同一形状（此前键名不一致）。"""
        from gcm.mcp_server import _EmptyDB
        fake = _EmptyDB().stats_overview()
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_mcp5_"))
        from gcm.db.repo_db import Database
        db = Database(tmp / "repos.db")
        real = db.stats_overview()
        db.close()
        self.assertEqual(set(fake), set(real))


# ------------------------------------------------------------------ 审计修复批

class TestEngineAuditFixes(unittest.TestCase):
    """engine：预检只认成功 / host 退避只认可重试 / 去重 normcase。"""

    def test_precheck_skips_only_success_records(self):
        from gcm.app.engine import SyncEngine
        from gcm.models import RepoSpec
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_pre_"))
        pp = tmp / "progress.json"
        engine = SyncEngine(tmp / "clones", progress_path=pp, concurrency=1)
        spec = RepoSpec("o", "r", url_https="https://example.com/o/r.git",
                        folder_name="o__r")
        (tmp / "clones" / "o__r" / ".git").mkdir(parents=True)
        engine._skip_done = True
        # 取消记录：不得当已完成（否则一次取消把仓库永久钉成 success）
        engine._progress = {"finished": [
            {"key": "o/r", "status": "cancelled", "message": "已取消"}],
            "in_progress": {}}
        self.assertIsNone(engine._precheck_skip(spec))
        # 成功记录：正常跳过
        engine._progress = {"finished": [
            {"key": "o/r", "status": "success", "message": "克隆完成"}],
            "in_progress": {}}
        pre = engine._precheck_skip(spec)
        self.assertIsNotNone(pre)
        self.assertIn("已完成", str(pre[1]))

    def test_host_backoff_signal_uses_classify_error(self):
        from gcm.app.engine import _host_backoff_signal
        from gcm.models import RepoSpec, SyncResult, SyncStatus
        spec = RepoSpec("a", "b", url_https="https://example.com/a/b.git")

        def res(status, message):
            return SyncResult(spec=spec, status=status, message=message)

        not_found = res(SyncStatus.FAILED, "remote: Repository not found.")
        self.assertEqual(_host_backoff_signal(not_found), "",
                         "404 不可重试，不得惩罚 host")
        auth = res(SyncStatus.FAILED,
                   "fatal: The requested URL returned error: 403")
        self.assertEqual(_host_backoff_signal(auth), "")
        net = res(SyncStatus.FAILED,
                  "fatal: unable to access 'https://x': Connection timed out")
        self.assertEqual(_host_backoff_signal(net), "up")
        ok = res(SyncStatus.SUCCESS, "克隆完成")
        self.assertEqual(_host_backoff_signal(ok), "down")

    def test_dedupe_normcase_same_target_dir(self):
        from gcm.app.engine import SyncEngine
        from gcm.models import RepoSpec
        s1 = RepoSpec("Foo", "Bar", url_https="https://example.com/Foo/Bar.git",
                      folder_name="Foo__Bar")
        s2 = RepoSpec("foo", "bar", url_https="https://example.com/foo/bar.git",
                      folder_name="foo__bar")
        groups = SyncEngine._dedupe_specs([s1, s2])
        # Windows 文件系统大小写不敏感：必须合并为 1 个目标；POSIX 是两个目录
        self.assertEqual(len(groups), 1 if os.name == "nt" else 2)

    def test_on_result_wires_backoff_classification(self):
        """接线级覆盖（非纯函数）：_on_result 对不可重试失败不得抬升 host 退避。"""
        from gcm.app.engine import SyncEngine
        from gcm.models import RepoSpec, SyncAction, SyncResult, SyncStatus
        eng = SyncEngine(Path(tempfile.mkdtemp(prefix="gcm_rev24_wire_")) / "clones",
                         concurrency=1)
        spec = RepoSpec("o", "r", url_https="https://github.com/o/r")
        host = eng._host_for(spec)
        not_found = SyncResult(spec=spec, status=SyncStatus.FAILED,
                               action=SyncAction.FAILED,
                               message="remote: Repository not found.")
        eng._on_result(0, not_found)
        self.assertEqual(eng._host_backoff.streak(host), 0,
                         "404 不可重试，不得经 _on_result 抬升 host 退避")
        net = SyncResult(spec=spec, status=SyncStatus.FAILED,
                         action=SyncAction.FAILED,
                         message="fatal: unable to access: Connection timed out")
        eng._on_result(0, net)
        self.assertGreaterEqual(eng._host_backoff.streak(host), 1,
                                "可重试失败必须抬升退避")


class TestQueueRunnerSingleBatch(unittest.TestCase):
    """P1：一次 tick 至多启动一批 —— 连续 launch 会把前一批 discard 掉。"""

    def test_only_one_batch_per_tick(self):
        import datetime as _dt

        from gcm.app.queue_runner import QueueRunner

        rows = [
            {"id": 1, "enabled": True, "days_set": set(range(7)),
             "start_time": "00:00", "end_time": "23:59", "on_missed": "skip",
             "last_run_at": "", "specs": [{"owner": "a", "repo": "b"}]},
            {"id": 2, "enabled": True, "days_set": set(range(7)),
             "start_time": "00:00", "end_time": "23:59", "on_missed": "skip",
             "last_run_at": "", "specs": [{"owner": "c", "repo": "d"}]},
        ]

        class _Store:
            claims: list = []
            def list_queues(self): return [dict(r) for r in rows]
            def claim_slot(self, qid, slot_key, scheduled_for, trigger, run_id):
                self.claims.append(qid)
                return True
            def mark_run(self, qid, status): pass
            def set_slot_state(self, qid, slot_key, state): pass

        store = _Store()
        launched: list = []
        runner = QueueRunner(
            store=store,
            get_settings=lambda: object(),
            launch=lambda specs: launched.append(len(specs)) or 1,
            is_busy=lambda: False,
            now_fn=lambda: _dt.datetime(2026, 11, 30, 10, 0, 0),
        )
        runner.set_enabled(True)
        n = runner.tick()
        self.assertEqual(n, 1, "一次 tick 只能启动 1 批")
        self.assertEqual(len(launched), 1, "launch 回调只能被调 1 次")
        self.assertEqual(len(store.claims), 1,
                         "第二个到点队列不得被本 tick 抢占（下个 tick 再跑）")


class TestClassifyChain(unittest.TestCase):
    """失败分类链单源：403/404 必须保留正确类别，不被网络摘要洗白。"""

    def test_403_is_auth_not_retryable(self):
        from gcm.app.errors import classify_error
        from gcm.git.service import _classify_failure
        msg, _detail = _classify_failure(
            "fatal: unable to access 'https://github.com/a/b.git/': "
            "The requested URL returned error: 403")
        self.assertIn("认证", msg)
        info = classify_error(msg)
        self.assertEqual(info.category, "auth")
        self.assertFalse(info.retryable)

    def test_404_is_not_found_and_prune_matches(self):
        from gcm.app.errors import classify_error
        from gcm.app.prune import is_remote_gone
        from gcm.git.service import _classify_failure
        msg, _detail = _classify_failure("remote: Repository not found.")
        self.assertIn("仓库不存在", msg)
        info = classify_error(msg)
        self.assertEqual(info.category, "not_found")
        self.assertFalse(info.retryable)
        self.assertTrue(is_remote_gone(
            [{"status": "failed", "message": msg}]),
            "prune 的 remote_gone 必须认产线中文文案")

    def test_network_still_retryable(self):
        from gcm.app.errors import classify_error
        from gcm.git.service import _classify_failure
        msg, _ = _classify_failure(
            "fatal: unable to access 'https://github.com/a/b.git/': "
            "Could not resolve host: github.com")
        self.assertIn("网络连接失败", msg)
        self.assertTrue(classify_error(msg).retryable)


class TestDbAuditFixes(unittest.TestCase):
    """DB：last_sync_at 更新 / 导入事务回滚 / 导入剥凭据。"""

    def _db(self, tmp):
        from gcm.db.repo_db import Database
        return Database(tmp / "t.db")

    def test_upsert_updates_last_sync_at(self):
        from gcm.models import RepoSpec
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_db1_"))
        db = self._db(tmp)
        spec = RepoSpec("a", "b", url_https="https://example.com/a/b.git")
        db.upsert_repo(spec, "/x")
        db._conn.execute("UPDATE repos SET last_sync_at='2000-01-01 00:00:00'")
        db._conn.commit()
        db.upsert_repo(spec, "/x")
        row = db.list_repos()[0]
        self.assertNotEqual(row["last_sync_at"], "2000-01-01 00:00:00",
                            "二次 upsert 必须刷新 last_sync_at（最近同步语义）")
        db.close()

    def test_import_failure_rolls_back_and_db_still_usable(self):
        from gcm.models import RepoSpec
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_db2_"))
        db = self._db(tmp)
        payload = [
            {"owner": "g", "repo": "good", "url": ""},
            {"owner": "bad", "repo": "x", "favorite": "not-a-number"},
        ]
        src = tmp / "meta.json"
        src.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(ValueError):
            db.import_metadata_json(src)
        names = {r["repo"] for r in db.list_repos()}
        self.assertIn("good", names, "前一条已提交（逐条提交语义不变）")
        self.assertNotIn("x", names, "失败的条目必须回滚，不得留下半截行")
        # 关键：异常后不得残留悬挂事务 —— 下一次写在旧实现里会被卷入半截导入
        db.upsert_repo(RepoSpec("n", "e", url_https="https://example.com/n/e.git"),
                       "/y")
        self.assertIn("e", {r["repo"] for r in db.list_repos()})
        db.close()

    def test_import_strips_url_credentials(self):
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_db3_"))
        db = self._db(tmp)
        payload = [{"owner": "s", "repo": "r",
                    "url": "https://user:secret@github.com/s/r.git"}]
        src = tmp / "meta2.json"
        src.write_text(json.dumps(payload), encoding="utf-8")
        db.import_metadata_json(src)
        url = db.list_repos()[0]["url"]
        self.assertNotIn("secret", url, "导入的 url 必须与 upsert 同一收口点剥凭据")
        db.close()


class TestStaleAlertFormats(unittest.TestCase):
    """陈旧度告警必须同时认 epoch 秒与 DB 现行 datetime 字符串。"""

    def test_datetime_string_accepted(self):
        from gcm.app.alerts import _stale_alert
        repo = {"owner": "a", "repo": "b",
                "last_sync_at": "2020-01-01 00:00:00"}
        alert = _stale_alert(repo, 30, time.time())
        self.assertIsNotNone(alert, "DB 的 datetime 字符串此前恒不触发陈旧度告警")
        self.assertEqual(alert["kind"], "stale")

    def test_epoch_float_still_accepted(self):
        from gcm.app.alerts import _stale_alert
        repo = {"owner": "a", "repo": "b",
                "last_sync_at": time.time() - 90 * 86400}
        self.assertIsNotNone(_stale_alert(repo, 30, time.time()))

    def test_fresh_repo_no_alert(self):
        from gcm.app.alerts import _stale_alert
        repo = {"owner": "a", "repo": "b",
                "last_sync_at": time.strftime("%Y-%m-%d %H:%M:%S")}
        self.assertIsNone(_stale_alert(repo, 30, time.time()))


class TestReleaseFetchFinalRaise(unittest.TestCase):
    """下载网络重试耗尽后必须抛出 —— 不得把截断的 .part 当成功产物。"""

    def test_final_network_failure_raises(self):
        import urllib.error

        from gcm.app import release_fetch as rf

        class _Boom:
            def open(self, *a, **k):  # noqa: D401
                raise urllib.error.URLError("boom")

        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_rel_"))
        asset = rf.ReleaseAsset(name="x.zip", url="http://127.0.0.1:1/x.zip", size=0)
        with mock.patch.object(rf, "_OPENER", _Boom()), \
             mock.patch.object(rf.time, "sleep", lambda s: None):
            with self.assertRaises(urllib.error.URLError):
                rf.download_asset(asset, tmp)
        self.assertFalse((tmp / "x.zip").exists(), "失败不得产出最终文件")


class TestEmptyRepoRevives(unittest.TestCase):
    """空仓库在远端出现首个提交后必须能同步到（fetch 后 ff 检出）。"""

    def _git(self, cwd, *args):
        return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                              text=True, encoding="utf-8", errors="replace")

    def test_empty_then_pushed(self):
        from gcm.git.service import GitService
        from gcm.models import RepoSpec

        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_empty_"))
        bare = tmp / "r.git"
        self.assertEqual(self._git(tmp, "init", "--bare", "-q", str(bare)).returncode, 0)
        self._git(bare, "symbolic-ref", "HEAD", "refs/heads/main")
        svc = GitService(tmp / "out")
        spec = RepoSpec("e", "r", url_https=str(bare), folder_name="e__r")
        r1 = svc.sync(spec)
        self.assertEqual(r1.action.value, "empty", r1.message)
        # 远端 push 首个提交
        work = tmp / "w"
        self._git(tmp, "clone", "-q", str(bare), str(work))
        self._git(work, "checkout", "-q", "-b", "main")
        (work / "f.txt").write_text("x", encoding="utf-8")
        self._git(work, "add", ".")
        self._git(work, "-c", "user.email=t@t", "-c", "user.name=t",
                  "commit", "-qm", "init")
        push = self._git(work, "push", "-q", "-u", "origin", "main")
        self.assertEqual(push.returncode, 0, push.stderr)
        r2 = svc.sync(spec)
        self.assertEqual(r2.status.value, "success", r2.message)
        self.assertNotEqual(r2.action.value, "empty",
                            "远端已有提交后不得再报空仓库")
        self.assertTrue(r2.head_sha, "必须检出并给出 HEAD")
        self.assertTrue((tmp / "out" / "e__r" / "f.txt").exists(),
                        "工作树文件必须真实落地")


class TestArchiveRelativeOut(unittest.TestCase):
    """归档输出用相对路径时不得写进临时克隆目录（随后被 rmtree）。"""

    def test_relative_out_kept(self):
        from gcm.git.archive import download_archive
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_arch_"))
        work = tmp / "src"
        work.mkdir()
        run = lambda *a: subprocess.run(["git", *a], cwd=str(work),
                                        capture_output=True, text=True,
                                        encoding="utf-8", errors="replace")
        run("init", "-q")
        (work / "f.txt").write_text("x", encoding="utf-8")
        run("add", ".")
        run("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x")
        old_cwd = os.getcwd()
        os.chdir(tmp)   # 相对 --out 以进程 cwd 为参照创建（git 侧必须用绝对路径）
        try:
            download_archive(str(work), "out/z.zip")
        finally:
            os.chdir(old_cwd)
        self.assertTrue((tmp / "out" / "z.zip").exists(),
                        "相对 out 的归档文件必须落在进程 cwd 下，而不是临时克隆目录里")


class TestCliFlagOrder(unittest.TestCase):
    """`--cli` 出现在非首位时不得被当成输入文件名。"""

    def test_cli_flag_not_first(self):
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_cli_"))
        env = {**os.environ, "GCM_DATA_DIR": str(tmp),
               "PYTHONIOENCODING": "utf-8"}
        proc = subprocess.run(
            [sys.executable, "-m", "gcm", "--json", "--cli", "--dry-run", "-"],
            input="https://github.com/a/b\n", capture_output=True, text=True,
            encoding="utf-8", errors="replace", env=env, timeout=120, cwd=str(ROOT))
        self.assertEqual(proc.returncode, 0,
                         f"旧实现在这里把 --cli 当文件名读：{proc.stderr[-300:]}")
        doc = json.loads(proc.stdout)
        self.assertIn("version", doc)


class TestHttpContentLength(unittest.TestCase):
    """POST Content-Length 非法（负数/非数字）必须回 400，不得挂住 handler。"""

    def _raw_post(self, header_value: str) -> bytes:
        import socket
        import threading

        from gcm.http_api import create_server
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_http_"))
        httpd = create_server("127.0.0.1:0", root=tmp / "out",
                              data_dir=tmp, allow_mutate=True)
        port = httpd.server_address[1]
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
                s.sendall(
                    ("POST /api/clone HTTP/1.1\r\n"
                     f"Host: 127.0.0.1\r\nContent-Length: {header_value}\r\n"
                     "Connection: close\r\n\r\n").encode("ascii"))
                data = b""
                while True:
                    chunk = s.recv(4096)
                    if not chunk:
                        break
                    data += chunk
            return data
        finally:
            httpd.shutdown()
            httpd.server_close()
            th.join(5.0)

    def test_negative_length_400(self):
        data = self._raw_post("-1")
        self.assertIn(b"400", data.split(b"\r\n", 1)[0],
                      "负数 Content-Length 必须 400（read(-1) 会读至 EOF 挂线程）")

    def test_non_numeric_length_400(self):
        data = self._raw_post("abc")
        self.assertIn(b"400", data.split(b"\r\n", 1)[0])


class TestUiAuditFixes(unittest.TestCase):
    """UI：操作历史撤销接线 / 并发标签同步 / 重投批次 end_bulk 成对。"""

    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_oplog_dialog_button_sets_chosen_id(self):
        from PyQt6.QtWidgets import QPushButton, QWidget

        from gcm.ui.undo_bar import build_oplog_dialog
        from gcm.util.oplog import OpLog
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_undo_"))
        oplog = OpLog(tmp / "oplog.json")
        rec = oplog.record(action="repo_tags", target="a/b", summary="改标签")
        owner = QWidget()
        owner.oplog = oplog
        dlg = build_oplog_dialog(owner)
        buttons = [b for b in dlg.findChildren(QPushButton)
                   if b.text() == "撤销" and b.isEnabled()]
        self.assertEqual(len(buttons), 1)
        buttons[0].click()
        self.assertEqual(dlg.chosen_id, rec.id,
                         "点击撤销必须把记录 id 交给调用方执行")

    def test_status_strip_concurrency_synced(self):
        from types import SimpleNamespace

        from gcm.ui.settings_panel import SettingsPanel
        engine = SimpleNamespace(concurrency=8,
                                 set_concurrency=mock.MagicMock())
        engine.set_concurrency.side_effect = lambda n: setattr(engine, "concurrency", n)
        owner = SimpleNamespace(
            settings=SimpleNamespace(concurrency=8),
            settings_store=mock.MagicMock(),
            engine=engine,
            thread_lbl=mock.MagicMock(),
            status_strip=mock.MagicMock(),
        )
        fake_self = SimpleNamespace(owner=owner)
        SettingsPanel._save_concurrency(fake_self, 16)
        owner.status_strip.set_concurrency.assert_called_once_with(16)

    def test_retry_batch_ends_bulk(self):
        from types import SimpleNamespace

        from gcm.models import RepoSpec
        from gcm.ui.retry_batch import on_retry_batch_started
        panel = mock.MagicMock()
        owner = mock.MagicMock()
        owner.engine = SimpleNamespace(specs=[
            RepoSpec("a", "b", url_https="u", folder_name="a__b"),
            RepoSpec("c", "d", url_https="u", folder_name="c__d")])
        owner.progress_panel = panel
        owner.batch_conclusion = None
        on_retry_batch_started(owner, 2)
        panel.begin_bulk.assert_called_once()
        panel.end_bulk.assert_called_once()
        self.assertEqual(panel.begin_bulk.call_count, panel.end_bulk.call_count,
                         "begin_bulk 必须成对 end_bulk（否则排序/过滤永久关闭）")


class TestMcpRobustness(unittest.TestCase):
    """MCP：非对象 JSON 帧不得打断通道；空数据目录 export 报可预期错误。"""

    def _run(self, data_dir: Path, reqs: list[dict]) -> list[dict]:
        import io

        from gcm.mcp_server import run_stdio
        buf = io.StringIO()
        lines = [json.dumps(r) for r in reqs]
        payload = "\n".join(lines) + "\n"
        with mock.patch("sys.stdin", io.StringIO(payload)), \
             mock.patch("sys.stdout", buf), \
             mock.patch("sys.stderr", io.StringIO()):
            rc = run_stdio(data_dir, allow_export=True)
        self.assertEqual(rc, 0)
        return [json.loads(x) for x in buf.getvalue().splitlines() if x.strip()]

    def test_non_object_frame_does_not_kill_channel(self):
        import io

        from gcm.mcp_server import run_stdio
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_mcpf_"))
        payload = "[]\n" + json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18"}}) + "\n"
        buf = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(payload)), \
             mock.patch("sys.stdout", buf), \
             mock.patch("sys.stderr", io.StringIO()):
            rc = run_stdio(tmp, allow_export=False)
        self.assertEqual(rc, 0, "数组帧曾让进程 AttributeError 退出")
        out = [json.loads(x) for x in buf.getvalue().splitlines() if x.strip()]
        self.assertEqual(out[0]["id"], 1, "后续合法帧必须照常响应")

    def test_non_dict_params_does_not_kill_channel(self):
        import io

        from gcm.mcp_server import run_stdio
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_mcpp_"))
        payload = json.dumps(
            {"jsonrpc": "2.0", "id": 7, "method": "initialize",
             "params": []}) + "\n" + json.dumps(
            {"jsonrpc": "2.0", "id": 8, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18"}}) + "\n"
        buf = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(payload)), \
             mock.patch("sys.stdout", buf), \
             mock.patch("sys.stderr", io.StringIO()):
            rc = run_stdio(tmp, allow_export=False)
        self.assertEqual(rc, 0, "params 非 dict 曾让 (params or {{}}).get AttributeError")
        out = [json.loads(x) for x in buf.getvalue().splitlines() if x.strip()]
        self.assertEqual(out[0]["id"], 8, "坏帧被忽略，后续合法帧照常响应")

    def test_export_report_empty_dir_friendly_result(self):
        tmp = Path(tempfile.mkdtemp(prefix="gcm_rev24_mcpe_"))
        out = self._run(tmp, [
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
             "params": {"name": "export_report", "arguments": {"format": "csv"}}},
        ])
        self.assertNotIn("error", out[0],
                         "空态应返回可预期的空报表，而不是工具级错误")
        self.assertIn("暂无数据", out[0]["result"]["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
