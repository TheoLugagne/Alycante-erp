"""Structured RFC 5545 RRULE values for calendar events.

A rule is structured when it uses only ``FREQ``, ``INTERVAL``, ``BYDAY``,
``UNTIL``, and ``COUNT``, with plain weekday codes (``MO``, not ``1MO``).
Richer parts such as ``BYSETPOS`` stay in the raw string.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timezone

FREQ_BY_KEY = {
    "daily": "DAILY",
    "weekly": "WEEKLY",
    "monthly": "MONTHLY",
    "yearly": "YEARLY",
}
KEY_BY_FREQ = {token: key for key, token in FREQ_BY_KEY.items()}
WEEKDAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
STRUCTURED_PARTS = frozenset({"FREQ", "INTERVAL", "BYDAY", "UNTIL", "COUNT"})
_BYDAY_RE = re.compile(
    r"^(?:MO|TU|WE|TH|FR|SA|SU)(?:,(?:MO|TU|WE|TH|FR|SA|SU))*$"
)


def normalize_rrule(value: str | None) -> str | None:
    """Return the RRULE value without a ``RRULE:`` prefix, or ``None``."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text.upper().startswith("RRULE:"):
        text = text.split(":", 1)[1].strip()
    return text or None


def rrule_is_structured(value: str | None) -> bool:
    """Return whether *value* is empty or fully described by the form fields."""
    text = normalize_rrule(value)
    if text is None:
        return True
    parts = _parse_parts(text)
    if parts is None or set(parts) - STRUCTURED_PARTS or "FREQ" not in parts:
        return False
    if parts["FREQ"] not in KEY_BY_FREQ:
        return False
    if "INTERVAL" in parts and _positive_int(parts["INTERVAL"]) is None:
        return False
    if "COUNT" in parts and _positive_int(parts["COUNT"]) is None:
        return False
    if "UNTIL" in parts and "COUNT" in parts:
        return False
    if "BYDAY" in parts and not _BYDAY_RE.fullmatch(parts["BYDAY"]):
        return False
    if "UNTIL" in parts and _parse_until(parts["UNTIL"]) is None:
        return False
    return True


def canonical_byday(value: str | None) -> str | None:
    """Return ``MO,WE`` or ``None``. Raise ``ValueError`` when the list is invalid."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    days = [part.strip().upper() for part in text.split(",") if part.strip()]
    if not days or any(day not in WEEKDAYS for day in days) or len(days) != len(set(days)):
        raise ValueError(text)
    return ",".join(days)


def build_rrule(
    freq: str | None,
    interval: int | None,
    byday: str | None,
    until: datetime | None,
    count: int | None,
) -> str | None:
    """Build a structured RRULE value. ``None`` *freq* clears the rule."""
    if not freq:
        return None
    token = FREQ_BY_KEY[str(freq)]
    parts = [f"FREQ={token}"]
    if interval is not None and int(interval) != 1:
        parts.append(f"INTERVAL={int(interval)}")
    if byday:
        parts.append(f"BYDAY={byday}")
    if until is not None:
        parts.append(f"UNTIL={format_until(until)}")
    elif count is not None:
        parts.append(f"COUNT={int(count)}")
    return ";".join(parts)


def parse_structured_rrule(value: str | None) -> dict[str, object] | None:
    """Map a structured rule onto form fields. ``None`` when the rule is richer."""
    if not rrule_is_structured(value):
        return None
    text = normalize_rrule(value)
    if text is None:
        return {
            "freq": None,
            "interval": None,
            "byday": None,
            "until": None,
            "count": None,
        }
    parts = _parse_parts(text)
    assert parts is not None
    interval = _positive_int(parts["INTERVAL"]) if "INTERVAL" in parts else 1
    return {
        "freq": KEY_BY_FREQ[parts["FREQ"]],
        "interval": interval,
        "byday": parts.get("BYDAY"),
        "until": _parse_until(parts["UNTIL"]) if "UNTIL" in parts else None,
        "count": _positive_int(parts["COUNT"]) if "COUNT" in parts else None,
    }


def format_until(value: datetime) -> str:
    """Format *value* as a UTC ``UNTIL`` token."""
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.strftime("%Y%m%dT%H%M%SZ")


def _parse_parts(text: str) -> dict[str, str] | None:
    parts: dict[str, str] = {}
    for piece in text.split(";"):
        piece = piece.strip()
        if not piece or "=" not in piece:
            return None
        key, raw = piece.split("=", 1)
        key = key.strip().upper()
        raw = raw.strip().upper() if key in {"FREQ", "BYDAY"} else raw.strip()
        if not key or not raw or key in parts:
            return None
        parts[key] = raw
    return parts


def _positive_int(value: str) -> int | None:
    if not value.isdigit():
        return None
    number = int(value)
    if number < 1:
        return None
    return number


def _parse_until(value: str) -> datetime | None:
    text = value.strip().upper()
    if len(text) == 8 and text.isdigit():
        parsed = datetime.strptime(text, "%Y%m%d")
        return parsed
    if text.endswith("Z"):
        text = text[:-1]
    try:
        return datetime.strptime(text, "%Y%m%dT%H%M%S")
    except ValueError:
        return None


def coerce_until(value: datetime | date | str | None) -> datetime | None:
    """Normalize an ``until`` input to a naive or aware datetime."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    raise ValueError(value)
