# -*- coding: utf-8 -*-
"""核心逻辑单元测试（纯 Python，无需 Qt 显示）。"""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gcm.app.url_lib import parse_repo_url, parse_urls, is_github_url, host_of, normalize_url, sanitize_name
from gcm.db.repo_db import Database, load_progress, save_progress, mark_finished
from gcm.db.settings import SettingsStore
from gcm.git.service import (GitService, _detect_conflict, _is_dirty, _is_networkish_error,
                             _classify_failure, _divergence_info, _kill_tree,
                             _retry_delays, run_git_ui, StreamChunk)
from gcm.models import RepoSpec, SyncAction, SyncResult, SyncStatus


def _git(cwd, *args, check=True):
    r = subprocess.run(["git", "-C", str(cwd), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr}")
    return r


def _init_remote(tmp: Path) -> Path:
    remote = tmp / "remote.git"
    work = tmp / "work"
    os.makedirs(tmp, exist_ok=True)
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
    os.makedirs(work)
    _git(work, "init")
    _git(work, "config", "user.email", "t@t.com")
    _git(work, "config", "user.name", "t")
    (work / "a.txt").write_text("v1", encoding="utf-8")
    _git(work, "add", ".")
    _git(work, "commit", "-m", "v1")
    _git(work, "branch", "-M", "main")
    _git(work, "remote", "add", "origin", str(remote))
    _git(work, "push", "-u", "origin", "main")
    # 设置裸仓库 HEAD
    subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"],
                   cwd=remote, check=True, capture_output=True)
    return remote


class TestUrlLib(unittest.TestCase):
    def test_https(self):
        s = parse_repo_url("https://github.com/vercel-labs/skills")
        self.assertEqual((s.owner, s.repo), ("vercel-labs", "skills"))
        self.assertEqual(s.folder_name, "vercel-labs__skills")

    def test_ssh(self):
        s = parse_repo_url("git@github.com:microsoft/azure-skills.git")
        self.assertEqual((s.owner, s.repo), ("microsoft", "azure-skills"))

    def test_short(self):
        s = parse_repo_url("openmeterio/openmeter")
        self.assertEqual((s.owner, s.repo), ("openmeterio", "openmeter"))

    def test_trailing_path(self):
        s = parse_repo_url("https://github.com/Arize-ai/phoenix/tree/main/docs")
        self.assertEqual((s.owner, s.repo), ("Arize-ai", "phoenix"))

    def test_invalid(self):
        self.assertIsNone(parse_repo_url("not a url"))
        self.assertIsNone(parse_repo_url(""))
        self.assertIsNone(parse_repo_url("https://gitlab.com/foo/bar") if not is_github_url("https://gitlab.com/foo/bar") else None)

    def test_host(self):
        self.assertEqual(host_of("https://gitlab.com/a/b"), "gitlab.com")
        self.assertEqual(host_of("git@github.com:x/y.git"), "github.com")

    def test_sanitize(self):
        self.assertEqual(sanitize_name("a/b:c*?"), "a_b_c__")


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = Database(self.tmp / "t.db")

    def tearDown(self):
        self.db.close()

    def test_upsert_and_history(self):
        spec = RepoSpec("lza6", "Git-clone-Max", "https://github.com/lza6/Git-clone-Max.git",
                        folder_name="lza6__Git-clone-Max")
        rid = self.db.upsert_repo(spec, str(self.tmp / "lza6__Git-clone-Max"))
        self.assertEqual(self.db.count(), 1)
        self.db.add_sync_history(rid, SyncStatus.SUCCESS, SyncAction.CLONED, "ok")
        h = self.db.history(rid, 5)
        self.assertEqual(h[0]["status"], "success")
        # 重复 upsert 不新增行
        rid2 = self.db.upsert_repo(spec, str(self.tmp / "lza6__Git-clone-Max"),
                                   head_sha="abc")
        self.assertEqual(self.db.count(), 1)
        self.assertEqual(rid, rid2)
        self.assertEqual(self.db.get_repo("lza6", "Git-clone-Max")["head_sha"], "abc")

    def test_delete(self):
        spec = RepoSpec("a", "b", "https://github.com/a/b.git", folder_name="a__b")
        rid = self.db.upsert_repo(spec, "x")
        self.db.delete_repo(rid)
        self.assertEqual(self.db.count(), 0)


class TestProgress(unittest.TestCase):
    def test_mark_and_load(self):
        tmp = Path(tempfile.mkdtemp())
        pp = tmp / "p.json"
        save_progress(pp, {"finished": [], "in_progress": {}})
        mark_finished(pp, RepoSpec("o", "r", "u", folder_name="o__r"),
                      {"status": "success"})
        data = load_progress(pp)
        self.assertEqual(data["finished"][0]["key"], "o/r")


class TestGitService(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.remote = _init_remote(self.tmp)

    def _spec(self, owner="lza6", repo="Git-clone-Max", url=None, folder=None):
        return RepoSpec(owner, repo, url or str(self.remote),
                        folder_name=folder or f"{owner}__{repo}")

    def test_full_cycle(self):
        svc = GitService(self.tmp)
        spec = self._spec()
        r1 = svc.sync(spec)
        self.assertEqual(r1.action.value, "cloned")
        self.assertTrue((self.tmp / "lza6__Git-clone-Max" / "a.txt").exists())

        # 远端 v2
        work = self.tmp / "work"
        (work / "a.txt").write_text("v2", encoding="utf-8")
        _git(work, "commit", "-am", "v2")
        _git(work, "push")
        r2 = svc.sync(spec)
        self.assertEqual(r2.action.value, "updated")
        self.assertEqual(r2.commits, 1)
        self.assertEqual((self.tmp / spec.folder_name / "a.txt").read_text(encoding="utf-8"), "v2")

        r3 = svc.sync(spec)
        self.assertEqual(r3.action.value, "fetched")

    def test_conflict_preserved(self):
        svc = GitService(self.tmp)
        spec = self._spec()
        svc.sync(spec)
        clone = self.tmp / spec.folder_name
        (clone / "a.txt").write_text("local", encoding="utf-8")
        _git(clone, "add", "-A")
        _git(clone, "commit", "-m", "local change")
        work = self.tmp / "work"
        (work / "a.txt").write_text("remote-v3", encoding="utf-8")
        _git(work, "commit", "-am", "v3")
        _git(work, "push")
        r = svc.sync(spec)
        self.assertEqual(r.status.value, "conflict")
        self.assertEqual((clone / "a.txt").read_text(encoding="utf-8"), "local")

    def test_broken_dir_recloned(self):
        svc = GitService(self.tmp)
        d = self.tmp / "broken__repo"
        d.mkdir()
        (d / "x").write_text("x", encoding="utf-8")
        spec = RepoSpec("broken", "repo", str(self.remote), folder_name="broken__repo")
        r = svc.sync(spec)
        self.assertEqual(r.action.value, "cloned")

    def test_empty_remote_reports_empty(self):
        """空裸仓库 clone 后应标记 EMPTY 而非 CLONED。"""
        empty = self.tmp / "empty.git"
        subprocess.run(["git", "init", "--bare", str(empty)], check=True, capture_output=True)
        subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"],
                       cwd=empty, check=True, capture_output=True)
        svc = GitService(self.tmp / "empty_root")
        spec = RepoSpec("o", "empty", str(empty), folder_name="o__empty")
        r = svc.sync(spec)
        self.assertEqual(r.status.value, "success")
        self.assertEqual(r.action.value, "empty")
        self.assertEqual(r.head_sha, "")

    def test_proxy_env_injected(self):
        svc = GitService(self.tmp, proxy="http://127.0.0.1:9999")
        env = svc._env()
        self.assertEqual(env.get("http_proxy"), "http://127.0.0.1:9999")
        self.assertEqual(env.get("https_proxy"), "http://127.0.0.1:9999")

    def test_no_proxy_no_env_override(self):
        svc = GitService(self.tmp, proxy="")
        self.assertIsNone(svc._env())
        # 未设代理时不应注入任何代理变量
        os.environ.pop("http_proxy", None)
        os.environ.pop("https_proxy", None)
        self.assertIsNone(svc._env())


class TestSettings(unittest.TestCase):
    def test_roundtrip(self):
        d = Path(tempfile.mkdtemp())
        st = SettingsStore(d / "settings.json")
        s = st.load()
        self.assertEqual(s.concurrency, 8)
        s.concurrency = 4
        s.proxy = "http://127.0.0.1:7890"
        st.save(s)
        s2 = st.load()
        self.assertEqual(s2.concurrency, 4)
        self.assertEqual(s2.proxy, "http://127.0.0.1:7890")

    def test_corrupt_falls_back(self):
        d = Path(tempfile.mkdtemp())
        p = d / "settings.json"
        p.write_text("{ not json !!", encoding="utf-8")
        st = SettingsStore(p)
        s = st.load()
        self.assertEqual(s.concurrency, 8)  # 损坏兜底为默认值，不崩

    def test_type_coercion(self):
        d = Path(tempfile.mkdtemp())
        p = d / "settings.json"
        p.write_text('{"concurrency": "6", "auto_clear": 1}', encoding="utf-8")
        st = SettingsStore(p)
        s = st.load()
        self.assertEqual(s.concurrency, 6)
        self.assertIs(s.auto_clear, True)


class TestRetryHelpers(unittest.TestCase):
    def test_networkish_classifier(self):
        self.assertTrue(_is_networkish_error("fatal: unable to access ... Failed to connect"))
        self.assertTrue(_is_networkish_error("early EOF"))
        self.assertTrue(_is_networkish_error("RPC failed; curl 56"))
        self.assertTrue(_is_networkish_error("The remote end hung up unexpectedly"))
        self.assertFalse(_is_networkish_error("remote: Repository not found."))
        self.assertFalse(_is_networkish_error("fatal: Authentication failed for"))
        self.assertFalse(_is_networkish_error("Could not read from remote repository."))
        self.assertFalse(_is_networkish_error("does not appear to be a git repository"))

    def test_retry_delays(self):
        self.assertEqual(_retry_delays(2), (1.0, 3.0))
        self.assertEqual(_retry_delays(0), ())
        self.assertEqual(_retry_delays(5), (1.0, 3.0, 8.0))

    def test_kill_tree_noop(self):
        # 无进程对象（None）→ 必须静默返回，不得抛异常、不得调用 taskkill
        with mock.patch.object(subprocess, "run") as srun:
            _kill_tree(None)
            srun.assert_not_called()
        # 已退出的进程对象 → 同样直接返回（poll() 非 None）
        proc = mock.Mock()
        proc.poll.return_value = 0
        proc.pid = 1234
        with mock.patch.object(subprocess, "run") as srun:
            _kill_tree(proc)
            srun.assert_not_called()
        proc.kill.assert_not_called()

    def test_kill_tree_terminates(self):
        """真实拉起一个 sleep 进程，_kill_tree 应能终止其整树。"""
        import sys as _sys
        proc = None
        try:
            # 用 sys.executable 确保能拉起（PATH 里无 python）
            proc = subprocess.Popen(
                [_sys.executable, "-c", "import time; time.sleep(30)"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                cwd=str(self.tmp) if hasattr(self, "tmp") else tempfile.gettempdir())
            # 刚启动，进程应仍在运行（poll()==None）
            self.assertIsNone(proc.poll(), "进程应仍在运行")
            _kill_tree(proc)
            try:
                proc.wait(timeout=15)
            except Exception:
                pass
            self.assertIsNotNone(proc.poll(), "_kill_tree 后进程应已结束")
        finally:
            # 兜底：确保进程对象被 wait 回收 + stdout 关闭，避免 ResourceWarning
            if proc is not None:
                if proc.poll() is None:
                    try:
                        _kill_tree(proc)
                        proc.wait(timeout=10)
                    except Exception:
                        pass
                try:
                    proc.stdout.close()
                except Exception:
                    pass

    def test_run_git_ui_timeout_returns_nonzero(self):
        """超时应返回非 0 退出码且不残留进程。"""
        import sys as _sys
        import time as _t
        lines = []
        # 超时后读线程内 _kill_tree 已终止进程树；此处在 finally 再兜底回收防 ResourceWarning
        try:
            rc, prog = run_git_ui(
                [_sys.executable, "-c", "import time; time.sleep(30)"],
                cwd=str(self.tmp) if hasattr(self, "tmp") else tempfile.gettempdir(),
                on_line=lambda c: lines.append(c.text),
                timeout=0.5,
            )
            self.assertNotEqual(rc, 0, "超时后退出码应为非 0")
        except Exception:
            raise

    def test_run_git_ui_success_no_extra_launch(self):
        """成功路径只启动一次子进程（防止 retry>0 时重复 clone）。"""
        import sys as _sys
        work = Path(tempfile.mkdtemp())
        script = (
            "import sys, os\n"
            "p=r'%s'\n" % str(work)
            + "f=os.path.join(p,'launch_count.txt')\n"
            "try:\n"
            "  n=int(open(f).read())\n"
            "except Exception:\n"
            "  n=0\n"
            "open(f,'w').write(str(n+1))\n"
            "sys.exit(0)\n"
        )
        lines = []
        rc, _ = run_git_ui(
            [_sys.executable, "-c", script], cwd=str(work),
            on_line=lambda c: lines.append(c.text), retries=2, backoff=(0.01, 0.01),
        )
        self.assertEqual(rc, 0)
        count = int((work / "launch_count.txt").read_text(encoding="utf-8"))
        self.assertEqual(count, 1, f"成功路径应只启动一次子进程，实际 {count} 次")

    def test_run_git_ui_network_retry_succeeds(self):
        """网络类错误在配置重试后成功：构造前 2 次失败的假命令。"""
        import sys as _sys
        script = (
            "import sys,os,time\n"
            "p=r'%s'\n" % (str(self.tmp) if hasattr(self, "tmp") else tempfile.gettempdir())
            + "f=os.path.join(p,'attempt.txt')\n"
            "try:\n"
            "  n=int(open(f).read())\n"
            "except Exception:\n"
            "  n=0\n"
            "open(f,'w').write(str(n+1))\n"
            "if n<2:\n"
            "  sys.stderr.write('fatal: unable to access xxxxx Failed to connect')\n"
            "  sys.exit(1)\n"
            "sys.exit(0)\n"
        )
        # 前两次失败被判定为网络错误 → 重试 → 第三次成功
        lines = []
        rc, _ = run_git_ui(
            [_sys.executable, "-c", script], cwd=tempfile.gettempdir(),
            on_line=lambda c: lines.append(c.text), retries=2, backoff=(0.01, 0.01),
        )
        self.assertEqual(rc, 0, f"重试后应成功，实际 rc={rc}，日志={lines}")

    def test_run_git_ui_repo_error_no_retry(self):
        """仓库类错误（404/认证）不重试，立即失败。"""
        import sys as _sys
        script = (
            "import sys\n"
            "sys.stderr.write('remote: Repository not found.\\n')\n"
            "sys.exit(1)\n"
        )
        lines = []
        rc, _ = run_git_ui(
            [_sys.executable, "-c", script], cwd=tempfile.gettempdir(),
            on_line=lambda c: lines.append(c.text), retries=2, backoff=(0.01, 0.01),
        )
        self.assertEqual(rc, 1)
        self.assertFalse(any("自动重试" in l for l in lines), "仓库类错误不应重试")


class TestRepositoryBudget(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_run_git_ui_absolute_deadline_caps_command_timeout(self):
        """仓库截止时间必须同时限制单条命令，不能让它先跑满 timeout。"""
        lines = []
        started = time.monotonic()
        rc, _ = run_git_ui(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            str(self.tmp),
            lambda c: lines.append(c.text),
            timeout=10,
            budget_deadline=time.monotonic() + 0.5,
        )
        elapsed = time.monotonic() - started
        self.assertNotEqual(rc, 0)
        self.assertLess(elapsed, 3.0, f"仓库 deadline 未限制命令耗时：{elapsed:.2f}s")
        self.assertTrue(any("时间预算" in line for line in lines), lines)

    def test_clone_fallback_reuses_repository_deadline(self):
        """镜像/源站/treeless/depth1 必须共享同一个绝对 deadline。"""
        svc = GitService(self.tmp, time_budget=30)
        spec = RepoSpec("acme", "repo", "https://github.com/acme/repo.git",
                        folder_name="acme__repo")
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        deadline = time.monotonic() + 30
        seen = []

        def fake_run(cmd, cwd, on_line, **kwargs):
            seen.append(kwargs.get("budget_deadline"))
            if len(seen) == 1:
                on_line(StreamChunk(
                    index=0, text="fatal: unable to access x: Failed to connect",
                    level="warn"))
                return 1, ""
            if len(seen) == 2:
                return 1, ""
            return 0, ""

        with mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run), \
                mock.patch.object(svc, "_head_sha", return_value="abc"):
            got = svc._clone(spec, res, budget_deadline=deadline)

        self.assertEqual(got.action.value, "cloned")
        self.assertGreaterEqual(len(seen), 3)
        self.assertEqual(seen, [deadline] * len(seen), "clone 降级链重置了仓库 deadline")

    def test_empty_repo_update_fetch_and_merge_share_deadline(self):
        """空仓库更新路径的 fetch 与 merge 也必须共享同一个 deadline。"""
        svc = GitService(self.tmp, time_budget=30)
        spec = RepoSpec("acme", "repo", "https://github.com/acme/repo.git",
                        folder_name="acme__repo")
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        deadline = time.monotonic() + 30
        seen = []

        def fake_run(cmd, cwd, on_line, **kwargs):
            seen.append(kwargs.get("budget_deadline"))
            return 0, ""

        with mock.patch.object(svc, "_canonicalize_mirror_origin"), \
                mock.patch.object(svc, "_head_sha", side_effect=["", "abc"]), \
                mock.patch.object(svc, "_local_branch", return_value="main"), \
                mock.patch.object(svc, "_remote_head", return_value="abc"), \
                mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run):
            got = svc._update(spec, res, budget_deadline=deadline)

        self.assertEqual(got.action.value, "updated")
        self.assertEqual(seen, [deadline, deadline], "空仓 update 未复用仓库 deadline")

    def test_exhausted_precheck_reports_budget_not_network_failure(self):
        """预检被仓库 deadline 截断时，不得误报成远端网络不可达。"""
        svc = GitService(self.tmp, time_budget=1, precheck_remote=True)
        spec = RepoSpec("acme", "repo", "https://github.com/acme/repo.git",
                        folder_name="acme__repo")
        got = svc._sync_inner(spec, budget_deadline=time.monotonic() - 1)

        self.assertEqual(got.status.value, "failed")
        self.assertEqual(got.message, "单仓时间预算已用尽")
        self.assertNotIn("远端不可达", got.message)

    def test_budget_exhausted_during_mirror_probe_is_not_source_failure(self):
        """预检失败后探测镜像耗尽预算，也必须报预算而不是“镜像不可用”。"""
        svc = GitService(self.tmp, time_budget=1, precheck_remote=True)
        spec = RepoSpec("acme", "repo", "https://github.com/acme/repo.git",
                        folder_name="acme__repo")
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        svc._precheck_failed = True

        got = svc._clone(spec, res, budget_deadline=time.monotonic() - 1)

        self.assertEqual(got.status.value, "failed")
        self.assertEqual(got.message, "单仓时间预算已用尽")
        self.assertNotIn("镜像不可用", got.message)

    def test_budget_failure_classification_accepts_english_output(self):
        """英文界面下工作线程的预算告警也必须进入同一错误分类。"""
        with mock.patch("gcm.git.service.tr", side_effect=lambda s: s):
            message, detail = _classify_failure(
                "Time budget exhausted; no more retries")

        self.assertIn("时间预算", message)
        self.assertIn("时间预算", detail)

    def test_budget_clipped_mirror_probe_does_not_poison_health(self):
        """预算把探测超时裁短且失败时，不得把仍可用的镜像前缀记黑 120 秒。"""
        from gcm.app import mirror_probe
        mirror_probe.reset_cache_for_tests()
        svc = GitService(self.tmp, time_budget=30,
                         mirror_prefix={"github.com": ["https://m"]},
                         mirror_use_presets=False)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        svc._global_git_auth_configured = lambda: False
        seen = []
        deadline = time.monotonic() + 0.5

        def fake_probe(url, timeout, cancelled=None, env=None):
            seen.append(timeout)
            return False, 10, "timeout"

        with mock.patch("gcm.git.service.probe_git_url", side_effect=fake_probe):
            got = svc._resolve_clone_url("https://github.com/a/b.git",
                                         budget_deadline=deadline)
        self.assertEqual(got, "https://github.com/a/b.git")
        self.assertTrue(seen and seen[0] <= 0.5, f"探测超时没有被预算裁剪：{seen}")
        self.assertIsNone(mirror_probe.probe_state("https://m"),
                          "预算裁剪导致的探测失败污染了镜像健康表")


    def _spec(self):
        return RepoSpec("acme", "repo", "https://github.com/acme/repo.git",
                        folder_name="acme__repo")

    def test_empty_repo_fetch_failure_is_not_reported_as_empty_success(self):
        svc = GitService(self.tmp, time_budget=30)
        spec = self._spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        calls = []

        def fake_run(cmd, cwd, on_line, **kwargs):
            calls.append(list(cmd))
            return 1, ""

        with (
            mock.patch.object(svc, "_canonicalize_mirror_origin"),
            mock.patch.object(svc, "_head_sha", return_value=""),
            mock.patch.object(svc, "_local_branch", return_value="main"),
            mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run),
        ):
            got = svc._update(spec, res, budget_deadline=time.monotonic() + 30)

        self.assertEqual(got.status.value, "failed")
        self.assertEqual(got.action.value, "failed")
        self.assertIn("fetch", got.message)
        self.assertEqual(len(calls), 1, "fetch 失败后不应继续尝试 merge")

    def test_empty_repo_merge_failure_is_not_reported_as_empty_success(self):
        svc = GitService(self.tmp, time_budget=30)
        spec = self._spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        results = iter([(0, ""), (1, "")])

        with (
            mock.patch.object(svc, "_canonicalize_mirror_origin"),
            mock.patch.object(svc, "_head_sha", side_effect=["", ""]),
            mock.patch.object(svc, "_local_branch", return_value="main"),
            mock.patch.object(svc, "_remote_head", return_value="abc"),
            mock.patch("gcm.git.service.run_git_ui",
                       side_effect=lambda *a, **kw: next(results)),
        ):
            got = svc._update(spec, res, budget_deadline=time.monotonic() + 30)

        self.assertEqual(got.status.value, "failed")
        self.assertEqual(got.action.value, "failed")
        self.assertIn("检出", got.message)

    def test_empty_repo_fetch_budget_exhaustion_reports_budget(self):
        svc = GitService(self.tmp, time_budget=30)
        spec = self._spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        deadline = time.monotonic() + 30
        seen = []

        def fake_run(cmd, cwd, on_line, **kw):
            seen.append(list(cmd))
            return -1, ""

        with (
            mock.patch.object(svc, "_canonicalize_mirror_origin"),
            mock.patch.object(svc, "_head_sha", return_value=""),
            mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run),
            mock.patch("gcm.git.service.time.monotonic", return_value=deadline + 1),
        ):
            got = svc._update(spec, res, budget_deadline=deadline)

        self.assertEqual(got.status.value, "failed")
        self.assertEqual(got.message, "单仓时间预算已用尽")
        self.assertTrue(seen, "应实际尝试过 fetch 再判定预算耗尽")

    def test_empty_repo_merge_budget_exhaustion_reports_budget(self):
        svc = GitService(self.tmp, time_budget=30)
        spec = self._spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        results = iter([(0, ""), (-1, "")])
        deadline = time.monotonic() + 30
        seen = []

        def fake_run(cmd, cwd, on_line, **kw):
            seen.append(list(cmd))
            return next(results)

        with (
            mock.patch.object(svc, "_canonicalize_mirror_origin"),
            mock.patch.object(svc, "_head_sha", side_effect=["", ""]),
            mock.patch.object(svc, "_local_branch", return_value="main"),
            mock.patch.object(svc, "_remote_head", return_value="abc"),
            mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run),
            mock.patch("gcm.git.service.time.monotonic", return_value=deadline + 1),
        ):
            got = svc._update(spec, res, budget_deadline=deadline)

        self.assertEqual(got.status.value, "failed")
        self.assertEqual(got.message, "单仓时间预算已用尽")
        self.assertGreaterEqual(len(seen), 2, "应实际尝试过 fetch 与 merge 再判定预算耗尽")

    def test_update_fetch_budget_exhaustion_reports_budget(self):
        svc = GitService(self.tmp, time_budget=30, mirror_fallback=False)
        spec = self._spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        deadline = time.monotonic() + 30
        seen = []

        def fake_run(cmd, cwd, on_line, **kw):
            seen.append(list(cmd))
            return -1, ""

        with (
            mock.patch.object(svc, "_canonicalize_mirror_origin"),
            mock.patch.object(svc, "_head_sha", return_value="abc"),
            mock.patch.object(svc, "_local_branch", return_value="main"),
            mock.patch.object(svc, "_is_shallow_repo", return_value=False),
            mock.patch.object(svc, "_mirror_fetch_url", return_value=""),
            mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run),
            mock.patch("gcm.git.service.time.monotonic", return_value=deadline + 1),
        ):
            got = svc._update(spec, res, budget_deadline=deadline)

        self.assertEqual(got.status.value, "failed")
        self.assertEqual(got.message, "单仓时间预算已用尽")
        self.assertTrue(seen, "应实际尝试过 fetch 再判定预算耗尽")

    def test_bare_mirror_fetch_budget_exhaustion_reports_budget(self):
        svc = GitService(self.tmp, time_budget=30, mirror_fallback=False)
        spec = self._spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        deadline = time.monotonic() + 30
        seen = []

        def fake_run(cmd, cwd, on_line, **kw):
            seen.append(list(cmd))
            return -1, ""

        with (
            mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run),
            mock.patch("gcm.git.service.time.monotonic", return_value=deadline + 1),
        ):
            got = svc._update_bare_mirror(
                spec, self.tmp, ["git", "fetch", "origin"], res,
                budget_deadline=deadline)

        self.assertEqual(got.status.value, "failed")
        self.assertEqual(got.message, "单仓时间预算已用尽")
        self.assertTrue(seen, "应实际尝试过 bare fetch 再判定预算耗尽")

    def test_merge_budget_exhaustion_does_not_start_rebase(self):
        svc = GitService(self.tmp)
        spec = self._spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        seen = []
        deadline = time.monotonic() + 30

        def fake_run(cmd, cwd, on_line, **kwargs):
            seen.append(list(cmd))
            return -1, ""

        with (
            mock.patch.object(svc, "_resolve_remote_ref", return_value="origin/main"),
            mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run),
            mock.patch("gcm.git.service.time.monotonic", return_value=deadline + 1),
        ):
            got = svc._merge_remote(
                spec, self.tmp, 1, res, budget_deadline=deadline)

        self.assertIsNotNone(got)
        self.assertEqual(got.message, "单仓时间预算已用尽")
        self.assertEqual(len(seen), 1, "预算耗尽后不应继续执行 rebase")

    def test_unknown_commit_count_merge_failure_is_not_success(self):
        svc = GitService(self.tmp)
        spec = self._spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)

        with (
            mock.patch.object(svc, "_resolve_remote_ref", return_value="origin/main"),
            mock.patch("gcm.git.service.run_git_ui", return_value=(1, "")),
        ):
            got = svc._merge_remote(spec, self.tmp, -1, res)

        self.assertIsNotNone(got)
        self.assertEqual(got.status.value, "failed")
        self.assertEqual(got.action.value, "failed")

    def test_unknown_commit_count_merge_budget_exhaustion_reports_budget(self):
        svc = GitService(self.tmp)
        spec = self._spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        deadline = time.monotonic() + 30

        with (
            mock.patch.object(svc, "_resolve_remote_ref", return_value="origin/main"),
            mock.patch("gcm.git.service.run_git_ui", return_value=(-1, "")),
            mock.patch("gcm.git.service.time.monotonic", return_value=deadline + 1),
        ):
            got = svc._merge_remote(
                spec, self.tmp, -1, res, budget_deadline=deadline)

        self.assertIsNotNone(got)
        self.assertEqual(got.message, "单仓时间预算已用尽")


class TestGitStateRecovery(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.remote = _init_remote(self.tmp)

    def test_bare_mirror_second_sync_updates_head(self):
        """bare mirror 没有 .git 子目录，也必须进入 update 并刷新 head_sha。"""
        svc = GitService(self.tmp / "mirrors", mirror=True)
        spec = RepoSpec("acme", "mirror", str(self.remote), folder_name="acme__mirror")
        first = svc.sync(spec)
        self.assertEqual(first.status.value, "success", first.message)
        self.assertTrue(first.head_sha)

        work = self.tmp / "work"
        (work / "b.txt").write_text("v2", encoding="utf-8")
        _git(work, "add", ".")
        _git(work, "commit", "-m", "v2")
        _git(work, "push", "origin", "main")
        expected = _git(work, "rev-parse", "HEAD").stdout.strip()

        second = svc.sync(spec)
        self.assertEqual(second.status.value, "success", second.message)
        self.assertEqual(second.head_sha, expected)

    def test_incomplete_git_dir_is_replaced_by_real_clone(self):
        """平台失败留下的半成品 .git 不能在下次同步伪装成空仓库。"""
        svc = GitService(self.tmp / "clones")
        spec = RepoSpec("acme", "repo", str(self.remote), folder_name="acme__repo")
        partial = self.tmp / "clones" / spec.folder_name / ".git" / "objects"
        partial.mkdir(parents=True)

        res = svc.sync(spec)
        self.assertEqual(res.status.value, "success", res.message)
        self.assertEqual(res.action.value, "cloned")
        self.assertTrue((Path(res.path) / "a.txt").exists())

    def test_parent_repository_nested_directory_is_not_a_repository(self):
        """父仓库普通子目录不能被当成独立仓库并触发祖先仓库更新。"""
        svc = GitService(self.tmp / "clones")
        nested = self.tmp / "work" / "ordinary" / "nested"
        nested.mkdir(parents=True)

        self.assertEqual(svc._repository_state(self.tmp / "work"), "worktree")
        self.assertEqual(svc._repository_state(nested), "invalid")

    def test_merge_uses_origin_ref_when_upstream_missing(self):
        """导入仓库常只有 origin/main；合并不能依赖不存在的 @{upstream}。"""
        svc = GitService(self.tmp / "clones")
        spec = RepoSpec("acme", "repo", str(self.remote), folder_name="acme__repo")
        repo_dir = self.tmp / "external" / "repo"
        (repo_dir / ".git").mkdir(parents=True)
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        seen = []

        def fake_run(cmd, cwd, on_line, **kw):
            seen.append(list(cmd))
            return 0, ""

        with mock.patch.object(svc, "_local_branch", return_value="main"), \
                mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run):
            early = svc._merge_remote(spec, repo_dir, 1, res)

        self.assertIsNone(early)
        self.assertTrue(seen)
        self.assertEqual(seen[0][-1], "origin/main")

    def test_configured_upstream_is_used_for_head_count_and_merge(self):
        """真实分支配置了 upstream 时，更新必须合并它而非固定的 origin/main。"""
        root = self.tmp / "clones"
        svc = GitService(root)
        spec = RepoSpec("acme", "repo", str(self.remote), folder_name="acme__repo")
        first = svc.sync(spec)
        self.assertEqual(first.status.value, "success", first.message)
        repo_dir = Path(first.path)

        upstream = self.tmp / "upstream.git"
        subprocess.run(["git", "init", "--bare", str(upstream)],
                       check=True, capture_output=True)
        upstream_work = self.tmp / "upstream-work"
        subprocess.run(["git", "clone", str(self.remote), str(upstream_work)],
                       check=True, capture_output=True)
        _git(upstream_work, "config", "user.email", "t@t.com")
        _git(upstream_work, "config", "user.name", "t")
        (upstream_work / "upstream.txt").write_text("v2", encoding="utf-8")
        _git(upstream_work, "add", ".")
        _git(upstream_work, "commit", "-m", "upstream v2")
        _git(upstream_work, "push", str(upstream), "main")
        expected = _git(upstream_work, "rev-parse", "HEAD").stdout.strip()

        _git(repo_dir, "remote", "add", "upstream", str(upstream))
        _git(repo_dir, "config", "branch.main.remote", "upstream")
        _git(repo_dir, "config", "branch.main.merge", "refs/heads/main")
        remote_ref = svc._resolve_remote_ref(repo_dir)
        self.assertEqual(remote_ref, "upstream/main")

        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        got = svc._update(spec, res)
        self.assertEqual(got.status.value, "success", got.detail)
        self.assertEqual(got.action.value, "updated")
        self.assertEqual(got.head_sha, expected)
        self.assertEqual(got.remote_sha, expected)
        self.assertEqual((repo_dir / "upstream.txt").read_text(encoding="utf-8"), "v2")
        self.assertEqual(svc._remote_head(repo_dir), expected)
        self.assertEqual(svc._count_new_commits(repo_dir, remote_ref), 0)

    def test_probe_timeout_is_unknown_and_preserves_repo(self):
        """探测超时不是「仓库无效」：不得清理合法仓库里未推送的工作。"""
        svc = GitService(self.tmp / "clones")
        spec = RepoSpec("acme", "repo", str(self.remote), folder_name="acme__repo")
        first = svc.sync(spec)
        self.assertEqual(first.status.value, "success", first.message)
        repo_dir = Path(first.path)
        (repo_dir / "unpushed.txt").write_text("keep me", encoding="utf-8")

        with mock.patch.object(svc, "_git_out", return_value=(-1, "", "")):
            self.assertEqual(svc._repository_state(repo_dir), "unknown")
            res = svc._sync_inner(spec)

        self.assertEqual(res.status.value, "failed")
        self.assertIn("仓库状态", res.message)
        self.assertTrue((repo_dir / "unpushed.txt").exists(),
                        "unknown 状态触发了目录清理，合法仓库的未推送文件被删")
        self.assertTrue((repo_dir / ".git").exists())

    def test_safe_directory_refusal_is_unknown_not_invalid(self):
        """git safe.directory 拒绝执行（rc=128）时仓库本身可能完好，不能判 invalid。"""
        svc = GitService(self.tmp / "clones")
        d = self.tmp / "ext_repo"
        d.mkdir()
        err = "fatal: detected dubious ownership in repository at 'x'"
        with mock.patch.object(svc, "_git_out", return_value=(128, "", err)):
            self.assertEqual(svc._repository_state(d), "unknown")

    def test_bare_mirror_updates_without_mirror_setting(self):
        """设置里 mirror=False 也必须更新已有 bare 仓库（路由看真实形态，不看开关）。"""
        svc = GitService(self.tmp / "mirrors", mirror=True)
        spec = RepoSpec("acme", "mirror", str(self.remote), folder_name="acme__mirror")
        first = svc.sync(spec)
        self.assertEqual(first.status.value, "success", first.message)
        self.assertTrue(first.head_sha)

        work = self.tmp / "work"
        (work / "b.txt").write_text("v2", encoding="utf-8")
        _git(work, "add", ".")
        _git(work, "commit", "-m", "v2")
        _git(work, "push", "origin", "main")
        expected = _git(work, "rev-parse", "HEAD").stdout.strip()

        plain = GitService(self.tmp / "mirrors", mirror=False)
        second = plain.sync(spec)
        self.assertEqual(second.status.value, "success", second.message)
        self.assertEqual(second.head_sha, expected)

    def test_mirror_setting_updates_existing_worktree_for_real(self):
        """设置里 mirror=True 时，已有工作树必须真的更新（HEAD 前进 + 文件落盘）。"""
        svc = GitService(self.tmp / "clones", mirror=False)
        spec = RepoSpec("acme", "repo", str(self.remote), folder_name="acme__repo")
        first = svc.sync(spec)
        self.assertEqual(first.status.value, "success", first.message)
        repo_dir = Path(first.path)

        work = self.tmp / "work"
        (work / "b.txt").write_text("v2", encoding="utf-8")
        _git(work, "add", ".")
        _git(work, "commit", "-m", "v2")
        _git(work, "push", "origin", "main")
        expected = _git(work, "rev-parse", "HEAD").stdout.strip()

        mirror_svc = GitService(self.tmp / "clones", mirror=True)
        second = mirror_svc.sync(spec)
        self.assertEqual(second.status.value, "success", second.message)
        self.assertEqual(second.action.value, "updated", second.message)
        self.assertEqual(second.head_sha, expected)
        self.assertEqual((repo_dir / "b.txt").read_text(encoding="utf-8"), "v2")

    def test_empty_mirror_clone_reports_empty(self):
        """空裸仓的 rev-parse HEAD 会回显字面量 HEAD —— 必须判 EMPTY 而不是伪提交。"""
        empty = self.tmp / "empty.git"
        subprocess.run(["git", "init", "--bare", str(empty)],
                       check=True, capture_output=True)
        subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/main"],
                       cwd=empty, check=True, capture_output=True)
        svc = GitService(self.tmp / "mirrors", mirror=True)
        spec = RepoSpec("o", "empty", str(empty), folder_name="o__empty")
        got = svc.sync(spec)
        self.assertEqual(got.status.value, "success", got.message)
        self.assertEqual(got.action.value, "empty")
        self.assertEqual(got.head_sha, "")

    def test_unborn_branch_reads_configured_upstream(self):
        """unborn 分支没有 refs 可查 upstream，须按 branch.<name>.remote/merge 解析。"""
        svc = GitService(self.tmp / "clones")
        repo_dir = self.tmp / "unborn"
        repo_dir.mkdir()
        _git(repo_dir, "init", "-b", "main")
        _git(repo_dir, "config", "branch.main.remote", "upstream")
        _git(repo_dir, "config", "branch.main.merge", "refs/heads/main")
        self.assertEqual(svc._resolve_remote_ref(repo_dir), "upstream/main")

    def test_git_probe_error_with_user_files_is_unknown_and_keeps_repo(self):
        """已有 .git 且带用户文件时，git 报错不能被判 invalid 送去清理。"""
        svc = GitService(self.tmp / "clones")
        spec = RepoSpec("acme", "repo", str(self.remote), folder_name="acme__repo")
        first = svc.sync(spec)
        self.assertEqual(first.status.value, "success", first.message)
        repo_dir = Path(first.path)
        (repo_dir / "local_work.txt").write_text("keep me", encoding="utf-8")

        err = "fatal: unable to read tree (corrupt object)"
        with mock.patch.object(svc, "_git_out", return_value=(128, "", err)):
            self.assertEqual(svc._repository_state(repo_dir), "unknown")
            res = svc._sync_inner(spec)

        self.assertEqual(res.status.value, "failed")
        self.assertIn("仓库状态", res.message)
        self.assertTrue((repo_dir / "local_work.txt").exists())
        self.assertTrue((repo_dir / ".git").exists())

    def test_local_tracking_upstream_resolves_to_branch_name(self):
        """upstream 指向本地分支（remote="."）时返回分支短名，不是 "./main"。"""
        svc = GitService(self.tmp / "clones")
        spec = RepoSpec("acme", "repo", str(self.remote), folder_name="acme__repo")
        first = svc.sync(spec)
        self.assertEqual(first.status.value, "success", first.message)
        repo_dir = Path(first.path)
        _git(repo_dir, "branch", "base")
        _git(repo_dir, "config", "branch.main.remote", ".")
        _git(repo_dir, "config", "branch.main.merge", "refs/heads/base")
        self.assertEqual(svc._resolve_remote_ref(repo_dir, "main"), "base")

        unborn = self.tmp / "unborn_local"
        unborn.mkdir()
        _git(unborn, "init", "-b", "main")
        _git(unborn, "config", "branch.main.remote", ".")
        _git(unborn, "config", "branch.main.merge", "refs/heads/base")
        self.assertEqual(svc._resolve_remote_ref(unborn, "main"), "base")


class TestDivergence(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.remote = _init_remote(self.tmp)

    def test_ahead_behind(self):
        svc = GitService(self.tmp)
        spec = RepoSpec("d", "r", str(self.remote), folder_name="d__r")
        svc.sync(spec)
        clone = self.tmp / "d__r"
        _git(clone, "config", "user.email", "t@t.com")
        _git(clone, "config", "user.name", "t")
        # 干净：ahead=0, behind=0
        ahead, behind = _divergence_info(str(clone))
        self.assertEqual((ahead, behind), (0, 0))
        # 本地领先 1
        (clone / "b.txt").write_text("b", encoding="utf-8")
        _git(clone, "add", ".")
        _git(clone, "commit", "-m", "local")
        ahead, behind = _divergence_info(str(clone))
        self.assertEqual(ahead, 1)
        self.assertEqual(behind, 0)


class TestUrlLibBatch(unittest.TestCase):
    def test_parse_urls(self):
        specs, invalid = parse_urls(
            "https://github.com/a/b\nnot a url\n\nhttps://github.com/c/d.git\n  ")
        self.assertEqual([s.folder_name for s in specs], ["a__b", "c__d"])
        self.assertEqual(invalid, ["not a url"])

    def test_parse_urls_all_invalid(self):
        specs, invalid = parse_urls("x\n\n")
        self.assertEqual(specs, [])
        self.assertEqual(invalid, ["x"])


class TestCloneWorker(unittest.TestCase):
    """QRunnable worker 集成：真实 git 服务 + 真实 SQLite，验证 DB 写入与 progress 落盘。"""

    def test_success_writes_db_and_progress(self):
        tmp = Path(tempfile.mkdtemp())
        remote = _init_remote(tmp / "remote")
        svc = GitService(tmp / "root")
        db = Database(tmp / "t.db")
        pp = tmp / "progress.json"
        spec = RepoSpec("wk", "r", str(remote), folder_name="wk__r")
        from gcm.app.worker import CancelFlag, CloneWorker, TaskPayload
        w = CloneWorker(0, TaskPayload(spec=spec, flag=CancelFlag()), svc, db, str(pp))
        done = []
        w.signals.result.connect(lambda i, r: done.append((i, r)))
        w.setAutoDelete(False)
        w.run()
        self.assertEqual(len(done), 1)
        self.assertEqual(done[0][1].action.value, "cloned")
        self.assertEqual(db.count(), 1)
        rec = db.list_repos("github.com")[0]
        self.assertEqual(rec["folder_name"], "wk__r")
        data = load_progress(pp)
        self.assertEqual(data["finished"][0]["key"], "wk/r")
        db.close()

    def test_failure_writes_failed_history(self):
        tmp = Path(tempfile.mkdtemp())
        svc = GitService(tmp / "root")
        db = Database(tmp / "t.db")
        pp = tmp / "progress.json"
        # 远端不可达 → sync 抛异常 → worker 应标记 FAILED 并写 DB
        spec = RepoSpec("bad", "host", "file:///nonexistent_remote_xyz",
                        folder_name="bad__host")
        from gcm.app.worker import CancelFlag, CloneWorker, TaskPayload
        w = CloneWorker(0, TaskPayload(spec=spec, flag=CancelFlag()), svc, db, str(pp))
        done = []
        w.signals.result.connect(lambda i, r: done.append((i, r)))
        w.setAutoDelete(False)
        w.run()
        self.assertEqual(len(done), 1)
        self.assertEqual(done[0][1].status.value, "failed")
        self.assertGreaterEqual(db.count(), 1)
        hist = db.history(db.list_repos("github.com")[0]["id"], 5)
        self.assertEqual(hist[0]["status"], "failed")
        db.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
