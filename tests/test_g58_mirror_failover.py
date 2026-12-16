# -*- coding: utf-8 -*-
"""G58-2 镜像多备援：候选构造、凭据门禁、克隆回退、更新回退、测速排序。

设计要点（也是本文件的验收点）：
- 镜像只对 HTTPS 生效；SSH / 本地路径永不拼接。
- **有凭据时绝不用镜像**（第三方镜像能看到 Authorization 头）。
- 源站永远是最后候选：镜像全挂也必须能继续克隆。
- 克隆前用 `git ls-remote` 短超时探测，避免镜像没有该仓库时卡满 600s。
- 更新失败时可在镜像/源站之间切换，成功则把 origin 留在可用地址。
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gcm.app import mirror_probe, mirrors  # noqa: E402
from gcm.models import RepoSpec, SyncResult, SyncStatus  # noqa: E402


def _spec(url: str = "https://github.com/a/b.git") -> RepoSpec:
    return RepoSpec(owner="a", repo="b", url_https=url, folder_name="a__b")


class TestNormalize(unittest.TestCase):
    def test_prefix_list_accepts_str_list_and_text(self):
        self.assertEqual(mirrors.normalize_prefix_list("https://a/"),
                         ("https://a",))
        self.assertEqual(mirrors.normalize_prefix_list(
            ["https://a", "https://b/", "https://a"]),
            ("https://a", "https://b"))
        self.assertEqual(mirrors.normalize_prefix_list(
            "https://a, https://b，https://c"),
            ("https://a", "https://b", "https://c"))

    def test_mapping_normalizes_hosts(self):
        got = mirrors.normalize_mirror_prefix({
            "GitHub.com": "https://a", "www.gitlab.com": ["https://b", "https://c"]})
        self.assertEqual(got["github.com"], ("https://a",))
        self.assertEqual(got["gitlab.com"], ("https://b", "https://c"))

    def test_user_prefixes_are_the_only_source(self):
        """v9.12.1：内置预设已永久清空 —— 候选**只**来自用户配置，且不重复。"""
        got = mirrors.mirror_prefixes_for("github.com", {"github.com": ["https://u"]})
        self.assertEqual(got, ("https://u",),
                         "github.com 的候选必须只有用户填的那一个（不再混入第三方镜像）")
        self.assertEqual(got, tuple(dict.fromkeys(got)), "候选不应重复")

    def test_no_builtin_presets_at_all(self):
        """内置镜像列表必须为空 —— 这是 v9.12.1 的硬约定（实测比直连慢 8 倍）。

        这条断言是**故意钉死**的：任何时候只要有人把预设填回去，它就红。
        """
        from gcm.app.mirrors import DEFAULT_GITHUB_MIRRORS
        self.assertEqual(DEFAULT_GITHUB_MIRRORS, (), "内置国内镜像必须保持为空")
        for flag in (True, False):
            with self.subTest(use_presets=flag):
                self.assertEqual(
                    mirrors.mirror_prefixes_for("github.com", {}, use_presets=flag), (),
                    "没有用户配置时，候选必须为空（= 直连源站，零探测开销）")
                self.assertEqual(
                    mirrors.mirror_prefixes_for("gitlab.com", {}, use_presets=flag), ())

    def test_default_settings_do_not_use_mirrors(self):
        """默认配置必须是直连：settings 默认 + SyncEngine 默认都不走镜像。"""
        from gcm.db.settings import Settings
        from gcm.app.engine import SyncEngine
        self.assertFalse(Settings().mirror_use_presets,
                         "默认必须关闭（该字段现为失效字段，也不该是 True）")
        import inspect
        sig = inspect.signature(SyncEngine.__init__)
        self.assertFalse(sig.parameters["mirror_use_presets"].default,
                         "SyncEngine 的默认值必须是 False")

    def test_wildcard_applies_to_all_hosts(self):
        got = mirrors.mirror_prefixes_for("example.com", {"*": "https://w"})
        self.assertEqual(got, ("https://w",))

    def test_build_urls_only_https(self):
        self.assertEqual(
            mirrors.build_mirror_urls("git@github.com:a/b.git", ("https://m",)), [])
        self.assertEqual(
            mirrors.build_mirror_urls("https://github.com/a/b", ("https://m",)),
            ["https://m/https://github.com/a/b"])
        self.assertEqual(
            mirrors.build_mirror_urls("https://github.com/a/b",
                                      ("https://m", "https://m/")),
            ["https://m/https://github.com/a/b"], "重复前缀应去重")

    def test_build_urls_rejects_embedded_credentials(self):
        """G69-21：https://user:pass@host 绝不能拼进镜像前缀（密码会进请求路径）。"""
        self.assertEqual(
            mirrors.build_mirror_urls("https://u:p@github.com/a/b.git", ("https://m",)),
            [])

    def test_requires_credentials(self):
        self.assertTrue(mirrors.requires_credentials(
            "github.com", "tok", {}))
        self.assertTrue(mirrors.requires_credentials(
            "gitlab.com", "", {"gitlab.com": "glpat"}))
        self.assertTrue(mirrors.requires_credentials(
            "corp.example", "", {"corp.example": "x"}))
        self.assertFalse(mirrors.requires_credentials(
            "corp.example", "", {}))
        self.assertFalse(mirrors.requires_credentials(
            "github.com", "", {}))


class TestServiceMirrorGating(unittest.TestCase):
    def setUp(self):
        mirror_probe.reset_cache_for_tests()

    def _svc(self, **kw):
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_mirror_"))
        svc = GitService(d, **kw)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        svc._global_git_auth_configured = lambda: False
        return svc

    def test_mirror_allowed_without_credentials(self):
        svc = self._svc(mirror_prefix={"github.com": ["https://m"]})
        self.assertTrue(svc._mirror_allowed("https://github.com/a/b.git"))

    def test_mirror_forbidden_with_token(self):
        svc = self._svc(mirror_prefix={"github.com": ["https://m"]}, token="ghp_x")
        self.assertFalse(svc._mirror_allowed("https://github.com/a/b.git"),
                         "有令牌时必须直连源站，不能让镜像看到凭据")

    def test_mirror_forbidden_for_ssh(self):
        svc = self._svc(mirror_prefix={"github.com": ["https://m"]})
        self.assertFalse(svc._mirror_allowed("git@github.com:a/b.git"))

    def test_resolve_picks_first_reachable_and_skips_dead(self):
        svc = self._svc(mirror_prefix={"github.com": ["https://dead", "https://live"]},
                        mirror_use_presets=False)
        calls = []

        def fake_probe(url, timeout, cancelled=None, env=None):
            calls.append(url)
            return (url.startswith("https://live"), 100, "" if url.startswith("https://live") else "timeout")

        with mock.patch("gcm.git.service.probe_git_url", side_effect=fake_probe):
            got = svc._resolve_clone_url("https://github.com/a/b.git")
        self.assertEqual(got, "https://live/https://github.com/a/b.git")
        self.assertEqual(calls, ["https://dead/https://github.com/a/b.git",
                                 "https://live/https://github.com/a/b.git"])

    def test_resolve_falls_back_to_source_when_all_dead(self):
        svc = self._svc(mirror_prefix={"github.com": ["https://dead"]},
                        mirror_use_presets=False)
        with mock.patch("gcm.git.service.probe_git_url", return_value=(False, 5, "x")):
            got = svc._resolve_clone_url("https://github.com/a/b.git")
        self.assertEqual(got, "https://github.com/a/b.git")

    def test_resolve_prefers_last_good_mirror(self):
        svc = self._svc(mirror_prefix={"github.com": ["https://a", "https://b"]},
                        mirror_use_presets=False)
        svc._preferred_mirror = "https://b"
        order = []

        def fake_probe(url, timeout, cancelled=None, env=None):
            order.append(url)
            return True, 10, ""

        with mock.patch("gcm.git.service.probe_git_url", side_effect=fake_probe):
            got = svc._resolve_clone_url("https://github.com/x/y.git")
        self.assertTrue(got.startswith("https://b/"))
        self.assertEqual(order[0], "https://b/https://github.com/x/y.git")


class TestCloneFailover(unittest.TestCase):
    def setUp(self):
        mirror_probe.reset_cache_for_tests()

    def test_clone_retries_source_after_mirror_failure(self):
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_clone_fo_"))
        svc = GitService(d, mirror_prefix={"github.com": ["https://m"]},
                         mirror_use_presets=False, mirror_fallback=True)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        spec = _spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        calls = []

        def fake_run(cmd, cwd, on_line, **kw):
            url = cmd[-2]
            calls.append(url)
            return (0 if url == spec.url_https else 1), None

        with mock.patch("gcm.git.service.probe_git_url", return_value=(True, 20, "")), \
                mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run), \
                mock.patch.object(svc, "_head_sha", return_value="abc1234"), \
                mock.patch.object(svc, "_safe_rmtree_partial", return_value=None), \
                mock.patch.object(svc, "_set_origin_url", return_value=True) as set_origin, \
                mock.patch.object(svc, "_remember_mirror", return_value=None):
            got = svc._clone(spec, res)
        self.assertEqual(got.status, SyncStatus.SUCCESS)
        self.assertEqual(calls, ["https://m/https://github.com/a/b.git",
                                 "https://github.com/a/b.git"],
                         "镜像失败后必须用源站重试一次")
        # 本用例是「镜像失败→回退源站成功」，origin 本来就是源站，不应再改
        set_origin.assert_not_called()

    def test_clone_success_via_mirror_restores_origin(self):
        """镜像克隆成功时，origin 必须立即恢复源站并把镜像记到 gcm.mirror。"""
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_clone_ok_"))
        svc = GitService(d, mirror_prefix={"github.com": ["https://m"]},
                         mirror_use_presets=False)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        svc._global_git_auth_configured = lambda: False
        spec = _spec()
        with mock.patch("gcm.git.service.probe_git_url", return_value=(True, 10, "")), \
                mock.patch("gcm.git.service.run_git_ui", return_value=(0, None)), \
                mock.patch.object(svc, "_head_sha", return_value="abc"), \
                mock.patch.object(svc, "_safe_rmtree_partial", return_value=None), \
                mock.patch.object(svc, "_set_origin_url", return_value=True) as set_origin, \
                mock.patch.object(svc, "_remember_mirror", return_value=None) as remember:
            svc._clone(spec, SyncResult(spec=spec, status=SyncStatus.RUNNING))
        set_origin.assert_called_once()
        self.assertEqual(set_origin.call_args[0][1], spec.url_https)
        remember.assert_called_once()
        self.assertEqual(remember.call_args[0][1], "https://m")

    def test_clone_uses_source_when_credentials_present(self):
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_clone_cred_"))
        svc = GitService(d, mirror_prefix={"github.com": ["https://m"]},
                         mirror_use_presets=False, token="ghp_x")
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        svc._global_git_auth_configured = lambda: False
        spec = _spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        calls = []

        def fake_run(cmd, cwd, on_line, **kw):
            calls.append(cmd[-2])
            return 0, None

        with mock.patch("gcm.git.service.probe_git_url") as probe, \
                mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run), \
                mock.patch.object(svc, "_head_sha", return_value="abc"), \
                mock.patch.object(svc, "_safe_rmtree_partial", return_value=None):
            svc._clone(spec, res)
        probe.assert_not_called()
        self.assertEqual(calls, [spec.url_https])

    def test_build_clone_cmd_honours_url_override(self):
        from gcm.git.service import GitService
        svc = GitService(Path(tempfile.mkdtemp(prefix="gcm_cmd_")))
        cmd = svc.build_clone_cmd(_spec(), url_override="https://m/https://github.com/a/b")
        self.assertEqual(cmd[-2], "https://m/https://github.com/a/b")


class TestUpdateFailover(unittest.TestCase):
    def setUp(self):
        mirror_probe.reset_cache_for_tests()

    def test_fetch_switches_to_mirror_after_failure(self):
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_upd_"))
        repo = d / "a__b"
        (repo / ".git").mkdir(parents=True)
        svc = GitService(d, mirror_prefix={"github.com": ["https://m"]},
                         mirror_use_presets=False, mirror_fallback=True)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        svc._global_git_auth_configured = lambda: False
        spec = _spec()
        res = SyncResult(spec=spec, status=SyncStatus.RUNNING)
        fetch_calls = []

        def fake_run(cmd, cwd, on_line, **kw):
            if "fetch" in cmd:
                fetch_calls.append(cmd)
                return (1 if len(fetch_calls) == 1 else 0), None
            return 0, None

        set_urls = []

        with mock.patch.object(svc, "_repo_dir", return_value=repo), \
                mock.patch.object(svc, "_head_sha", return_value="abc"), \
                mock.patch.object(svc, "_local_branch", return_value="main"), \
                mock.patch.object(svc, "_count_new_commits", return_value=0), \
                mock.patch.object(svc, "_remote_head", return_value="abc"), \
                mock.patch("gcm.git.service._detect_conflict", return_value=(False, "")), \
                mock.patch.object(svc, "_get_origin_url",
                                  return_value="https://github.com/a/b.git"), \
                mock.patch.object(svc, "_set_origin_url",
                                  side_effect=lambda rd, u: set_urls.append(u) or True), \
                mock.patch.object(svc, "_remember_mirror", return_value=None), \
                mock.patch("gcm.git.service.probe_git_url", return_value=(True, 10, "")), \
                mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run):
            got = svc._update(spec, res)
        self.assertEqual(len(fetch_calls), 2, "首次失败后应重试一次")
        # 先切到镜像尝试；成功后 origin 必须恢复为源站
        self.assertEqual(set_urls, ["https://m/https://github.com/a/b.git",
                                    "https://github.com/a/b.git"])
        self.assertEqual(got.status, SyncStatus.SUCCESS)

    def test_failover_skipped_when_origin_is_another_repo(self):
        """origin 与目标仓库不一致（导入/手工改过）时不得盲切候选。"""
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_upd_mis_"))
        repo = d / "a__b"
        (repo / ".git").mkdir(parents=True)
        svc = GitService(d, mirror_prefix={"github.com": ["https://m"]},
                         mirror_use_presets=False, mirror_fallback=True)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        svc._global_git_auth_configured = lambda: False
        spec = _spec()
        fetch_calls, set_urls = [], []

        def fake_run(cmd, cwd, on_line, **kw):
            if "fetch" in cmd:
                fetch_calls.append(cmd)
                return 1, None
            return 0, None

        with mock.patch.object(svc, "_repo_dir", return_value=repo), \
                mock.patch.object(svc, "_head_sha", return_value="abc"), \
                mock.patch.object(svc, "_local_branch", return_value="main"), \
                mock.patch.object(svc, "_count_new_commits", return_value=0), \
                mock.patch.object(svc, "_remote_head", return_value="abc"), \
                mock.patch("gcm.git.service._detect_conflict", return_value=(False, "")), \
                mock.patch.object(svc, "_get_origin_url",
                                  return_value="https://github.com/other/repo.git"), \
                mock.patch.object(svc, "_set_origin_url",
                                  side_effect=lambda rd, u: set_urls.append(u) or True), \
                mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run):
            got = svc._update(spec, SyncResult(spec=spec, status=SyncStatus.RUNNING))
        self.assertEqual(len(fetch_calls), 1, "不同源 origin 不应触发镜像回退")
        self.assertEqual(set_urls, [])
        self.assertEqual(got.status, SyncStatus.FAILED)

    def _bare_svc(self, **kw):
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_bare_"))
        repo = d / "a__b"
        (repo / ".git").mkdir(parents=True)
        svc = GitService(d, mirror_prefix={"github.com": ["https://m"]},
                         mirror_use_presets=False, mirror=True, **kw)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        svc._global_git_auth_configured = lambda: False
        return svc, repo

    def test_bare_update_failover_restores_origin(self):
        svc, repo = self._bare_svc()
        spec = _spec()
        set_urls = []
        calls = []

        def fake_run(cmd, cwd, on_line, **kw):
            calls.append(cmd)
            return (1 if len(calls) == 1 else 0), None

        with mock.patch.object(svc, "_repo_dir", return_value=repo),                 mock.patch.object(svc, "_head_sha", return_value="abc"),                 mock.patch.object(svc, "_get_origin_url",
                                  return_value=spec.url_https),                 mock.patch.object(svc, "_set_origin_url",
                                  side_effect=lambda rd, u: set_urls.append(u) or True),                 mock.patch.object(svc, "_remember_mirror", return_value=None),                 mock.patch("gcm.git.service.probe_git_url", return_value=(True, 5, "")),                 mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run):
            got = svc._update(spec, SyncResult(spec=spec, status=SyncStatus.RUNNING))
        self.assertEqual(got.status, SyncStatus.SUCCESS)
        self.assertEqual(set_urls[-1], spec.url_https, "回退成功后 origin 必须回源站")

    def test_bare_update_mismatched_origin_skipped(self):
        svc, repo = self._bare_svc()
        spec = _spec()
        set_urls = []
        calls = []

        def fake_run(cmd, cwd, on_line, **kw):
            calls.append(cmd)
            return 1, None

        with mock.patch.object(svc, "_repo_dir", return_value=repo),                 mock.patch.object(svc, "_head_sha", return_value="abc"),                 mock.patch.object(svc, "_get_origin_url",
                                  return_value="https://github.com/other/repo.git"),                 mock.patch.object(svc, "_set_origin_url",
                                  side_effect=lambda rd, u: set_urls.append(u) or True),                 mock.patch("gcm.git.service.run_git_ui", side_effect=fake_run):
            got = svc._update(spec, SyncResult(spec=spec, status=SyncStatus.RUNNING))
        self.assertEqual(got.status, SyncStatus.FAILED)
        self.assertEqual(len(calls), 1, "不同源 origin 不应尝试切换")
        self.assertEqual(set_urls, [])

    def test_bare_update_no_candidates_keeps_origin(self):
        svc, repo = self._bare_svc(mirror_fallback=False)
        spec = _spec()
        set_urls = []
        with mock.patch.object(svc, "_repo_dir", return_value=repo),                 mock.patch.object(svc, "_head_sha", return_value="abc"),                 mock.patch.object(svc, "_get_origin_url",
                                  return_value=spec.url_https),                 mock.patch.object(svc, "_set_origin_url",
                                  side_effect=lambda rd, u: set_urls.append(u) or True),                 mock.patch("gcm.git.service.run_git_ui", return_value=(1, None)):
            got = svc._update(spec, SyncResult(spec=spec, status=SyncStatus.RUNNING))
        self.assertEqual(got.status, SyncStatus.FAILED)
        self.assertEqual(set_urls, [], "没有回退尝试时不应改写 origin")

    def test_failover_candidates_include_source_last(self):
        from gcm.git.service import GitService
        svc = GitService(Path(tempfile.mkdtemp(prefix="gcm_cand_")),
                         mirror_prefix={"github.com": ["https://a", "https://b"]},
                         mirror_use_presets=False)
        svc._current_host = "github.com"
        got = svc._update_failover_candidates("https://github.com/x/y.git")
        self.assertEqual(got, [
            "https://a/https://github.com/x/y.git",
            "https://b/https://github.com/x/y.git",
            "https://github.com/x/y.git",
        ])

    def test_env_cleanup_preserves_global_config_vars(self):
        """G69-22：只清 KEY_n/VALUE_n，保留 GIT_CONFIG_GLOBAL/SYSTEM/NOSYSTEM。"""
        from gcm.git.service import GitService
        svc = GitService(Path(tempfile.mkdtemp(prefix="gcm_env_")))
        dirty = {
            "GIT_CONFIG_GLOBAL": "/tmp/corp-gitconfig",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "credential.helper",
            "GIT_CONFIG_VALUE_0": "store",
            "GIT_CONFIG_KEY_1": "http.extraHeader",
            "GIT_CONFIG_VALUE_1": "Authorization: Bearer X",
        }
        with mock.patch.dict(os.environ, dirty, clear=False):
            env = svc._mirror_env()
        self.assertEqual(env.get("GIT_CONFIG_GLOBAL"), "/tmp/corp-gitconfig")
        self.assertEqual(env.get("GIT_CONFIG_NOSYSTEM"), "1")
        self.assertNotIn("GIT_CONFIG_KEY_0", env)
        self.assertNotIn("GIT_CONFIG_VALUE_1", env)
        self.assertEqual(env.get("GIT_CONFIG_COUNT"), "0")

    def test_auth_scope_excludes_userinfo(self):
        """G69-22：作用域不能把 user:pass 写进环境变量名。"""
        from gcm.git.service import GitService
        svc = GitService(Path(tempfile.mkdtemp(prefix="gcm_userinfo_")),
                         host_tokens={"github.com": "tok"})
        svc._current_host = "github.com"
        svc._current_url = "https://user:secret@github.com/a/b.git"
        env = svc._env()
        keys = [env.get(f"GIT_CONFIG_KEY_{i}")
                for i in range(int(env.get("GIT_CONFIG_COUNT", 0) or 0))]
        self.assertTrue(any(k and k.startswith("http.https://github.com/") for k in keys), keys)
        self.assertFalse(any("secret" in (k or "") or "user:" in (k or "") for k in keys),
                         f"userinfo 泄漏进环境变量名：{keys}")

    def test_precheck_failure_without_mirror_fails_fast(self):
        """G69-22：预检失败且无镜像时，不得再等 retries×600s。"""
        from gcm.git.service import GitService
        svc = GitService(Path(tempfile.mkdtemp(prefix="gcm_pre2_")),
                         mirror_use_presets=False, precheck_remote=True)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        spec = _spec()
        with mock.patch.object(svc, "_precheck_reachable", return_value=(False, "down")), \
                mock.patch.object(svc, "_clone") as clone:
            got = svc.sync(spec)
        clone.assert_not_called()
        self.assertEqual(got.status, SyncStatus.FAILED)
        self.assertIn("预检", got.message)

    def test_health_ignores_repo_404_but_marks_timeout(self):
        """G69-22：仓库不存在不能把整个镜像前缀拉黑。"""
        from gcm.git.service import GitService
        from gcm.app import mirror_probe as mp
        mp.reset_cache_for_tests()
        svc = GitService(Path(tempfile.mkdtemp(prefix="gcm_health_")))
        svc._mark_probe_result("https://m", False, "repository not found")
        self.assertTrue(mp.probe_health("https://m"), "404 不应拉黑前缀")
        svc._mark_probe_result("https://m2", False, "探测超时")
        self.assertFalse(mp.probe_health("https://m2"), "网络类失败应拉黑")

    def test_auth_scope_keeps_port(self):
        """G69-21 复验：自建主机带端口时，URL 作用域必须保留 :8443，否则 token 静默不发。"""
        from gcm.git.service import GitService
        svc = GitService(Path(tempfile.mkdtemp(prefix="gcm_port_")),
                         token="tok", host_tokens={"git.example.com": "mapped"})
        svc._current_host = "git.example.com"
        svc._current_url = "https://git.example.com:8443/a/b.git"
        env = svc._env()
        keys = [env.get(f"GIT_CONFIG_KEY_{i}")
                for i in range(int(env.get("GIT_CONFIG_COUNT", 0) or 0))]
        self.assertTrue(any(k and k.startswith("http.https://git.example.com:8443/")
                            and k.endswith("/.extraHeader") for k in keys),
                        f"作用域丢了端口：{keys}")

    def test_mirror_hint_ignored_when_presets_disabled(self):
        """G69-21 复验：关掉内置镜像后，旧的 gcm.mirror hint 不得继续使用。"""
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_hint_"))
        repo = d / "a__b"
        (repo / ".git").mkdir(parents=True)
        svc = GitService(d, mirror_prefix={"github.com": ["https://custom"]},
                         mirror_use_presets=False)
        svc._current_host = "github.com"
        svc._global_git_auth_configured = lambda: False
        with mock.patch.object(svc, "_get_mirror_hint",
                               return_value="https://gh.llkk.cc"):
            self.assertEqual(
                svc._mirror_fetch_url("https://github.com/a/b.git", repo), "",
                "hint 不在当前候选中时必须忽略")

    def test_canonicalize_legacy_origin_even_if_preset_disabled(self):
        """G69-21 复验：关闭预设后，历史 origin=预设镜像也必须自愈回源站。"""
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_canon2_"))
        repo = d / "a__b"
        (repo / ".git").mkdir(parents=True)
        svc = GitService(d, mirror_use_presets=False)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        src = "https://github.com/a/b.git"
        set_urls, hints = [], []
        with mock.patch.object(svc, "_get_origin_url",
                               return_value="https://gh.llkk.cc/" + src), \
                mock.patch.object(svc, "_set_origin_url",
                                  side_effect=lambda rd, u: set_urls.append(u) or True), \
                mock.patch.object(svc, "_remember_mirror",
                                  side_effect=lambda rd, p: hints.append(p)):
            svc._canonicalize_mirror_origin(repo, src)
        self.assertEqual(set_urls, [src])
        self.assertEqual(hints, ["https://gh.llkk.cc"])

    def test_no_failover_with_token(self):
        from gcm.git.service import GitService
        svc = GitService(Path(tempfile.mkdtemp(prefix="gcm_cand2_")),
                         mirror_prefix={"github.com": ["https://a"]}, token="t")
        svc._current_host = "github.com"
        self.assertEqual(svc._update_failover_candidates("https://github.com/x/y.git"), [])

    def test_global_git_auth_disables_mirrors(self):
        """全局 git 配置里带 Authorization 头时，镜像必须整体禁用。"""
        from gcm.git.service import GitService
        svc = GitService(Path(tempfile.mkdtemp(prefix="gcm_gau_")),
                         mirror_prefix={"github.com": ["https://a"]})
        svc._current_host = "github.com"
        svc._global_git_auth_configured = lambda: True
        self.assertFalse(svc._mirror_allowed("https://github.com/x/y.git"))

    def test_update_canonicalizes_legacy_mirror_origin(self):
        """旧版本把 origin 留成镜像地址时必须自愈回源站，并记住镜像。"""
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_canon_"))
        repo = d / "a__b"
        (repo / ".git").mkdir(parents=True)
        svc = GitService(d, mirror_prefix={"github.com": ["https://m"]},
                         mirror_use_presets=False)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        svc._global_git_auth_configured = lambda: False
        spec = _spec()
        src = spec.url_https
        mirror = "https://m/" + src
        set_urls, hints = [], []
        with mock.patch.object(svc, "_repo_dir", return_value=repo), \
                mock.patch.object(svc, "_head_sha", return_value="abc"), \
                mock.patch.object(svc, "_get_origin_url", return_value=mirror), \
                mock.patch.object(svc, "_set_origin_url",
                                  side_effect=lambda rd, u: set_urls.append(u) or True), \
                mock.patch.object(svc, "_remember_mirror",
                                  side_effect=lambda rd, p: hints.append(p)), \
                mock.patch.object(svc, "_local_branch", return_value="main"), \
                mock.patch.object(svc, "_count_new_commits", return_value=0), \
                mock.patch.object(svc, "_remote_head", return_value="abc"), \
                mock.patch("gcm.git.service._detect_conflict", return_value=(False, "")), \
                mock.patch("gcm.git.service.run_git_ui", return_value=(0, None)):
            svc._update(spec, SyncResult(spec=spec, status=SyncStatus.RUNNING))
        self.assertIn(src, set_urls, "origin 必须被改回源站")
        self.assertEqual(hints, ["https://m"], "镜像应记录到 gcm.mirror")

    def test_precheck_failure_falls_through_to_mirror(self):
        """源站预检不可达时不能直接失败 —— 正是镜像的使用场景。"""
        from gcm.git.service import GitService
        d = Path(tempfile.mkdtemp(prefix="gcm_pre_"))
        svc = GitService(d, mirror_prefix={"github.com": ["https://m"]},
                         mirror_use_presets=False, precheck_remote=True)
        svc._current_host = "github.com"
        svc._emit = lambda *a, **k: None
        spec = _spec()
        with mock.patch.object(svc, "_precheck_reachable", return_value=(False, "down")), \
                mock.patch.object(svc, "_clone",
                                  side_effect=lambda s, r, **kw: r) as clone:
            svc.sync(spec)
        clone.assert_called_once()


class TestProbe(unittest.TestCase):
    def setUp(self):
        mirror_probe.reset_cache_for_tests()

    def test_rank_orders_reachable_by_latency(self):
        def fake(url, timeout):
            if "slow" in url:
                return True, 900, ""
            if "fast" in url:
                return True, 100, ""
            return False, 5000, "timeout"

        results = mirror_probe.rank_mirrors(
            "https://github.com/a/b",
            ["https://dead", "https://slow", "https://fast"],
            runner=fake, include_source=False)
        self.assertEqual([r["url"].split("/")[2] for r in results],
                         ["fast", "slow", "dead"])
        self.assertEqual([r["ok"] for r in results], [True, True, False])

    def test_rank_includes_source_marked(self):
        results = mirror_probe.rank_mirrors(
            "https://github.com/a/b", ["https://m"],
            runner=lambda u, t: (True, 50, ""))
        self.assertTrue(results[-1]["is_source"])
        self.assertEqual(results[-1]["url"], "https://github.com/a/b")

    def test_cache_avoids_repeat_probe(self):
        calls = []

        def fake(url, timeout):
            calls.append(url)
            return True, 10, ""

        mirror_probe.probe_git_url("https://m/x", runner=fake)
        mirror_probe.probe_git_url("https://m/x", runner=fake)
        self.assertEqual(len(calls), 1, "10 分钟内同 URL 不应重复探测")

    def test_cancelled_short_circuits(self):
        calls = []
        ok, _ms, err = mirror_probe.probe_git_url(
            "https://m/x", runner=lambda u, t: calls.append(u) or (True, 1, ""),
            cancelled=lambda: True)
        self.assertFalse(ok)
        self.assertEqual(err, "已取消")
        self.assertEqual(calls, [])

    def test_default_runner_treats_rc2_as_reachable(self):
        proc = mock.Mock(returncode=2, stdout="", stderr="")
        with mock.patch("gcm.app.mirror_probe.subprocess.run", return_value=proc):
            ok, _ms, _err = mirror_probe.default_runner("https://m/x", 3)
        self.assertTrue(ok, "空仓库（无 ref）也是可达的")

    def test_default_runner_timeout_is_failure(self):
        import subprocess as _sp
        with mock.patch("gcm.app.mirror_probe.subprocess.run",
                        side_effect=_sp.TimeoutExpired("git", 3)):
            ok, _ms, err = mirror_probe.default_runner("https://m/x", 3)
        self.assertFalse(ok)
        self.assertIn("超时", err)


class TestSettingsRoundTrip(unittest.TestCase):
    def test_multi_mirror_persists(self):
        from gcm.db.settings import Settings, SettingsStore
        d = Path(tempfile.mkdtemp(prefix="gcm_mset_"))
        st = SettingsStore(d / "s.json")
        s = st.load()
        s.mirror_prefix = {"github.com": ["https://a", "https://b"]}
        s.mirror_use_presets = False
        s.mirror_fallback = True
        st.save(s)
        got = st.load()
        self.assertEqual(got.mirror_prefix["github.com"], ["https://a", "https://b"])
        self.assertFalse(got.mirror_use_presets)
        self.assertTrue(got.mirror_fallback)
        self.assertFalse(Settings().mirror_use_presets,
                         "v9.12.1：内置镜像已移除，默认必须不走镜像")
        self.assertTrue(Settings().mirror_fallback, "默认应回退源站")


class TestMirrorUi(unittest.TestCase):
    def setUp(self):
        from PyQt6.QtWidgets import QApplication
        self._app = QApplication.instance() or QApplication([])
        self.tmp = Path(tempfile.mkdtemp(prefix="gcm_mui_"))
        from gcm.db.repo_db import Database
        from gcm.db.settings import SettingsStore
        from gcm.ui.main_window import MainWindow

        self.store = SettingsStore(self.tmp / "s.json")
        self.win = MainWindow(data_dir=self.tmp, db=Database(self.tmp / "t.db"),
                              settings=self.store)
        self.win._check_update_silent = lambda *a, **k: None
        self.win._maybe_show_onboarding = lambda *a, **k: None
        self.addCleanup(self.win.close)

    def test_parse_mirror_text_multi(self):
        got = self.win.settings_panel._parse_mirror_text(
            "github.com=https://a, https://b\nGitLab.com=https://c")
        self.assertEqual(got["github.com"], ["https://a", "https://b"])
        self.assertEqual(got["gitlab.com"], "https://c")

    def test_save_mirror_roundtrip(self):
        self.win.edit_mirror.setText("github.com=https://a, https://b")
        self.win.settings_panel._save_mirror()
        self.assertEqual(self.store.load().mirror_prefix["github.com"],
                         ["https://a", "https://b"])

    def test_probe_result_written_in_latency_order(self):
        sample = "https://github.com/octocat/Hello-World"
        results = [
            {"url": f"https://slow/{sample}", "ok": True, "ms": 900, "error": "", "is_source": False},
            {"url": f"https://fast/{sample}", "ok": True, "ms": 100, "error": "", "is_source": False},
            {"url": sample, "ok": True, "ms": 50, "error": "", "is_source": True},
        ]
        self.win.settings_panel._on_mirror_probe_done(results, sample)
        text = self.win.edit_mirror.text()
        self.assertEqual(text, "github.com=https://fast, https://slow")
        self.assertEqual(self.store.load().mirror_prefix["github.com"],
                         ["https://fast", "https://slow"])

    def test_probe_with_no_reachable_mirror_keeps_config(self):
        self.win.edit_mirror.setText("github.com=https://keep")
        self.win.settings_panel._save_mirror()
        sample = "https://github.com/octocat/Hello-World"
        self.win.settings_panel._on_mirror_probe_done(
            [{"url": f"https://dead/{sample}", "ok": False, "ms": 8000,
              "error": "timeout", "is_source": False}], sample)
        self.assertEqual(self.win.edit_mirror.text(), "github.com=https://keep")

    def test_probe_skipped_when_global_auth_configured(self):
        """G69-21 复验：全局 git 认证头存在时，测速也必须跳过（否则凭据发给镜像）。

        v9.12.1 注：内置镜像已清空，所以先填一个**用户自定义**镜像 ——
        否则会先在「没有可测速的镜像」处早退，根本走不到认证头这道门（测试会变成假绿）。
        """
        import time as _t
        self.win.edit_mirror.setText("github.com=https://mine.example")
        self.win.settings_panel._save_mirror()
        with mock.patch("gcm.app.mirror_probe.global_auth_header_configured",
                        return_value=True):
            self.win._probe_mirrors(False)
            for _ in range(100):
                self._app.processEvents()
                if not getattr(self.win, "_mirror_probe_busy", False):
                    break
                _t.sleep(0.02)
        texts = [e.text for e in self.win.log.snapshot()]
        self.assertTrue(any("已跳过镜像测速" in x for x in texts), texts[-5:])
        self.assertFalse(getattr(self.win, "_mirror_probe_busy", False))

    def test_probe_writeback_keeps_custom_when_only_presets(self):
        """G69-22：只有内置预设可达时，不得删掉用户自定义镜像。"""
        from gcm.app.mirrors import DEFAULT_GITHUB_MIRRORS
        sample = "https://github.com/octocat/Hello-World"
        self.win.edit_mirror.setText("github.com=https://custom.example")
        self.win.settings_panel._save_mirror()
        self.win.settings_panel._on_mirror_probe_done([
            {"url": f"{p}/{sample}", "ok": True, "ms": 100,
             "error": "", "is_source": False}
            for p in DEFAULT_GITHUB_MIRRORS
        ], sample)
        self.assertEqual(self.store.load().mirror_prefix.get("github.com"),
                         "https://custom.example")

    def test_probe_button_accepts_checked_arg(self):
        """G69-21：QPushButton.clicked 会传 checked=False，槽必须接得住。"""
        self.win.settings.mirror_use_presets = False
        self.win.settings.mirror_prefix = {}
        self.win.btn_mirror_probe.click()      # 修复前：TypeError，按钮完全不可用
        texts = [e.text for e in self.win.log.snapshot()]
        self.assertTrue(any("没有可测速的镜像" in t for t in texts))

    def test_probe_writeback_preserves_other_hosts(self):
        sample = "https://github.com/octocat/Hello-World"
        self.win.edit_mirror.setText("gitlab.com=https://gl.example")
        self.win._on_mirror_probe_done([
            {"url": f"https://fast/{sample}", "ok": True, "ms": 100,
             "error": "", "is_source": False},
        ], sample)
        text = self.win.edit_mirror.text()
        self.assertIn("gitlab.com=https://gl.example", text,
                      "测速写回不得抹掉其它 host 配置")
        self.assertIn("github.com=https://fast", text)

    def test_probe_writeback_with_no_prefixes_keeps_config(self):
        """没有可写回的镜像时保留原配置（原来这条用来防「预设被固化成用户配置」，
        v9.12.1 预设已清空 → 「空结果」这条分支仍必须安全）。"""
        sample = "https://github.com/octocat/Hello-World"
        self.win.edit_mirror.setText("")
        self.win.settings.mirror_prefix = {}
        self.win._on_mirror_probe_done([], sample)
        self.assertEqual(self.store.load().mirror_prefix, {},
                         "空测速结果不得写入任何配置")

    def test_probe_writeback_persists_user_prefixes(self):
        """对照组：用户在框里填了镜像时，测速结果必须真的写回并落盘。"""
        sample = "https://github.com/octocat/Hello-World"
        self.win.edit_mirror.setText("")
        self.win._on_mirror_probe_done([
            {"url": f"https://mine.example/{sample}", "ok": True, "ms": 80,
             "error": "", "is_source": False}], sample)
        self.assertEqual(self.store.load().mirror_prefix.get("github.com"),
                         "https://mine.example",
                         "用户自己填的镜像必须被写回并落盘")

    def test_toggles_persist(self):
        self.win.settings_panel._save_mirror_fallback(False)
        s = self.store.load()
        self.assertFalse(s.mirror_fallback)


class TestRealGitE2E(unittest.TestCase):
    """真实 git 冒烟：启用镜像配置不得影响本地/非 HTTPS 仓库。"""

    def _git(self, *args, cwd=None):
        import subprocess
        subprocess.run(["git", *args], cwd=cwd, check=True,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gcm_mirror_e2e_"))
        src = self.tmp / "src"
        src.mkdir()
        self._git("init", "-b", "main", cwd=src)
        self._git("config", "user.email", "t@example.com", cwd=src)
        self._git("config", "user.name", "t", cwd=src)
        (src / "a.txt").write_text("one", encoding="utf-8")
        self._git("add", ".", cwd=src)
        self._git("commit", "-m", "init", cwd=src)
        self.bare = self.tmp / "origin.git"
        self._git("clone", "--bare", str(src), str(self.bare))
        self.src = src

    def _url(self):
        return self.bare.resolve().as_uri()

    def test_probe_real_local_repo(self):
        ok, ms, err = mirror_probe.probe_git_url(self._url(), timeout=10,
                                                 use_cache=False)
        self.assertTrue(ok, f"real ls-remote 应成功：{err}（{ms}ms）")

    def test_sync_with_mirror_config_uses_source_for_file_url(self):
        from gcm.git.service import GitService
        svc = GitService(self.tmp / "clones",
                         mirror_prefix={"github.com": ["https://dead"]},
                         mirror_use_presets=True, mirror_fallback=True)
        spec = RepoSpec(owner="o", repo="r", url_https=self._url(),
                        folder_name="o__r")
        res = svc.sync(spec)
        self.assertEqual(res.status, SyncStatus.SUCCESS, res.message)
        self.assertTrue((Path(res.path) / ".git").exists())

        # 增量更新同样不应被镜像影响
        (self.src / "b.txt").write_text("two", encoding="utf-8")
        self._git("add", ".", cwd=self.src)
        self._git("commit", "-m", "second", cwd=self.src)
        self._git("push", str(self.bare), "main", cwd=self.src)
        res2 = svc.sync(spec)
        self.assertEqual(res2.status, SyncStatus.SUCCESS, res2.message)
        self.assertEqual((Path(res2.path) / "b.txt").read_text(encoding="utf-8"), "two")


class TestProbeConcurrency(unittest.TestCase):
    def setUp(self):
        mirror_probe.reset_cache_for_tests()

    def test_concurrent_probe_is_safe(self):
        import threading
        results = []
        lock = threading.Lock()

        def fake(url, timeout):
            import time as _t
            _t.sleep(0.01)
            return True, 12, ""

        def worker():
            got = mirror_probe.probe_git_url("https://m/concurrent", runner=fake)
            with lock:
                results.append(got)

        threads = [threading.Thread(target=worker) for _ in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(10)
        self.assertEqual(len(results), 12)
        self.assertTrue(all(r[0] for r in results))


class TestCliMirrorFlag(unittest.TestCase):
    def test_help_mentions_no_mirror(self):
        import contextlib
        import io
        from gcm import cli
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["--cli", "--help"])
        self.assertEqual(rc, 0)
        self.assertIn("--no-mirror", buf.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
