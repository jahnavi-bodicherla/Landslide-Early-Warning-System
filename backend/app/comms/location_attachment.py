"""Location attachment for emergency requests.

The prototype does NOT trace anyone's phone. It attaches the coordinates of the
simulated monitoring zone the request is associated with. A real deployment
would attach device location only with the user's explicit permission.
"""
from __future__ import annotations
from ..utils.timeutils import utc_now_iso


def attach(zone: dict, risk_state: str, incident_id: str | None) -> dict:
    nearest = min(zone["exposure"]["settlements"], key=lambda s: s["distance_km"]) if zone["exposure"]["settlements"] else None
    return {
        "status": "LOCATION_ATTACHED",
        "lat": zone["lat"], "lon": zone["lon"],
        "zone_id": zone["id"], "zone_code": zone["code"],
        "place": f"{zone['name']}, {zone['district']}, {zone['state']}",
        "nearest_landmark": nearest["name"] if nearest else zone["town"],
        "risk_state": risk_state, "incident_id": incident_id,
        "attached_at": utc_now_iso(),
        "source": "SIMULATED MONITORING ZONE",
        "notice": "Location attached to simulated emergency request (prototype zone coordinates). No device tracking is performed.",
    }
