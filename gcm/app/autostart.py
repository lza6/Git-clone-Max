"""G49-6 开机自启（Windows 任务计划）真实写入。

说明：v7.8 之前设置页/托盘只有「开机自启」勾选 UI 与联动，从未真正写
任务计划（schtasks）。本模块补齐真实写入：
- set_autostart(enabled, minimized)：schtasks /Create|/Delete（幂等，/F 覆盖）
- 自启命令 = <可执行入口> + 可选 --minimized（start_minimized 开启时）
- 非 Windows / schtasks 缺失：返回 (False, 原因)，绝不抛异常（CI 三平台安全）
- 测试经 mock subprocess 断言命令含 --minimized；真实写入留给用户显式勾选
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

TASK_NAME = "Git-clone-Max"
#: 禁用成功的文案（首次删除与幂等删除共用，单一字面量）
_MSG_DISABLED = "已移除开机自启任务计划"


def launch_command(minimized: bool = False) -> list[str]:
    """返回自启入口命令行（list，便于断言/执行）。

    - 打包（frozen）：sys.executable（Git-clone-Max.exe）
    - 源码：python -m gcm（避免依赖 .venv/Scripts/python 具体路径）
    源码模式下 from __main__ import main 可保持入口一致。
    """
    if getattr(sys, "frozen", False):
        cmd = [str(Path(sys.executable).resolve())]
    else:
        cmd = [sys.executable, "-m", "gcm"]
    if minimized:
        cmd.append("--minimized")
    return cmd


def _quote_cmd(cmd: list[str]) -> str:
    """Windows 命令行引号化；首项可执行文件必须引号包裹。"""
    parts = [f'"{c}"' for c in cmd]
    return " ".join(parts)


def _console_encoding() -> str:
    """G66-13：取 schtasks 等 Windows 控制台程序的实际输出编码。

    教训：不是所有 Windows 自带工具都输出 UTF-8。实测中文 Windows 上
    ``schtasks`` 稳定输出 **GBK**（cp936），若一律按 utf-8 解码，
    用户可见的失败提示会从「错误: 系统找不到指定的文件。」退化成一片乱码。

    G67-4 修正：**不要用 `locale.getpreferredencoding()`** —— 它会被 PEP 540
    （`PYTHONUTF8=1` / UTF-8 模式）改写为 `utf-8`，于是同一个程序在不同环境变量下
    解码结果不同，schtasks 又会变回乱码（实测 `PYTHONUTF8=1` 时返回 `utf-8`）。
    改为直接问系统 ANSI 代码页：`kernel32.GetACP()` → `cp936`。
    这与 `CreateProcess` 实际使用的代码页严格一致，且不受 locale/UTF-8 模式影响。

    回退：Windows 上取不到 ACP → ``mbcs``；其它平台 → ``utf-8``
    （``mbcs`` 是 Windows 专有 codec，在 POSIX 上查表会 LookupError）。
    """
    if os.name != "nt":
        return "utf-8"
    try:
        import ctypes
        acp = int(ctypes.windll.kernel32.GetACP())
        if acp > 0:
            return f"cp{acp}"
    except Exception:  # noqa: BLE001
        pass
    try:
        import locale
        enc = locale.getpreferredencoding(False)
        if enc:
            return enc
    except Exception:  # noqa: BLE001
        pass
    return "mbcs"


def set_autostart(enabled: bool, minimized: bool = False) -> tuple[bool, str]:
    """写入/删除 Windows 任务计划（登录时启动一次，限权限）。

    返回 (是否成功, 提示文案)。任何异常都不上抛（调用方 UI 仅展示提示）。
    """
    if os.name != "nt":
        return False, "开机自启仅支持 Windows 任务计划（当前平台跳过）"
    try:
        if enabled:
            tr_cmd = _quote_cmd(launch_command(minimized=minimized))
            # /SC ONLOGON 登录时启动一次；/RL LIMITED 最低权限；/F 覆盖已有
            cmd = ["schtasks", "/Create", "/F", "/TN", TASK_NAME,
                   "/TR", tr_cmd, "/SC", "ONLOGON", "/RL", "LIMITED"]
        else:
            cmd = ["schtasks", "/Delete", "/F", "/TN", TASK_NAME]
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding=_console_encoding(), errors="replace",
                           timeout=30)
        if r.returncode == 0:
            return True, ("已写入开机自启任务计划" if enabled else _MSG_DISABLED)
        if not enabled:
            # 幂等删除：任务本就不存在（组策略清理 / 换了用户配置）时 /Delete 返回
            # 非 0，但目标状态已达成。/Query 确认不存在 → 视为成功。
            q = subprocess.run(["schtasks", "/Query", "/TN", TASK_NAME],
                               capture_output=True, text=True,
                               encoding=_console_encoding(), errors="replace",
                               timeout=15)
            if q.returncode != 0:
                # 终态一致即为成功；复用成功文案（不新增字面量）
                return True, _MSG_DISABLED
        detail = (r.stderr or r.stdout or "").strip()[:200]
        return False, f"任务计划操作失败（rc={r.returncode}）：{detail}"
    except FileNotFoundError:
        return False, "未找到 schtasks（任务计划工具不可用）"
    except Exception as e:  # noqa: BLE001
        return False, f"任务计划操作异常：{e}"


def autostart_enabled() -> bool:
    """查询任务计划是否存在（GUI 初始化回填勾选态）。失败保守返回 False。"""
    if os.name != "nt":
        return False
    try:
        r = subprocess.run(
            ["schtasks", "/Query", "/TN", TASK_NAME],
            capture_output=True, text=True,
            encoding=_console_encoding(), errors="replace", timeout=15)
        return r.returncode == 0
    except Exception:  # noqa: BLE001
        return False
