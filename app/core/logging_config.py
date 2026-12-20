"""Configure concise application logging to the console."""

import logging
import json
from datetime import datetime, timezone

from app.core.config import settings


class JsonFormatter(logging.Formatter):
    """Emit machine-readable records without serializing arbitrary request data."""
    def format(self, record: logging.LogRecord) -> str:
        payload = {"timestamp":datetime.now(timezone.utc).isoformat(), "level":record.levelname, "logger":record.name, "message":record.getMessage()}
        if record.exc_info: payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    """Set a consistent root log format using the configured log level."""

    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    if not root.handlers: root.addHandler(handler)
    else:
        for existing in root.handlers: existing.setFormatter(JsonFormatter())
