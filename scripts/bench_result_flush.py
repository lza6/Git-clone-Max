#!/usr/bin/env python
"""Rev25 性能基线：500 条结果回灌真实 MainWindow（engine.result → 进度表）。

**为什么单独建这个基准**：`bench_g70_ui.py` 只测 `ProgressTable(owner=None)` 的
插行与 progress flush，不经过 engine、`_on_worker_result` 与 MainWindow；
"500 条结果回传的单次/累计主线程占用"此前没有任何数字（P0 基线缺口）。

口径：
- 真实 `MainWindow` + 真实 `SyncEngine._on_result`（与生产直连路径一致）；
- 真实 `RepoSpec / SyncResult`，只合成数据，不 mock 生产逻辑；
- 每条第 index 一次 `_on_result(i, res)` 计时 → p50 / p95 / max / total；
- 之后一次 `processEvents` 与一次 viewport render，量事件循环与绘制成本。

用法：
    QT_QPA_PLATFORM=offscreen ./.venv/Scripts/python.exe scripts/bench_result_flush.py
    ... --rows 500 --json evidence/rev25-bench-result-flush.json

门禁：只输出数字，不判失败（与 bench_resize 同口径：给人看的基线）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _pct(sorted_ms: list[float], q: float) -> float:
    if not sorted_ms:
        return 0.0
    idx = min(len(sorted_ms) - 1, max(0, int(round(q * (len(sorted_ms) - 1)))))
    return round(sorted_ms[idx], 3)


def run(rows: int) -> dict:
    from PyQt6.QtGui import QPixmap
    from PyQt6.QtWidgets import QApplication

    from gcm.db.settings import SettingsStore
    from gcm.models import RepoSpec, SyncAction, SyncResult, SyncStatus
    from gcm.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    tmp = Path(tempfile.mkdtemp(prefix="gcm_bench_flush_"))
    store = SettingsStore(tmp / "settings.json")
    s = store.load()
    s.first_run_done = True
    s.checklist_prompted = True
    s.animations = False
    s.minimize_to_tray = False
    store.save(s)

    win = MainWindow(data_dir=tmp)
    panel = win.progress_panel
    specs = [RepoSpec(owner="bench", repo=f"repo{i}",
                      url_https=f"https://github.com/bench/repo{i}.git")
             for i in range(rows)]
    panel._prepare_table(len(specs))
    panel.begin_bulk()
    for i, spec in enumerate(specs):
        panel._add_table_row(i, spec)
    panel.end_bulk()
    app.processEvents()

    samples: list[float] = []
    for i, spec in enumerate(specs):
        res = SyncResult(spec=spec, status=SyncStatus.SUCCESS,
                         action=SyncAction.UPDATED, message="ok", duration_ms=1200)
        t0 = time.perf_counter()
        win.engine._on_result(i, res)
        samples.append((time.perf_counter() - t0) * 1000.0)

    t0 = time.perf_counter()
    app.processEvents()
    pump_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    pix = QPixmap(panel.table.viewport().size())
    pix.fill()
    panel.table.viewport().render(pix)
    paint_ms = (time.perf_counter() - t0) * 1000.0

    try:
        win.engine.shutdown(drain_ms=1000, wait_ms=3000)
    except Exception:
        pass
    try:
        win.close()
        win.deleteLater()
        app.processEvents()
    except Exception:
        pass

    samples.sort()
    return {
        "rows": rows,
        "result_p50_ms": _pct(samples, 0.50),
        "result_p95_ms": _pct(samples, 0.95),
        "result_max_ms": round(samples[-1], 3) if samples else 0.0,
        "result_total_ms": round(sum(samples), 1),
        "pump_ms": round(pump_ms, 3),
        "paint_ms": round(paint_ms, 3),
        "over_100ms": sum(1 for x in samples if x > 100.0),
        "progress_widgets": 0,  # delegate 绘制，无子控件（与 bench_g70_ui 口径一致）
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=500)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args()
    out = run(max(1, args.rows))
    text = json.dumps(out, ensure_ascii=False, indent=2)
    print(text)
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
