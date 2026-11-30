"""结构化应用日志（G22-5 / G21-3 依赖）。

- data/app.log，RotatingFileHandler 5MB x 3
- 格式: 时间|级别|模块|版本|线程|消息（可 grep）
- 与 UI 环形日志互不影响；任何失败静默降级（日志不可用不能影响主流程）
"""
from __future__ import annotations

import contextlib
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from ..util.redact import redact

_logger: logging.Logger | None = None

# S-01：进程级默认日志路径。生产入口（__main__）启动时第一件事就是设置它，
# 这样 28 处 `applog.info/warn/error(...)`（全都不传路径）才能真正落盘 ——
# 此前 handler 挂载权交给「调用方传路径」，而生产调用点零传参 → app.log 从未生成。
_default_log_path: str | None = None

# 只有出现这些「可能含凭据」的廉价特征才跑正则；避免每条日志都做 5 次 regex。
_REDACT_HINTS = (
    "://", "authorization", "private-token", "x-auth-token", "x-api-key",
    "job-token", "access_token", "private_token", "token=", "password=",
    "ghp_", "github_pat_", "glpat-", "xoxb-", "xoxp-", "akia", "aiza",
)


class RedactingFormatter(logging.Formatter):
    """日志落盘前统一打码（G72，审查调研 #7）。

    为什么放在 Formatter 而不是各调用点：`app.log` 可能被用户手动发送/被第三方
    采集工具读取；只在诊断包导出时打码无法覆盖这条路径。Formatter 能看到
    **最终格式化后的完整文本**（含 args 与异常堆栈），是最不容易漏的一层。
    """

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        low = text.lower()
        if any(h in low for h in _REDACT_HINTS):
            return redact(text)
        return text


_app_version: str | None = None


def _version() -> str:
    """进程版本（懒加载一次；导入失败不影响日志）。"""
    global _app_version
    if _app_version is None:
        with contextlib.suppress(Exception):
            from gcm import __version__
            _app_version = __version__
        if _app_version is None:
            _app_version = "unknown"
    return _app_version


class _ContextFilter(logging.Filter):
    """给每条记录注入版本字段（字段命名借 OTel Logs Data Model，不引入 OTel）。

    `threadName` 是 LogRecord 原生字段，无需注入 —— 两者合起来让 app.log 的
    每行都能回答「哪个版本、哪个线程」。
    """

    def filter(self, record: logging.LogRecord) -> bool:
        record.gcm_version = _version()
        return True


def set_default_log_path(path: str | Path | None) -> None:
    """设置进程级默认日志路径（S-01）。生产入口在拿到 data_dir 后立即调用。

    幂等：重复设置同一路径无副作用；设为 None 则恢复「不落盘」默认。
    """
    global _default_log_path
    _default_log_path = str(Path(path).resolve()) if path is not None else None


def _default_path() -> str | None:
    return _default_log_path


def get_logger(log_path: str | Path | None = None) -> logging.Logger:
    """获取应用级 logger（单例；文件 handler 惰性挂载）。

    优先级：显式 `log_path` 参数 > `set_default_log_path` 设置的进程默认路径。
    首次调用若未带 path（如某些导入路径先打日志），后续带 path 的调用仍会
    挂上文件 handler——保证「先无文件后有文件」的场景也能落盘。
    """
    global _logger
    if _logger is None:
        logger = logging.getLogger("gcm.app")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        _logger = logger
    if log_path is None:
        log_path = _default_path()
    if log_path is not None:
        # G50-3 多路径：显式给定不同 log_path 时也挂新 handler（避免单例夺吃新路径导致无法落盘）
        _target = str(Path(log_path).resolve())
        has_file_handler = any(
            isinstance(h, RotatingFileHandler)
            and str(Path(h.baseFilename).resolve()) == _target
            for h in _logger.handlers
        )
        if not has_file_handler:
            try:
                Path(log_path).parent.mkdir(parents=True, exist_ok=True)
                fh = RotatingFileHandler(str(log_path), maxBytes=5 * 1024 * 1024,
                                         backupCount=3, encoding="utf-8")
                fh.setFormatter(RedactingFormatter(
                    "%(asctime)s|%(levelname)s|%(name)s|%(gcm_version)s"
                    "|%(threadName)s|%(message)s"))
                fh.addFilter(_ContextFilter())
                _logger.addHandler(fh)
            except Exception:
                pass  # 磁盘不可写等：退化为无文件输出
    return _logger


def info(msg: str, log_path: str | Path | None = None) -> None:
    try:
        get_logger(log_path).info(msg)
    except Exception:
        pass


def warn(msg: str, log_path: str | Path | None = None) -> None:
    try:
        get_logger(log_path).warning(msg)
    except Exception:
        pass


def error(msg: str, log_path: str | Path | None = None) -> None:
    try:
        get_logger(log_path).error(msg)
    except Exception:
        pass


def reset_for_tests() -> None:
    """测试用：重置单例（换临时目录时）。"""
    global _logger, _default_log_path
    if _logger is not None:
        try:
            for h in list(_logger.handlers):
                h.close()
                _logger.removeHandler(h)
        except Exception:
            pass
    _logger = None
    _default_log_path = None
