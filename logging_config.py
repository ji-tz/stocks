"""异步日志机制：每个目标 handler 各用一个 QueueHandler + QueueListener 后台线程。"""

from __future__ import annotations

import atexit
import logging
import os
import queue
import sys
import threading

from logging.handlers import QueueHandler, QueueListener

_lock = threading.Lock()
_listeners: list[QueueListener] = []
_handlers: list[logging.Handler] = []
_configured = False


def _parse_level(raw: str | None, default: int = logging.INFO) -> int:
    if not raw:
        return default
    levels = {
        "CRITICAL": logging.CRITICAL,
        "ERROR": logging.ERROR,
        "WARNING": logging.WARNING,
        "WARN": logging.WARNING,
        "INFO": logging.INFO,
        "DEBUG": logging.DEBUG,
        "NOTSET": logging.NOTSET,
    }
    return levels.get(raw.upper(), default)


def _make_formatter() -> logging.Formatter:
    return logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _make_listener(q: queue.Queue, handler: logging.Handler) -> QueueListener:
    try:
        return QueueListener(q, handler, respect_record_copy=True)
    except TypeError:  # Python < 3.10
        return QueueListener(q, handler)


def setup_logging(
    level: int | str | None = None,
    log_file: str | None = None,
    max_queue_size: int = 10000,
) -> None:
    """幂等安装异步日志：业务线程只入队，后台线程写 stderr/文件。"""
    global _configured
    with _lock:
        if _configured:
            return
        resolved_level = logging.INFO if level is None else _parse_level(str(level))
        formatter = _make_formatter()

        target_handlers: list[logging.Handler] = []
        stream_handler = logging.StreamHandler(sys.stderr)
        stream_handler.setFormatter(formatter)
        stream_handler.setLevel(resolved_level)
        target_handlers.append(stream_handler)

        file_path = log_file if log_file is not None else os.environ.get("STOCKS_LOG_FILE", "")
        if file_path:
            try:
                os.makedirs(os.path.dirname(os.path.abspath(file_path)) or ".", exist_ok=True)
                file_handler = logging.FileHandler(file_path, encoding="utf-8")
                file_handler.setFormatter(formatter)
                file_handler.setLevel(resolved_level)
                target_handlers.append(file_handler)
            except OSError:
                pass  # 文件不可写时退化为仅 stderr，不阻塞业务

        root = logging.getLogger()
        root.setLevel(resolved_level)
        root.handlers.clear()
        for handler in target_handlers:
            q: queue.Queue = queue.Queue(maxsize=max_queue_size)
            queue_handler = QueueHandler(q)
            queue_handler.setLevel(resolved_level)
            root.addHandler(queue_handler)
            listener = _make_listener(q, handler)
            listener.start()
            _listeners.append(listener)
            _handlers.append(handler)
        _configured = True
        atexit.register(shutdown_logging)


def shutdown_logging() -> None:
    """停止所有后台监听线程并清空队列（进程退出时自动调用）。"""
    global _listeners, _handlers, _configured
    with _lock:
        if not _configured:
            return
        for listener in _listeners:
            try:
                listener.stop()
            except Exception:
                pass
        for handler in _handlers:
            try:
                handler.close()
            except Exception:
                pass
        _listeners = []
        _handlers = []
        _configured = False


def get_logger(name: str) -> logging.Logger:
    """获取已配置（或默认）logger。"""
    return logging.getLogger(name)
