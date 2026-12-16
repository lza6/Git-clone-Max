"""应用自更新：检查 GitHub Releases 最新版，提示跳转下载。

不做自动覆盖安装（避免 UAC/杀软/在跑进程锁文件等坑），只做『发现新版 → 提示』。
版本号统一读自 gcm/__init__.__version__。
"""
from __future__ import annotations

import json
import re
import time

from .. import __version__
from .release_fetch import assets_from_release

_URI = "https://api.github.com/repos/lza6/Git-clone-Max/releases/latest"
_TIMEOUT = 15


def _gh_token() -> str:
    """从 git credential manager 取 GitHub token（未登录时返回空串 → 走匿名限流）。"""
    import os
    import subprocess
    try:
        r = subprocess.run(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=10,
            # G80-B2（G-16）：检查更新是后台动作，凭据助手若要交互会卡住整个检查。
            # 禁用终端提示 + echo 兜底 askpass；取不到就当未登录（走匿名限流）。
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "echo"},
        )
        for line in (r.stdout or "").splitlines():
            if line.startswith("password="):
                # token 只经 Authorization 头发给 api.github.com；不写日志、不进错误串
                return line[len("password="):].strip()
    except Exception as e:  # noqa: BLE001 - 取不到凭据是常态，降级匿名
        from . import applog
        applog.warn(f"读取 git 凭据失败（降级匿名限流）：{e}")
    return ""


def _parse_version(v: str) -> tuple:
    """把 "v2.0.0-beta.1" 拆成可比较元组 (2, 0, 0, 4)。段不足补 0。"""
    m = re.match(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[-.](.+))?$", (v or "").strip())
    if not m:
        return (0, 0, 0, 0)
    def _num(x):
        return int(x) if x and x.isdigit() else 0
    major, minor, patch = (_num(m.group(1)), _num(m.group(2)), _num(m.group(3)))
    # 预发/rc 版本低于正式版
    pre = (m.group(4) or "").lower()
    if pre and ("rc" in pre or "beta" in pre or "alpha" in pre or "pre" in pre):
        return (major, minor, patch, -1)
    return (major, minor, patch, 0)


def extract_release_sha256(body: str) -> str:
    """G44-3 从 Release body 提取首个 sha256（64 位 hex），无则返回空串。

    通用正则（不绑定固定前缀），可命中 `sha256: `XXXX`` / `exe sha256=...` 等写法。
    """
    if not isinstance(body, str) or not body:
        return ""
    m = re.search(r"[0-9a-f]{64}", body, re.IGNORECASE)
    return m.group(0).lower() if m else ""


def _body_sha_for(body: str, asset_name: str) -> str:
    """body 正则兜底：资产 digest 为 null 时取 body 里同扩展名（zip/exe）所在行的 sha256。

    RELEASE_BODY.md 把 exe 与 zip 的哈希各写一行（全角冒号），按行找即可；
    找到多行时取第一条。无对应行返回 ""（调用方自行回退 body 首个 sha）。
    """
    m = re.search(r"\.(zip|exe)$", asset_name.lower())
    if not m or not isinstance(body, str):
        return ""
    for line in body.splitlines():
        if m.group(1) in line.lower():
            hit = re.search(r"[0-9a-f]{64}", line, re.IGNORECASE)
            if hit:
                return hit.group(0).lower()
    return ""


def release_asset_digests(data: dict) -> dict[str, str]:
    """最新 Release JSON → {资产名: 发布方 sha256（64 位小写 hex）}。

    C6：body 首个 64 位 hex 是 exe 的哈希，「校验我下载的文件」选 zip 永远对不上。
    优先取 API ``assets[].digest``（``sha256:<hex>`` 去前缀）；digest 为 null/缺失
    时回退 body 里同扩展名行的 sha256。取不到的资产不进结果（调用方回退旧逻辑）。
    """
    body = str((data or {}).get("body") or "")
    out: dict[str, str] = {}
    for asset in assets_from_release(data or {}):
        hexd = asset.digest or (_body_sha_for(body, asset.name) if asset.name else "")
        if asset.name and hexd:
            out[asset.name] = hexd
    return out


def check_latest_with_sha(fetcher=None, timeout: int = _TIMEOUT,
                          digests_out: dict | None = None) -> tuple:
    """G44-3 更新检查 + Release body sha256 提取（五元组，含最新 Release body）。

    返回 (has_new, latest_version, download_url, error, sha256)：
    - sha256 从 Release body 提取（发布方公布值，供用户手动核对）；
    - digests_out：可选 dict；传入时填入 {资产名: sha256}（优先 API assets[].digest，
      null 回退 body 同扩展名行）——「校验我下载的文件」按所选文件取对应资产的哈希；
    - fetcher 注入时须返回 Release JSON 文本（含 body 字段），便于测试。
    """
    if fetcher is None or getattr(fetcher, "__gcm_plain__", False):
        # 无注入：先用标准流程，再补一次带 body 的抓取
        has_new, ver, url, err = check_latest(fetcher=fetcher, timeout=timeout)
        sha = ""
        if not err and url:
            # Release API 响应含 body：复用默认 fetcher 拿 JSON 提取
            try:
                import urllib.request
                req = urllib.request.Request(_URI, headers={
                    "Accept": "application/vnd.github+json", "User-Agent": "Git-clone-Max"})
                tok = _gh_token()
                if tok:
                    req.add_header("Authorization", f"Bearer {tok}")
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw = resp.read().decode("utf-8", "replace")
                data = json.loads(raw) or {}
                body = data.get("body") or ""
                sha = extract_release_sha256(body)
                if digests_out is not None:
                    digests_out.update(release_asset_digests(data))
            except Exception:
                sha = ""
        return (has_new, ver, url, err, sha)
    # 注入 fetcher：直接解析 JSON 的 body 字段
    try:
        raw = fetcher()
        data = json.loads(raw) if isinstance(raw, str) else raw
        body = (data or {}).get("body") or ""
        sha = extract_release_sha256(body)
        if digests_out is not None:
            digests_out.update(release_asset_digests(data))
        has_new, ver, url, err = check_latest(fetcher=lambda: raw, timeout=timeout)
        return (has_new, ver, url, err, sha)
    except Exception as e:
        return (False, "", "", f"检查更新失败：{e}", "")


def check_latest(fetcher=None, timeout: int = _TIMEOUT) -> tuple:
    """查询最新 Release。fetcher 可注入（测试用）。

    返回 (has_new, latest_version, download_url, error)。
    has_new 表示最新版严格高于当前 __version__。
    """
    if fetcher is None:
        import urllib.request

        def _default():
            token = _gh_token()
            headers = {"Accept": "application/vnd.github+json",
                       "User-Agent": "Git-clone-Max"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            req = urllib.request.Request(_URI, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        fetcher = _default
    try:
        raw = fetcher()
        data = json.loads(raw)
        latest = str(data.get("tag_name") or "")
        assets = data.get("assets") or []
        exe = next((a for a in assets if str(a.get("name", "")).lower().endswith(".exe")), None)
        url = str(exe.get("browser_download_url") or "") if exe else \
            str(data.get("html_url") or "")
        cur = _parse_version(__version__)
        lat = _parse_version(latest)
        return (lat > cur, latest, url, "")
    except Exception as first_err:
        # G21-3：GitHub API 偶发 5xx/抖动，单次重试（2s）后再放弃
        time.sleep(2)
        try:
            raw = fetcher()
            data = json.loads(raw)
            latest = str(data.get("tag_name") or "")
            assets = data.get("assets") or []
            exe = next((a for a in assets if str(a.get("name", "")).lower().endswith(".exe")), None)
            url = str(exe.get("browser_download_url") or "") if exe else \
                str(data.get("html_url") or "")
            cur = _parse_version(__version__)
            lat = _parse_version(latest)
            return (lat > cur, latest, url, "")
        except Exception as e:
            return (False, "", "", f"检查更新失败：{e}（首次：{first_err}）")


if __name__ == "__main__":
    ok, ver, url, err = check_latest()
    print(f"当前版本：{__version__}")
    if err:
        print(err)
    elif ok:
        print(f"发现新版本：{ver}  →  {url}")
    else:
        print(f"已是最新：{ver or __version__}")
