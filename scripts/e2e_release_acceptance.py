#!/usr/bin/env python
"""Rev25 四轨 · 真实 E2E：dist exe 隔离数据目录下的真实克隆/更新/下载/GUI 冒烟。

全部针对 `dist/Git-clone-Max.exe`（打包产物），`GCM_DATA_DIR` 指向临时目录，
不碰真实用户数据；网络用 GitHub 公共仓库（octocat/Hello-World、cli/cli release）。

用法：
    ./.venv/Scripts/python.exe scripts/e2e_release_acceptance.py \
        --exe dist/Git-clone-Max.exe --json evidence/exe-e2e-rev25.json
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKS: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (f" :: {detail}" if detail else ""))


def _run(exe: Path, data: Path, args: list[str], timeout: int = 300):
    env = {**os.environ, "GCM_DATA_DIR": str(data), "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([str(exe), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, env=env)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", type=Path, default=ROOT / "dist" / "Git-clone-Max.exe")
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args()
    exe = args.exe.resolve()
    if not exe.is_file():
        print(f"[FAIL] 产物不存在：{exe}")
        return 1
    tmp = Path(tempfile.mkdtemp(prefix="gcm_e2e_"))
    data = tmp / "data"
    clones = tmp / "clones"
    urls = tmp / "urls.txt"
    urls.write_text("https://github.com/octocat/Hello-World\n", encoding="utf-8")

    # 1) 真实克隆
    r = _run(exe, data, ["--cli", "--json", "--dir", str(clones), str(urls)])
    doc: dict = {}
    try:
        i = r.stdout.find("{")
        doc = json.loads(r.stdout[i:]) if i >= 0 else {}
    except Exception:
        doc = {}
    results = doc.get("results") or []
    first = results[0] if results else {}
    check("clone_cli_exit_0", r.returncode == 0, f"rc={r.returncode}")
    check("clone_success_action_cloned",
          str(first.get("status")) == "success" and str(first.get("action")) == "cloned",
          f"result={ {k: first.get(k) for k in ('status','action','path')} }")
    git_dir = clones / "octocat__Hello-World" / ".git"
    check("clone_git_dir_exists", git_dir.is_dir(), str(git_dir))
    # 说明：--cli 克隆模式 engine db=None（不落库，见 cli.py:217），
    # DB 归 GUI 进程创建；对应断言放在 GUI 冒烟之后。

    # 2) 二次运行 → 更新/已最新（真实 git fetch）
    r2 = _run(exe, data, ["--cli", "--json", "--dir", str(clones), str(urls)])
    doc2: dict = {}
    try:
        i = r2.stdout.find("{")
        doc2 = json.loads(r2.stdout[i:]) if i >= 0 else {}
    except Exception:
        doc2 = {}
    res2 = (doc2.get("results") or [{}])[0]
    check("second_run_exit_0", r2.returncode == 0, f"rc={r2.returncode}")
    check("second_run_updated_or_fetched",
          str(res2.get("status")) == "success"
          and str(res2.get("action")) in ("updated", "fetched"),
          f"action={res2.get('action')}")

    # 3) 真实下载最新 release 附件（HTTP 域；字节数+文件签名）
    out = tmp / "dl"
    r3 = _run(exe, data, ["--cli", "--fetch-release", "cli/cli", "--out", str(out)],
              timeout=600)
    all_files = [p for p in out.rglob("*") if p.is_file()] if out.exists() else []
    # `.part` 是下载中断残留：只认完成的文件，否则网络断流会被误判成 PASS。
    files = [p for p in all_files if not p.name.endswith(".part")]
    check("fetch_release_exit_0", r3.returncode == 0, f"rc={r3.returncode}")
    check("fetch_release_downloaded", bool(files),
          f"files={[p.name for p in all_files[:3]]}")
    if files:
        blob = files[0].read_bytes()[:8]
        check("fetch_release_signature_msi", blob.hex().upper().startswith("D0CF11E0"),
              f"head={blob.hex()} size={files[0].stat().st_size}")
    else:
        check("fetch_release_signature_msi", False, "无下载文件")

    # 4) GUI 冒烟：真窗口启动（非 offscreen）→ 进程存活 → 正常关闭
    env = {**os.environ, "GCM_DATA_DIR": str(data)}
    proc = subprocess.Popen([str(exe)], env=env)
    try:
        time.sleep(8)
        alive = proc.poll() is None
        check("gui_starts_and_stays_alive", alive, f"poll={proc.poll()}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
    check("gui_exits_without_crash", proc.returncode in (0, 1, 15, -15),
          f"rc={proc.returncode}")
    db_path = data / "repos.db"
    for _ in range(40):  # GUI 启动到建库有几百毫秒窗口
        if db_path.is_file():
            break
        time.sleep(0.15)
    check("gui_created_database", db_path.is_file(), str(db_path))

    ok_all = all(c["ok"] for c in CHECKS)
    evidence = {"task": "exe-e2e-rev25", "status": "pass" if ok_all else "fail",
                "exe": str(exe), "checks": CHECKS}
    text = json.dumps(evidence, ensure_ascii=False, indent=2)
    print(text)
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
