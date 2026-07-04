"""app/core/logging_config.py — Structured logging setup.

Provides a context-aware formatter and convenience helpers for
configuring the root logger with console + rotating file output.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler

# Use ConcurrentRotatingFileHandler when available (concurrent-log-handler
# package) so multiple gunicorn worker processes don't corrupt the log file
# during rotation.  Fall back to the stdlib RotatingFileHandler for
# single-process environments (development, testing).
try:
    from concurrent_log_handler import ConcurrentRotatingFileHandler as _RotatingHandler
except ImportError:
    _RotatingHandler = RotatingFileHandler  # type: ignore[misc,assignment]


class ContextFormatter(logging.Formatter):
    """Formatter that appends extra context fields to each log line.

    Any ``extra={...}`` kwargs passed to logger calls are rendered as
    ``key=value`` pairs appended after the base message.  Standard
    LogRecord attributes are excluded automatically.
    """

    _STANDARD_ATTRS: frozenset[str] = frozenset({
        'args', 'asctime', 'created', 'exc_info', 'exc_text', 'filename',
        'funcName', 'levelname', 'levelno', 'lineno', 'message', 'module',
        'msecs', 'msg', 'name', 'pathname', 'process', 'processName',
        'relativeCreated', 'stack_info', 'taskName', 'thread', 'threadName',
    })

    def format(self, record: logging.LogRecord) -> str:  # noqa: D102
        base = super().format(record)
        extras = {
            k: v for k, v in record.__dict__.items()
            if k not in self._STANDARD_ATTRS and not k.startswith('_')
        }
        if extras:
            extra_str = ' | '.join(f'{k}={v}' for k, v in extras.items())
            return f'{base} | {extra_str}'
        return base


def setup_logging() -> None:
    """Configure the root logger with console and rotating-file handlers.

    Safe to call multiple times — handlers are only added once.
    """
    formatter = ContextFormatter(
        '%(asctime)s | %(levelname)s | %(name)s | %(message)s'
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    file_handler = _RotatingHandler(
        'app.log',
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding='utf-8',
    )
    file_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    # Avoid duplicate handlers on repeated calls
    if not root_logger.handlers:
        root_logger.addHandler(console_handler)
        root_logger.addHandler(file_handler)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger scoped to *name*."""
    return logging.getLogger(name)
