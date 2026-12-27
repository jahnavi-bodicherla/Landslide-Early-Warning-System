"""Central notification feed."""
from __future__ import annotations
import itertools
from ..utils.timeutils import utc_now_iso

_n = itertools.count(1)
ICON = {"SYSTEM": "⚙", "WARNING": "⚠", "EMERGENCY": "🚨", "PUBLIC_ALERT": "📢", "SOS": "🆘",
        "DATA_QUALITY": "📡", "RESPONSE": "🚑", "EMERGENCY_REPORT": "🔴", "COMMUNICATION": "💬"}


def make(kind: str, title: str, detail: str = "", zone_id: str | None = None, incident_id: str | None = None) -> dict:
    return {"id": f"NTF-{next(_n):05d}", "type": kind, "icon": ICON.get(kind, "•"), "title": title,
            "detail": detail, "zone_id": zone_id, "incident_id": incident_id, "at": utc_now_iso(), "read": False}
