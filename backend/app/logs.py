"""Structured JSON logs with rotation and redaction."""

import json
import logging
import re
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler

from .config import Config

_PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[email]"),
    (
        re.compile(
            r"(?i)\b(authorization|api[-_ ]?key|apikey|token|secret|password)"
            r"(\"?\s*[:=]\s*\"?)(?:bearer\s+)?[^\s\"'&,}]+"
        ),
        r"\1\2[redacted]",
    ),
    (re.compile(r"(?i)\bbearer\s+[\w.~+/-]+=*"), "Bearer [redacted]"),
]


def redact(text: str) -> str:
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "source": record.name,
            "message": redact(record.getMessage()),
        }
        if record.exc_info:
            entry["error"] = redact(self.formatException(record.exc_info))
        return json.dumps(entry, ensure_ascii=False)


def setup_logging(config: Config) -> logging.Logger:
    """At most about 8 MB of logs are ever kept."""
    config.ensure_dirs()
    handler = RotatingFileHandler(
        config.log_dir / "almanac.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("almanac")
    for old in logger.handlers[:]:
        logger.removeHandler(old)
        old.close()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
