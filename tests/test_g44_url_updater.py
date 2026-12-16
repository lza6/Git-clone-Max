# -*- coding: utf-8 -*-
"""M2 安全纵深 G44-3（更新 sha256 提取）+ G44-5（URL 内嵌凭据剥离）专项测试。"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import json

from gcm.app.updater import (extract_release_sha256, check_latest_with_sha,
                             release_asset_digests)
from gcm.app.url_lib import strip_embedded_credentials

_RAW = '{"tag_name":"v9.9.9","html_url":"https://x","body":"## v9.9.9\n- onefile exe sha256: `abc123def456abc123def456abc123def456abc123def456abc123def456abc123def456`"}'
# 上面是 48 位非 hex 占位 —— 改用真正的 64 位 hex
_SHA = "a" * 64
_RELEASE_BODY = "exe sha256: `" + _SHA + "`  \n- portable zip sha256: `" + ("b" * 64) + "`"


def _newer_tag() -> str:
    """构造一个**必然大于当前版本**的 tag。

    G79：原实现把 `v9.9.9` 写死当成「比当前更新」的版本 —— 版本升到 9.10.0 后
    9.9.9 < 9.10.0，这条断言就变成假失败（版本时间炸弹，与「绝对日期表达相对语义」同类）。
    改为按当前主版本号 +1 推导：既保证永远更大，又不需要每次发版改测试。
    """
    from gcm import __version__

    major = int(__version__.split(".")[0])
    return f"v{major + 1}.0.0"


_NEWER_TAG = _newer_tag()
_RELEASE_JSON = json.dumps({"tag_name": _NEWER_TAG, "html_url": "https://x", "body": _RELEASE_BODY})


class TestExtractSha256(unittest.TestCase):
    def test_extracts_first_sha(self):
        self.assertEqual(extract_release_sha256(_RELEASE_BODY), _SHA)

    def test_no_sha_returns_empty(self):
        self.assertEqual(extract_release_sha256("no checksum here"), "")
        self.assertEqual(extract_release_sha256(""), "")

    def test_noise_text(self):
        self.assertEqual(extract_release_sha256("random abc123"), "")


class TestCheckLatestWithSha(unittest.TestCase):
    def test_injected_fetcher_five_tuple(self):
        has_new, ver, url, err, sha = check_latest_with_sha(fetcher=lambda: _RELEASE_JSON)
        self.assertTrue(has_new, f"{_NEWER_TAG} 应被判定为比当前版本新")
        self.assertEqual(ver, _NEWER_TAG)
        self.assertEqual(sha, _SHA)
        self.assertEqual(err, "")

    def test_injected_fetcher_no_sha(self):
        js = json.dumps({"tag_name": "v9.8.0", "html_url": "https://x", "body": "no sha"})
        has_new, ver, url, err, sha = check_latest_with_sha(fetcher=lambda: js)
        self.assertEqual(sha, "")
        self.assertEqual(err, "")

    def test_injected_fetcher_error(self):
        def bad():
            raise RuntimeError("net down")
        has_new, ver, url, err, sha = check_latest_with_sha(fetcher=bad)
        self.assertFalse(has_new)
        self.assertIn("检查更新失败", err)
        self.assertEqual(sha, "")


class TestReleaseAssetDigests(unittest.TestCase):
    """C6：按资产取发布方 sha256 —— body 首个 hex 是 exe 的，选 zip 不能拿它比对。"""

    _ZIP_SHA = "b" * 64

    def _json(self, assets, body=_RELEASE_BODY):
        return json.dumps({"tag_name": _NEWER_TAG, "html_url": "https://x",
                           "body": body, "assets": assets})

    def test_api_digest_wins_and_prefix_is_stripped(self):
        data = {"body": "no hex here",
                "assets": [{"name": "Git-clone-Max.exe",
                            "digest": "sha256:" + _SHA.upper()}]}
        self.assertEqual(release_asset_digests(data), {"Git-clone-Max.exe": _SHA})

    def test_null_digest_falls_back_to_body_line_by_extension(self):
        # exe 用 API digest；zip 的 digest 为 null → 回退 body 里 zip 那一行（不是首个 hex）
        data = {"body": _RELEASE_BODY,
                "assets": [{"name": "Git-clone-Max.exe", "digest": "sha256:" + _SHA},
                           {"name": "Git-clone-Max-portable.zip", "digest": None}]}
        got = release_asset_digests(data)
        self.assertEqual(got["Git-clone-Max.exe"], _SHA)
        self.assertEqual(got["Git-clone-Max-portable.zip"], self._ZIP_SHA)

    def test_invalid_digest_is_ignored_then_body_fallback(self):
        data = {"body": "",
                "assets": [{"name": "Git-clone-Max.exe", "digest": "sha256:1234"},
                           {"name": "x.zip", "digest": "md5:" + "c" * 64}]}
        self.assertEqual(release_asset_digests(data), {})

    def test_check_latest_with_sha_fills_digests_out(self):
        js = self._json([
            {"name": "Git-clone-Max.exe", "digest": "sha256:" + _SHA},
            {"name": "Git-clone-Max-portable.zip", "digest": "sha256:" + self._ZIP_SHA},
        ])
        out: dict = {}
        has_new, ver, url, err, sha = check_latest_with_sha(
            fetcher=lambda: js, digests_out=out)
        self.assertEqual(err, "")
        self.assertEqual(sha, _SHA)
        self.assertEqual(out, {"Git-clone-Max.exe": _SHA,
                               "Git-clone-Max-portable.zip": self._ZIP_SHA})

    def test_no_assets_means_empty_digests_but_sha_still_from_body(self):
        out: dict = {}
        has_new, ver, url, err, sha = check_latest_with_sha(
            fetcher=lambda: _RELEASE_JSON, digests_out=out)
        self.assertEqual(sha, _SHA)
        self.assertEqual(out, {})

    def test_default_path_fills_digests_out_without_fetcher(self):
        """生产路径（fetcher=None）：默认 urlopen 抓到的 Release JSON 也要把资产摘要收进 digests_out。"""
        js = self._json([
            {"name": "Git-clone-Max.exe", "digest": "sha256:" + _SHA,
             "browser_download_url": "https://example.invalid/Git-clone-Max.exe"},
            {"name": "Git-clone-Max-portable.zip", "digest": "sha256:" + self._ZIP_SHA},
        ])

        class _Resp:
            def __init__(self, payload: str):
                self._b = payload.encode("utf-8")

            def read(self) -> bytes:
                return self._b

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        with mock.patch("urllib.request.urlopen", return_value=_Resp(js)), \
                mock.patch("gcm.app.updater._gh_token", return_value=""):
            out: dict = {}
            has_new, ver, url, err, sha = check_latest_with_sha(digests_out=out)
        self.assertEqual(err, "")
        self.assertTrue(has_new)
        self.assertEqual(sha, _SHA)
        self.assertEqual(url, "https://example.invalid/Git-clone-Max.exe")
        self.assertEqual(out, {"Git-clone-Max.exe": _SHA,
                               "Git-clone-Max-portable.zip": self._ZIP_SHA})


class TestStripEmbeddedCredentials(unittest.TestCase):
    def test_userinfo_password_removed(self):
        clean, had = strip_embedded_credentials("https://user:pass@github.com/o/r.git")
        self.assertTrue(had)
        self.assertEqual(clean, "https://github.com/o/r.git")

    def test_token_userinfo_removed(self):
        clean, had = strip_embedded_credentials("https://ghp_xxx@github.com/o/r.git")
        self.assertTrue(had)
        self.assertEqual(clean, "https://github.com/o/r.git")

    def test_access_token_query_removed(self):
        clean, had = strip_embedded_credentials(
            "https://github.com/o/r.git?access_token=abc&ref=main")
        self.assertTrue(had)
        self.assertNotIn("access_token", clean)
        self.assertIn("ref=main", clean)

    def test_case_insensitive_sensitive_param(self):
        clean, had = strip_embedded_credentials("https://h/o/r?PRIVATE_TOKEN=zz")
        self.assertTrue(had)
        self.assertEqual(clean, "https://h/o/r")

    def test_no_cred_untouched(self):
        clean, had = strip_embedded_credentials("https://github.com/o/r.git")
        self.assertFalse(had)
        self.assertEqual(clean, "https://github.com/o/r.git")

    def test_ssh_scp_not_misjudged(self):
        clean, had = strip_embedded_credentials("git@github.com:o/r.git")
        self.assertFalse(had)
        self.assertEqual(clean, "git@github.com:o/r.git")

    def test_empty(self):
        clean, had = strip_embedded_credentials("")
        self.assertFalse(had)
        self.assertEqual(clean, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
