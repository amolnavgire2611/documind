# Author: Amol Navgire
"""Structured JSON logging with correlation IDs."""

from __future__ import annotations

import json
import logging
import sys
import uuid
from typing import Any


class CorrelationIDFilter(logging.Filter):
    """Injects a correlation ID into each log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "correlation_id"):
            record.correlation_id = getattr(_ctx, "correlation_id", "-")
        return True


class JSONFormatter(logging.Formatter):
    """Formats log records as JSON."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": getattr(record, "correlation_id", "-"),
        }
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry)


class _ctx:
    correlation_id: str = "-"


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JSONFormatter())
        handler.addFilter(CorrelationIDFilter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def set_correlation_id(cid: str) -> None:
    _ctx.correlation_id = cid


def generate_correlation_id() -> str:
    return str(uuid.uuid4())