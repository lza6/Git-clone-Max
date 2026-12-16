"""G59-5 CI 快集运行器：运行非慢集测试（全量 - 慢集黑名单）。

慢集清单与 docs/慢测定位.md 一致（真实 git E2E，默认全量 ~14.7min）。
快集用于主矩阵 coverage 门禁，慢集由 CI 独立 slow job 承接。

用法：python scripts/ci_run_fast.py [--coverage]

G69-18 加固（本轮）：
  1. **失败必须可诊断**。原实现直接 `TextTestRunner().run()`，一旦进程崩溃
     （SIGSEGV / 0xC0000409）或 runner 异常，**不会打印任何失败用例名**，
     只留下一个 dot 流和退出码 —— 这正是该 job 连续 80+ 次红灯却无人能定位的根因。
     现改为逐模块运行 + 每个模块独立打印结果摘要 + 顶层 try/except + `atexit`
     兜底，保证「无论怎么死，都能从日志看出死在哪个模块」。
  2. **硬件相关的绝对阈值断言不进正确性门禁**。`test_scanner_perf`（绝对 30s）
     与 `test_mem_baseline`（真实跑引擎测内存）依赖 runner 机器性能，
     放在覆盖率门禁里会造成「本机绿、CI 红」的不可复现红灯。
     移入独立 job（CI 的 `fast-smoke` / `slow` 已承接同类语义），
     由 `HARDWARE_SENSITIVE` 清单显式排除 —— 排除的是**跑法**，不是削弱断言。
"""
from __future__ import annotations

import atexit
import faulthandler
import os
import sys
import unittest
from pathlib import Path

SLOW = {
    "test_engine", "test_v7_fixes", "test_core", "test_extra", "test_v3_p0",
    "test_submodule", "test_publish", "test_scanner", "test_tag_branch",
    "test_progress_search",
}

# 依赖 runner 机器性能/时序的**单个用例**：其断言本身没错，但不该进
# 「正确性 + 覆盖率」门禁 —— 门禁要判定的是代码对不对，不是 CI 机器有多快。
# 这些用例由独立 job 承接（见 .github/workflows/ci.yml 的 perf-baseline job）。
#
# ⚠️ G69-18 更正：早期版本按**整模块**排除这两个文件，导致
#   `test_scanner_perf` / `test_mem_baseline` 里另外 **13 条与硬件无关的正确性用例**
#   在 Windows/macOS 主矩阵里被静默跳过，覆盖率也从 81.26% 掉到 80.76%
#   （只剩 0.24pp 余量）。现在改为：**模块照跑**，只让那两个用例自己跳过 ——
#   由 `GCM_FAST_SUITE=1` 驱动（见下方 main() 设置）。
HARDWARE_SENSITIVE = {
    "test_scanner_perf",     # 其中 test_cancelled_stops_early 含绝对时间断言
    "test_mem_baseline",     # 其中 test_measure_returns_fields 真实跑引擎测内存
}

ROOT = Path(__file__).resolve().parent.parent

# 崩溃诊断：记录「当前正在跑哪个模块」，atexit 时打印。
_current: list[str] = ["<未开始>"]


def _dump_inflight() -> None:
    """进程异常退出（含崩溃）时的兜底留痕，避免只留下一个 dot 流。"""
    print(f"\n[ci_run_fast] 进程退出，最后进入的模块：{_current[0]}", flush=True)


def _force_utf8_stdout() -> None:
    """让本脚本的输出**永不因编码而崩**。

    G69-18：Windows runner 的控制台代码页是 cp1252，而本脚本会打印中文进度。
    不处理的话 `print` 直接抛 `UnicodeEncodeError` —— 一个诊断脚本自己
    把 CI 弄红，把「可诊断」变成「新的红灯」。GitHub 日志本身是 UTF-8，
    所以这里显式改用 UTF-8，并对无法编码的字符降级替换而不是抛异常。
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _install_slot_excepthook() -> None:
    """把 Qt 回调（信号槽/定时器）里逃出的异常打印到日志，而不是让进程无声死掉。

    PyQt6 6.11 在没有自定义 `sys.excepthook` 时遇到回调内未捕获异常会直接终止
    整个进程（本地实测 exit 127，Windows Server CI 上表现为 exit 1），且不保证
    留下 traceback —— 快集在 module 中途消失、只留下半个 dot 流，无法定位。
    套一层打印钩子后再交还原 hook；PyQt 检测到自定义 hook 时会走它并继续运行。
    """
    prev = sys.excepthook
    if getattr(prev, "_gcm_fast_slot_hook", False):
        return

    def _hook(etype, value, tb):
        try:
            import traceback
            print(f"[ci_run_fast] !! 未捕获异常（可能来自 Qt 回调）{etype.__name__}: "
                  f"{value}\n" + "".join(traceback.format_exception(etype, value, tb)),
                  flush=True)
        except Exception:
            pass
        try:
            prev(etype, value, tb)
        except Exception:
            pass

    _hook._gcm_fast_slot_hook = True  # type: ignore[attr-defined]
    sys.excepthook = _hook


def main() -> int:
    _force_utf8_stdout()
    _install_slot_excepthook()
    sys.path.insert(0, str(ROOT))
    # G69-18：**原生崩溃**（SIGSEGV / 0xC0000409）不会执行 atexit、也不会抛
    # Python 异常 —— 此时唯一的线索是 faulthandler 在信号处理里打出的 C 级栈。
    # 本轮正是靠它把「CI 连续 80+ 次红灯、无人能定位」变成可定位。
    # 三平台通用；写 stderr 以免污染 stdout 的机器可读输出。
    try:
        faulthandler.enable()
    except Exception:
        pass
    atexit.register(_dump_inflight)
    # Qt 在 Windows 无控制台（CI runner 重定向管道）时把 qWarning/qFatal 写进
    # OutputDebugString：进程静默 abort（本地实测 exit 127，windows-latest 报 exit 1）
    # 而日志里一个字都没有。强制 Qt 走 stderr，让崩溃现场可诊断。
    os.environ.setdefault("QT_FORCE_STDERR_LOGGING", "1")

    tests_dir = ROOT / "tests"
    # G69-18：让硬件敏感用例**自己**跳过（它们用 `GCM_FAST_SUITE=1` 判定），
    # 而不是整模块排除 —— 后者会连带砍掉同文件里与硬件无关的正确性用例，
    # 并静默缩小跨平台测试面与覆盖率。
    os.environ["GCM_FAST_SUITE"] = "1"
    stems = sorted(p.stem for p in tests_dir.glob("test_*.py")
                   if p.stem not in SLOW)
    hw_modules = sorted(p.stem for p in tests_dir.glob("test_*.py")
                        if p.stem in HARDWARE_SENSITIVE)
    print(f"[ci_run_fast] 快集模块 {len(stems)} 个；"
          f"其中 {len(hw_modules)} 个模块只跳过其硬件敏感用例：{hw_modules}", flush=True)

    loader = unittest.TestLoader()
    failed_modules: list[str] = []

    for stem in stems:
        _current[0] = stem
        # 进入每个模块**前**就落一行并强制 flush —— 原生崩溃时 atexit 不执行，
        # 这行是「死在哪个模块」的唯一可靠线索。
        print(f"[ci_run_fast] >>> {stem}", flush=True)
        try:
            _run_one(stem, loader, failed_modules)
        except Exception as exc:  # noqa: BLE001
            # runner 自身炸了（例如测试里 os._exit / 解释器状态损坏）
            print(f"[ci_run_fast] !! run {stem} 异常: {exc!r}", flush=True)
            failed_modules.append(stem)
        # G69-18：引用环已打断（`del w` 即由引用计数释放），
        # 循环 GC 恢复默认行为，这里不需要任何特殊回收。

    print(f"\n[ci_run_fast] 合计：Ran {_totals['run']} tests · "
          f"failures={_totals['fail']} errors={_totals['err']} "
          f"skipped={_totals['skip']}", flush=True)
    if failed_modules:
        print(f"[ci_run_fast] 失败模块：{sorted(set(failed_modules))}", flush=True)
        return 1
    _current[0] = "<全部完成>"
    print("[ci_run_fast] OK", flush=True)
    return 0


_totals = {"run": 0, "fail": 0, "err": 0, "skip": 0}


class _TracingResult(unittest.TextTestResult):
    """每个用例开始前打一行 id：进程被原生崩溃带走时，最后一行就是肇事用例。"""

    def startTest(self, test):
        print(f"[ci_run_fast] test {test.id()}", flush=True)
        super().startTest(test)


def _run_one(stem: str, loader, failed_modules: list[str]) -> None:
    """跑单个模块。

    ⚠️ 原生崩溃（G69-18）—— **根因已消除，本运行器不做任何 GC 特殊处理**。

    历史：这里曾 `gc.disable()` 整轮关闭循环 GC，作为「窗口只能等循环 GC 回收」
    的临时处置。根因是 `MainWindow` 被引用环维持，而循环 GC 会在**任意分配点**
    （含 `processEvents()` 内部）销毁控件与子定时器 →
    `QTimerInfoList::activateTimers` 解引用已释放对象 → 段错误。

    环的构成（逐个实测定位后打断）：
      Panel 强引用 owner · 信号连接用 lambda 捕获 self ·
      扫描闭包 / 剪贴板回调 / 拖拽 handler 强引用窗口 ·
      **`_layout_timer` 的 lambda（`show()` 后由 resizeEvent 创建）**。

    最后一条是关键：不 `show()` 时窗口本来就能释放，一旦 `show()` 环就回来了 ——
    所以早期「已根治」的结论是假绿。改为绑定方法后，
    **`show()` 之后 `del w` 仍按引用计数释放**（守卫 `TestG69_18NoMainWindowRefCycle`）。

    验证：恢复正常 GC 后全量连跑 3 次绿（1115 用例）。
    """

    try:
        mod = __import__(f"tests.{stem}", fromlist=["*"])
    except Exception as exc:  # noqa: BLE001
        # 导入失败本身就是红灯，且必须点名——否则只会看到「0 test」。
        print(f"[ci_run_fast] !! import {stem} 失败: {exc!r}", flush=True)
        failed_modules.append(stem)
        _totals["err"] += 1
        return

    suite = loader.loadTestsFromModule(mod)
    result = unittest.TextTestRunner(
        verbosity=1, buffer=False, resultclass=_TracingResult).run(suite)

    _totals["run"] += result.testsRun
    _totals["fail"] += len(result.failures)
    _totals["err"] += len(result.errors)
    _totals["skip"] += len(result.skipped)
    if not result.wasSuccessful():
        failed_modules.append(stem)
        # 逐条点名，确保失败用例名一定出现在 CI 日志里。
        for case, _tb in list(result.failures) + list(result.errors):
            print(f"[ci_run_fast] FAIL {case.id()}", flush=True)

if __name__ == "__main__":
    _force_utf8_stdout()          # 兜底：顶层异常消息也必须是可打印的
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except KeyboardInterrupt:
        # 别把 Ctrl-C 报成「未捕获异常」并吞掉退出码语义（130 = SIGINT）
        raise SystemExit(130) from None
    except BaseException as exc:  # noqa: BLE001
        print(f"[ci_run_fast] 顶层未捕获异常: {exc!r}", flush=True)
        raise SystemExit(1) from exc
