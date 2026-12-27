"""Redact cookies, tokens, and passwords from logs and API payloads."""

from __future__ import annotations

import logging
import re
from typing import Any

_COOKIE_PAIR = re.compile(
    r"(?i)\b("
    r"SAPISID|HSID|SSID|APISID|SID|SIDCC|LSID|"
    r"__Secure-[13]PSID|__Secure-[13]PAPISID|__Secure-[13]PSIDCC|"
    r"LOGIN_INFO|ACCOUNT_CHOOSER|__Host-GAPS|"
    r"cookie"
    r")\s*=\s*[^;\s,]+"
)
_COOKIE_HEADER = re.compile(r"(?i)(cookie\s*[:=]\s*)([^\n]+)")
_BEARER = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-+=/]+")
_TOKEN_FIELD = re.compile(
    r'(?i)("?(?:music_assistant_token|access_token|token|password|authorization)"?\s*[:=]\s*"?)([^"\s,}]+)'
)
_LONG_SECRET = re.compile(r"\b[A-Za-z0-9_\-]{32,}\b")

REDACTED = "[redacted]"


def redact_text(value: str) -> str:
    """Return a copy of value with secrets replaced."""
    if not value:
        return value
    redacted = _COOKIE_HEADER.sub(rf"\1{REDACTED}", value)
    redacted = _COOKIE_PAIR.sub(lambda m: f"{m.group(1)}={REDACTED}", redacted)
    redacted = _BEARER.sub(rf"\1{REDACTED}", redacted)
    redacted = _TOKEN_FIELD.sub(rf"\1{REDACTED}", redacted)
    return redacted


def redact_obj(value: Any) -> Any:
    """Recursively redact secrets from mappings, sequences, and strings."""
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        cleaned: dict[Any, Any] = {}
        for key, item in value.items():
            key_l = str(key).lower()
            if key_l in {
                "cookie",
                "cookies",
                "cookie_header",
                "music_assistant_token",
                "token",
                "password",
                "authorization",
                "access_token",
            }:
                cleaned[key] = REDACTED
            else:
                cleaned[key] = redact_obj(item)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [redact_obj(item) for item in value]
    return value


class RedactingFilter(logging.Filter):
    """Logging filter that strips secrets from every record."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except (TypeError, ValueError):
            message = str(record.msg)
        record.msg = redact_text(message)
        record.args = ()
        return True


def configure_logging(level: str = "info") -> None:
    """Configure process logging with secret redaction."""
    numeric = getattr(logging, level.upper(), logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
    )
    handler.addFilter(RedactingFilter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(numeric)
    logging.getLogger("aiohttp.access").setLevel(max(numeric, logging.INFO))
