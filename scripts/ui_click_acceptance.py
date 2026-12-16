#!/usr/bin/env python
"""Rev25 四轨 · UI 真点击验收（QTest 真点击 + 可观察结果断言）。

不是"多截几张图"：每个用例都点真实按钮，断言点击后的可观察状态
（禁用→恢复、文件真的生成、日志真的落行、页签真的切换、折叠入口真的在）。

用法：
    QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe scripts/ui_click_acceptance.py \
        --json evidence/ui-click-rev25.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from gcm.db.settings import SettingsStore
from gcm.ui.main_window import MainWindow

CHECKS: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    CHECKS.append({"name": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (f" :: {detail}" if detail else ""))


def wait_until(pred, timeout: float = 5.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        QTest.qWait(50)
        if pred():
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args()

    app = QApplication.instance() or QApplication([])
    tmp = Path(tempfile.mkdtemp(prefix="gcm_click_"))
    store = SettingsStore(tmp / "settings.json")
    s = store.load()
    s.first_run_done = True
    s.checklist_prompted = True
    s.animations = False
    s.minimize_to_tray = False
    store.save(s)
    win = MainWindow(data_dir=tmp)
    win.show()
    QTest.qWait(300)

    saved_boxes: list[str] = []
    info_patch = mock.patch.object(
        QMessageBox, "information",
        side_effect=lambda *a, **k: saved_boxes.append("info"))
    question_patch = mock.patch.object(
        QMessageBox, "question", return_value=QMessageBox.StandardButton.No)
    warn_patch = mock.patch.object(
        QMessageBox, "warning", side_effect=lambda *a, **k: saved_boxes.append("warn"))

    try:
        with info_patch, question_patch, warn_patch:
            # 1) 环境自检：真子进程 git --version + 忙态禁用/恢复 + 完成日志
            # 忙态必须可证伪：在真实 git 子进程执行的那一刻抓按钮状态。
            busy_seen: list[bool] = []
            import subprocess as _sp
            real_run = _sp.run

            def _probe_run(*a, **k):
                if a and list(a[0])[:2] == ["git", "--version"]:
                    busy_seen.append(win.btn_selftest.isEnabled())
                return real_run(*a, **k)

            with mock.patch.object(_sp, "run", side_effect=_probe_run):
                win.btn_selftest.click()
            ok_log = any("环境自检完成" in e.text for e in win.log.snapshot())
            check("selftest_click_runs_and_logs", ok_log and win.btn_selftest.isEnabled(),
                  f"log_ok={ok_log} enabled={win.btn_selftest.isEnabled()}")
            check("selftest_busy_during_git", busy_seen == [False],
                  f"enabled_during_git={busy_seen}")
            check("selftest_modal_shown", "info" in saved_boxes)

            # 2) 网络诊断：触发即禁用；完成槽恢复；结果回 GUI 线程（模态被拒绝时落日志）
            with mock.patch("gcm.app.diag.run_env_diagnostics", return_value=[]), \
                    mock.patch("gcm.app.diag.run_diagnostics", return_value=[]), \
                    mock.patch.object(MainWindow, "_can_show_modal", return_value=False):
                win.btn_diag.click()
                check("diag_click_disables_button", not win.btn_diag.isEnabled())
                restored = wait_until(win.btn_diag.isEnabled)
                check("diag_click_restores_button", restored)
                diag_log = any("体检与网络诊断" in e.text for e in win.log.snapshot())
                check("diag_result_reaches_gui_log", diag_log)

            # 3) 镜像测速：无镜像路径（真实分支）→ 警告日志，按钮保持可用
            win.settings.mirror_prefix = {}
            win.btn_mirror_probe.click()
            mirror_log = any("没有可测速的镜像" in e.text for e in win.log.snapshot())
            check("mirror_probe_empty_path_warns", mirror_log)

            # 4) 报表导出：真写文件
            out_csv = tmp / "report.csv"
            with mock.patch.object(QFileDialog, "getSaveFileName",
                                   return_value=(str(out_csv), "")):
                win.btn_export.click()
            check("export_report_writes_file",
                  out_csv.is_file() and out_csv.stat().st_size > 0,
                  f"size={out_csv.stat().st_size if out_csv.is_file() else 0}")

            # 5) 数据库备份：真实写入 <data>/backups/repos-*.db
            bdir = tmp / "backups"
            before = set(bdir.glob("*.db")) if bdir.is_dir() else set()
            win.btn_backup_db.click()
            wait_until(lambda: bool(list(bdir.glob("*.db"))) if bdir.is_dir() else False)
            after = set(bdir.glob("*.db")) if bdir.is_dir() else set()
            new_files = after - before
            check("backup_db_writes_file", bool(new_files),
                  f"new={[p.name for p in new_files]}")

            # 6) 诊断包主入口：真打 zip（事件总线/日志尾部缺失也应成功）
            bundle = tmp / "diag.zip"
            with mock.patch.object(QFileDialog, "getSaveFileName",
                                   return_value=(str(bundle), "")):
                win.btn_diag_bundle.click()
            import zipfile
            names: list[str] = []
            token_leak = False
            if bundle.is_file():
                with zipfile.ZipFile(bundle) as zf:
                    names = zf.namelist()
                    for n in names:
                        if n.endswith((".json", ".jsonl", ".md", ".txt", ".log")):
                            body = zf.read(n).decode("utf-8", "replace")
                            if any(p in body for p in ("ghp_", "github_pat_", "gho_", "ghu_", "glpat-", "xoxb-")):
                                token_leak = True
            check("diag_bundle_zip_created", bundle.is_file() and bundle.stat().st_size > 0,
                  f"size={bundle.stat().st_size if bundle.is_file() else 0}")
            check("diag_bundle_contents_manifest", "manifest.json" in names,
                  f"entries={names[:6]}")
            check("diag_bundle_no_plaintext_tokens", not token_leak)

            # 7) 页签点击：tabBar 真实坐标点击
            tabs = win.tabs
            for idx in (1, 2, 0):
                rect = tabs.tabBar().tabRect(idx)
                QTest.mouseClick(tabs.tabBar(), Qt.MouseButton.LeftButton,
                                 pos=rect.center())
                QTest.qWait(120)
                check(f"tab_click_{idx}", tabs.currentIndex() == idx,
                      f"current={tabs.currentIndex()}")

            # 8) 无有效输入点开始：不得起批次、不得崩溃
            win.repo_input.setPlainText("not-a-repo-url")
            win.btn_start.click()
            QTest.qWait(200)
            check("start_invalid_input_no_batch", win.btn_start.isEnabled())

            # 9) 禁用态安全：空闲点取消不崩溃
            win.btn_cancel.click()
            QTest.qWait(100)
            check("cancel_idle_no_crash", True)

            # 10) 900×480 折叠入口仍可点（模拟真机 911×512 工作区）
            MainWindow._available_screen_size = lambda self: (911, 512)
            win.resize(900, 480)
            QTest.qWait(600)
            more = getattr(win, "btn_more_tools", None)
            folded = bool(getattr(win, "_tools_folded", False))
            menu_ok = (more is not None and more.isVisible()
                       and all(a.isEnabled() for a in more.menu().actions()))
            check("folded_more_menu_available", folded and menu_ok,
                  f"folded={folded} menu_ok={menu_ok}")
            win.resize(1280, 800)
            QTest.qWait(400)

            # 11) Rev26：下载文件校验（后台线程）—— 点击后按钮禁用、完成后恢复、结论弹窗
            import hashlib as _hashlib
            import threading as _th
            dl_file = tmp / "installer.exe"
            dl_file.write_bytes(b"installer-bytes")
            win._last_release_sha = _hashlib.sha256(b"installer-bytes").hexdigest()
            gate = _th.Event()
            from gcm.util.hashfile import verify_by_sha256 as _real_verify

            def _slow_verify(p, exp):
                gate.wait(5)
                return _real_verify(p, exp)

            infos_before = saved_boxes.count("info")
            with mock.patch.object(QFileDialog, "getOpenFileName",
                                   return_value=(str(dl_file), "")), \
                    mock.patch("gcm.util.hashfile.verify_by_sha256", side_effect=_slow_verify):
                win.btn_verify_file.click()
                QTest.qWait(150)   # gate 未放开：按钮必须持续保持禁用
                check("verify_click_disables_button",
                      not win.btn_verify_file.isEnabled())
                gate.set()
                check("verify_click_restores_button",
                      wait_until(win.btn_verify_file.isEnabled, 5))
            QTest.qWait(100)
            check("verify_click_match_modal",
                  saved_boxes.count("info") == infos_before + 1,
                  f"infos={saved_boxes.count('info')}")

            # 12) Rev26：校验失败路径（sha 不一致）→ 警告弹窗且按钮恢复
            win._last_release_sha = "0" * 64
            warns_before = saved_boxes.count("warn")
            with mock.patch.object(QFileDialog, "getOpenFileName",
                                   return_value=(str(dl_file), "")):
                win.btn_verify_file.click()
                check("verify_mismatch_button_restores",
                      wait_until(win.btn_verify_file.isEnabled, 5))
            QTest.qWait(100)
            check("verify_mismatch_warns",
                  saved_boxes.count("warn") == warns_before + 1,
                  f"warns={saved_boxes.count('warn')}")

            # 13) Rev26：关窗流程开始后迟到的校验结果不得弹模态（只落日志）
            infos_before = saved_boxes.count("info")
            warns_before = saved_boxes.count("warn")
            logs_before = len(win.log.snapshot())
            win._close_requested = True
            win._on_file_verify_checked("a" * 64, "match", "a" * 64)
            win._close_requested = False
            check("verify_late_result_no_modal_after_close",
                  saved_boxes.count("info") == infos_before
                  and saved_boxes.count("warn") == warns_before)
            logs_after = win.log.snapshot()
            check("verify_late_result_logged",
                  len(logs_after) == logs_before + 1
                  and "校验通过。SHA256" in logs_after[-1].text,
                  f"logs {logs_before}->{len(logs_after)}")
    finally:
        try:
            win.close()
            win.deleteLater()
            app.processEvents()
        except Exception:
            pass

    ok_all = all(c["ok"] for c in CHECKS)
    doc = {"task": "ui-click-rev26", "status": "pass" if ok_all else "fail",
           "checks": CHECKS}
    text = json.dumps(doc, ensure_ascii=False, indent=2)
    print(text)
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
