"""Geo-targeted public safety alert — SIMULATED.

No message is sent through any government, telecom or cell-broadcast system.
Delivery statuses are simulated so the dissemination flow can be demonstrated.
"""
from __future__ import annotations
import itertools
from datetime import datetime, timezone
from ..utils.timeutils import utc_now_iso

_n = itertools.count(1)
NOTICE = "Public warning simulated — geo-targeted simulated alert. Not transmitted through any government or telecom system."


def build(zone: dict, assessment: dict, incident_id: str | None) -> dict:
    now = utc_now_iso()
    area = assessment["impact"]["boundary"]
    town = zone["town"]
    return {
        "id": f"PWA-{datetime.now(timezone.utc):%Y%m%d}-{next(_n):04d}",
        "incident_id": incident_id, "zone_id": zone["id"], "zone_code": zone["code"],
        "severity": "CRITICAL", "state": assessment["state"],
        "headline": "CRITICAL LANDSLIDE WARNING",
        "area": f"{zone['name'].upper()}, {zone['state'].upper()}",
        "area_detail": f"{area['kind']} — ~{area['area_km2']} km² (prototype estimate)",
        "polygon": area["polygon"],
        "message": ("Landslide risk detected in the identified risk zone. Residents are advised to move to "
                    "designated safe areas and follow local authority instructions."),
        "phone": {
            "title": "🚨 CRITICAL DISASTER ALERT",
            "place": f"{town}, {zone['state']}",
            "body": ["High landslide risk has been detected in your area.",
                     "Move away from vulnerable slopes and follow local evacuation instructions.",
                     "Do not return until authorities declare the area safe."],
            "footer": "This is a SIMULATED PUBLIC WARNING.",
        },
        "safe_zones": zone["exposure"]["safe_zones"],
        "source": "Adaptive Landslide Intelligence & Early Response System (prototype)",
        "issued_at": now,
        "delivery_status": "SIMULATED_DELIVERED",
        "recipients_estimate": assessment["impact"]["population_in_reach"] or zone["exposure"]["population_estimate"],
        "recipients_label": "Prototype vulnerability estimate",
        "is_simulation": True, "notice": NOTICE,
    }
