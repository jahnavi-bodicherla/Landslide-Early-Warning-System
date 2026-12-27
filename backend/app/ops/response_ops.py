"""Response operations — SIMULATED teams.

Teams advance DISPATCHED -> RESPONDING -> ON_SCENE on a timer (the background
ticker), and are COMPLETED when the incident is resolved.
"""
from __future__ import annotations
from datetime import datetime, timezone
from ..utils.timeutils import utc_now_iso

TYPES = ["Police", "Disaster Management", "Medical", "Search & Rescue", "Local Administration"]
STATE_CODE = {"Sikkim": "SK", "Arunachal Pradesh": "AR", "Assam": "AS", "Meghalaya": "ML",
              "Manipur": "MN", "Mizoram": "MZ", "Nagaland": "NL", "Tripura": "TR"}
PROGRESS = [("DISPATCHED", "RESPONDING", 6), ("RESPONDING", "ON_SCENE", 12)]


def build_teams() -> list[dict]:
    teams = []
    for state, code in STATE_CODE.items():
        for t in TYPES:
            for n in (1, 2):
                teams.append({"id": f"{code}-{''.join(w[0] for w in t.split()).upper()}-{n}",
                              "name": f"{state} {t} unit {n}", "type": t, "state": state,
                              "status": "AVAILABLE", "incident_id": None, "zone_id": None,
                              "updated_at": utc_now_iso(), "is_simulation": True})
    return teams


def advance(teams: list[dict]) -> list[dict]:
    """Move dispatched teams forward; return the ones that changed."""
    changed, now = [], datetime.now(timezone.utc)
    for tm in teams:
        for frm, to, secs in PROGRESS:
            if tm["status"] == frm and (now - datetime.fromisoformat(tm["updated_at"])).total_seconds() >= secs:
                tm["status"], tm["updated_at"] = to, utc_now_iso()
                changed.append(tm)
                break
    return changed
