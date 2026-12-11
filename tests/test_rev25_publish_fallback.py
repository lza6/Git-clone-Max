"""Rev25（D-04）：发布上传的直连兜底 —— 命令构造与验证逻辑。

真实事故：本机代理上传 `uploads.github.com` 只有 ~16KB/s，PyGithub 900s 超时、
`gh release upload` HTTP 408；直连 curl 201。本文件不触网。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import publish_release as pr  # noqa: E402


class TestDirectUpload(unittest.TestCase):
    def _file(self) -> Path:
        d = Path(tempfile.mkdtemp())
        p = d / "x.exe"
        p.write_bytes(b"abc")
        return p

    def test_success_and_token_not_in_argv(self) -> None:
        p = self._file()
        out = json.dumps({"id": 99, "size": 3})
        fake = subprocess.CompletedProcess(args=[], returncode=0, stdout=out, stderr="")
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "ghp_SECRET"}, clear=False), \
                mock.patch.object(pr.subprocess, "run", return_value=fake) as run:
            ok = pr._direct_upload(p, 477727965, "Git-clone-Max.exe")
        self.assertTrue(ok)
        cmd = run.call_args.args[0]
        cfg = run.call_args.kwargs["input"]
        self.assertIn("--noproxy", cmd)
        self.assertNotIn("ghp_SECRET", " ".join(cmd), "token 不得出现在进程参数里")
        self.assertIn("Authorization: token ghp_SECRET", cfg)
        self.assertIn("/releases/477727965/assets?name=Git-clone-Max.exe", cmd[-1])

    def test_size_mismatch_is_failure(self) -> None:
        p = self._file()
        out = json.dumps({"id": 99, "size": 999})
        fake = subprocess.CompletedProcess(args=[], returncode=0, stdout=out, stderr="")
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "t"}, clear=False), \
                mock.patch.object(pr.subprocess, "run", return_value=fake):
            self.assertFalse(pr._direct_upload(p, 1, "x.exe"))

    def test_missing_token_is_failure_without_running_curl(self) -> None:
        p = self._file()
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "", "GH_TOKEN": ""}, clear=False), \
                mock.patch.object(pr, "_gh_token", return_value=""), \
                mock.patch.object(pr.subprocess, "run") as run:
            self.assertFalse(pr._direct_upload(p, 1, "x.exe"))
        run.assert_not_called()

    def test_curl_failure_returns_false(self) -> None:
        p = self._file()
        fake = subprocess.CompletedProcess(args=[], returncode=28, stdout="", stderr="timeout")
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "t"}, clear=False), \
                mock.patch.object(pr.subprocess, "run", return_value=fake):
            self.assertFalse(pr._direct_upload(p, 1, "x.exe"))


if __name__ == "__main__":
    unittest.main()
