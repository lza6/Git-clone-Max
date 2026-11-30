"""G48-7 归档下载：浅克隆 + git archive HEAD → zip（免入库，只要代码快照）。"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

# Rev24 审计：原实现的 timeout 是死参数（subprocess.run 未传）、无 GIT_TERMINAL_PROMPT
# （私仓/卡死 TLS 会把后台 daemon 线程永久挂住，状态栏永远「归档下载中…」）。
_CREATE_FLAGS = 0
if os.name == "nt":
    _CREATE_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_ENV = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "echo"}


def _git(cwd: Path, *args: str, timeout: float = 600):
    r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout,
                       creationflags=_CREATE_FLAGS, env=_ENV)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败: {(r.stderr or '').strip()[:200]}")
    return r


def download_archive(url: str, dest_zip, ref: str = "HEAD", timeout: int = 600) -> Path:
    """浅克隆 url 到临时目录，git archive HEAD 打包 zip，随后清理临时目录。"""
    dest_zip = Path(dest_zip)
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    # --output 以临时克隆目录为 cwd 解析：相对路径会被写进 tmp 随后被 rmtree
    # （skill 脚本传相对 --out 时实测丢产物）。先钉成绝对路径。
    out_abs = str(dest_zip.resolve())
    tmp = Path(tempfile.mkdtemp(prefix="gcm_arch_"))
    try:
        clone = tmp / "src"
        _git(tmp, "-c", "core.longpaths=true",
             "clone", "--depth", "1", str(url), str(clone), timeout=timeout)
        _git(clone, "archive", "--format=zip", "--output", out_abs, ref,
             timeout=timeout)
        return dest_zip
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
