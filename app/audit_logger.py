"""Audit logging of AI-related events.

Events are written as JSON Lines (one JSON object per line) with a UTC
timestamp and an event type. Before writing, details are sanitised:

* keys that look like secrets (password, api_key, token, secret, ...) are
  replaced with ``[REDACTED]``;
* string values are passed through PII masking;
* long free text is never logged - callers log lengths, counts and IDs.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from app.privacy import mask_pii

DEFAULT_LOG_PATH = Path("logs/audit.jsonl")
REDACTED = "[REDACTED]"
MAX_VALUE_LENGTH = 200

SENSITIVE_KEY_PARTS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "credential",
    "private_key",
)


class EventType(str, Enum):
    USER_REQUEST_RECEIVED = "USER_REQUEST_RECEIVED"
    PII_MASKED = "PII_MASKED"
    HUMAN_REVIEW_REQUESTED = "HUMAN_REVIEW_REQUESTED"
    HUMAN_REVIEW_RESOLVED = "HUMAN_REVIEW_RESOLVED"
    AI_RESPONSE_GENERATED = "AI_RESPONSE_GENERATED"
    GOVERNANCE_CONTROL_TRIGGERED = "GOVERNANCE_CONTROL_TRIGGERED"


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower().replace("-", "_")
    return any(part in lowered for part in SENSITIVE_KEY_PARTS)


def sanitize(value: Any, key: str = "") -> Any:
    """Recursively remove secrets and PII from a value before logging."""
    if key and _is_sensitive_key(key):
        return REDACTED
    if isinstance(value, dict):
        return {k: sanitize(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize(v) for v in value]
    if isinstance(value, str):
        masked = mask_pii(value).masked_text
        if len(masked) > MAX_VALUE_LENGTH:
            masked = masked[:MAX_VALUE_LENGTH] + "...[TRUNCATED]"
        return masked
    if isinstance(value, Enum):
        return value.value
    return value


class AuditLogger:
    def __init__(self, log_path: str | Path = DEFAULT_LOG_PATH) -> None:
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def log_event(self, event_type: EventType, request_id: str | None = None, **details: Any) -> dict:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": EventType(event_type).value,
            "request_id": request_id,
            "details": sanitize(details),
        }
        line = json.dumps(record, ensure_ascii=False)
        with self._lock, self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
        return record

    def read_events(self) -> list[dict]:
        if not self.log_path.exists():
            return []
        with self.log_path.open(encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def events_of_type(self, event_type: EventType) -> list[dict]:
        wanted = EventType(event_type).value
        return [e for e in self.read_events() if e["event_type"] == wanted]
