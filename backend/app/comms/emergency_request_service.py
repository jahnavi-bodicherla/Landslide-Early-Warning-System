"""Emergency request entity — the record every call, message and report shares."""
from __future__ import annotations
import itertools
from datetime import datetime, timezone
from ..utils.timeutils import utc_now_iso

_n = itertools.count(1)
TYPES = ["Accident", "Person trapped", "Road blocked", "Building damage", "Medical emergency",
         "Landslide occurrence", "Fallen trees", "Communication emergency", "Other"]
SEVERITIES = ["LOW", "MODERATE", "HIGH", "CRITICAL"]


def new(zone: dict, risk_state: str, incident_id: str | None, *, incident_type: str = "Possible landslide emergency",
        description: str = "", severity: str = "CRITICAL", reporter: str = "Simulated resident", channel: str = "APP") -> dict:
    now = utc_now_iso()
    return {
        "id": f"EMR-{datetime.now(timezone.utc):%Y%m%d}-{next(_n):04d}",
        "incident_id": incident_id, "location_id": zone["id"], "zone_code": zone["code"],
        "zone_name": zone["name"], "state": zone["state"], "district": zone["district"],
        "incident_type": incident_type, "description": description,
        "severity": severity if severity in SEVERITIES else "HIGH",
        "timestamp": now, "risk_state": risk_state, "reporter": reporter, "channel": channel,
        "location": None, "call": None, "message": None,
        "call_status": None, "message_status": None, "location_status": "LOCATION_READY",
        "acknowledgement_status": "PENDING", "response_status": "NOT_STARTED", "resolution_status": "OPEN",
        "status": "NEW", "timeline": [{"at": now, "event": "Resident emergency request created"}],
        "is_simulation": True,
        "notice": "Simulated emergency communication. No call, SMS or authority contact is made by this prototype.",
    }


def event(req: dict, text: str) -> None:
    req["timeline"].append({"at": utc_now_iso(), "event": text})
