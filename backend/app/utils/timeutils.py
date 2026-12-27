"""Time helpers shared by the services layer.

Everything the API stores or returns is UTC ISO-8601 to the second, so that
timestamps sort as strings and read identically in logs and in the interface.
"""

from __future__ import annotations

from datetime import datetime, timezone


def utc_now_iso() -> str:
    """Current UTC time as an ISO-8601 string, seconds precision."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def seconds_since(iso: str | None) -> int | None:
    """Age of an ISO timestamp in seconds, or None if it cannot be parsed."""
    if not iso:
        return None
    try:
        return int((datetime.now(timezone.utc) - datetime.fromisoformat(iso)).total_seconds())
    except ValueError:
        return None
