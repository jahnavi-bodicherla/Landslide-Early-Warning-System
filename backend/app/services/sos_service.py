"""SOS emergency communication — simulated.

No SMS, email or messaging provider is contacted, and none is configured. This
module models what an emergency dispatch would look like so the response
workflow can be demonstrated end to end:

    GENERATED → SENT → RECEIVED → ACKNOWLEDGED → RESPONSE INITIATED → RESOLVED

Delivery to each recipient group is simulated, including the short delay before
a "received" receipt comes back. Acknowledgement, response and resolution are
human actions and stay manual — that is the part a real control room does.

To make this real, implement `dispatch()` against a messaging provider and keep
the same record shape. Nothing else in the system changes.
"""

from __future__ import annotations

import itertools
from datetime import datetime, timezone

from ..utils.timeutils import utc_now_iso

_counter = itertools.count(1)

# Delivery receipts arrive a few seconds after dispatch so the demo shows the
# transition rather than jumping straight to "received".
DELIVERY_DELAY_SECONDS = 4

RECIPIENT_GROUPS = [
    {
        "id": "residents",
        "name": "Local Residents",
        "channel": "Community siren and SMS cascade (simulated)",
        "detail": "Households in the run-out zone below the monitored slope",
    },
    {
        "id": "police",
        "name": "Local Police Station",
        "channel": "Control room message (simulated)",
        "detail": "Nearest police station for road closure and crowd control",
    },
    {
        "id": "ddma",
        "name": "Disaster Management Team",
        "channel": "District emergency operations centre (simulated)",
        "detail": "District disaster management authority and response teams",
    },
]

STATUS_ORDER = [
    "GENERATED",
    "SENT",
    "RECEIVED",
    "ACKNOWLEDGED",
    "RESPONSE_INITIATED",
    "RESOLVED",
]


def new_sos_id() -> str:
    return f"SOS-{datetime.now(timezone.utc):%Y%m%d}-{next(_counter):04d}"


def compose_message(location: dict, assessment: dict, contributors: list[str]) -> str:
    """The text a recipient would see. Plain, short, and specific."""
    lines = [
        f"{assessment['risk_level']} LANDSLIDE WARNING",
        "",
        f"Location: {location['name']}",
        f"State: {location['state']}",
        f"Risk: {assessment['risk_score']}/100",
        f"Level: {assessment['risk_level']}",
        "",
        "Key contributors:",
    ]
    lines += [f"- {c}" for c in contributors]
    lines += [
        "",
        "Recommended action:",
        assessment.get("recommended_action", "Follow local disaster-management protocols."),
        "",
        "Issued by the NER Landslide Early Warning System (prototype).",
        "This is a simulated message. No emergency service has been contacted.",
    ]
    return "\n".join(lines)


def build_sos(location: dict, assessment: dict, alert: dict | None = None) -> dict:
    """Create an SOS in GENERATED state and immediately mark it dispatched."""
    now = utc_now_iso()
    # The message quotes the conditions in plain language, because a recipient
    # needs to know what is happening on the hillside, not percentages.
    conditions = assessment.get("triggered_conditions", [])
    contributors = conditions[:5] or [c["label"] for c in assessment.get("contributors", [])[:4]]
    # The weighted list is kept alongside for the interface.
    weights = [
        {"label": c["label"], "percent": c["percent"]}
        for c in assessment.get("contributors", [])[:5]
    ]

    sos = {
        "id": new_sos_id(),
        "alert_id": alert["id"] if alert else None,
        "location_id": location["id"],
        "location_name": location["name"],
        "state": location["state"],
        "district": location.get("district"),
        "lat": location["lat"],
        "lon": location["lon"],
        "risk_score": assessment["risk_score"],
        "risk_level": assessment["risk_level"],
        "key_contributors": contributors,
        "contributor_weights": weights,
        "triggered_conditions": conditions,
        "recommended_action": assessment.get("recommended_action"),
        "population_exposed": location.get("vulnerability", {}).get("population_exposed"),
        "message": compose_message(location, assessment, contributors),
        "status": "SENT",
        "is_simulation": True,
        "simulation_notice": (
            "Simulated emergency communication. No SMS, email or messaging service "
            "is contacted by this prototype."
        ),
        "created_at": now,
        "sent_at": now,
        "updated_at": now,
        "resolved_at": None,
        "recipients": [
            {
                **group,
                "delivery_status": "SENT",
                "sent_at": now,
                "received_at": None,
                "acknowledged_at": None,
                "acknowledged_by": None,
                "response_at": None,
                "resolved_at": None,
            }
            for group in RECIPIENT_GROUPS
        ],
        "timeline": [
            {
                "at": now,
                "event": f"{assessment['risk_level']} risk detected at {assessment['risk_score']}/100",
            },
            {"at": now, "event": "SOS generated"},
        ],
    }
    for group in RECIPIENT_GROUPS:
        sos["timeline"].append(
            {"at": now, "event": f"{group['name']} notified (simulated)"}
        )
    return sos


def append_event(sos: dict, event: str) -> dict:
    sos.setdefault("timeline", []).append({"at": utc_now_iso(), "event": event})
    sos["updated_at"] = utc_now_iso()
    return sos


def _targets(sos: dict, recipient: str | None) -> list[dict]:
    if not recipient:
        return sos["recipients"]
    return [r for r in sos["recipients"] if r["id"] == recipient or r["name"] == recipient]


def derive_status(sos: dict) -> str:
    """Overall status is the furthest stage any recipient has reached, except
    RESOLVED, which requires every recipient to be closed out."""
    recipients = sos["recipients"]
    if recipients and all(r["resolved_at"] for r in recipients):
        return "RESOLVED"
    if any(r["response_at"] for r in recipients):
        return "RESPONSE_INITIATED"
    if any(r["acknowledged_at"] for r in recipients):
        return "ACKNOWLEDGED"
    if any(r["received_at"] for r in recipients):
        return "RECEIVED"
    return "SENT"


def mark_received(sos: dict, recipient: str | None = None) -> dict:
    now = utc_now_iso()
    for target in _targets(sos, recipient):
        if target["received_at"]:
            continue
        target["received_at"] = now
        target["delivery_status"] = "RECEIVED"
        append_event(sos, f"{target['name']} received the alert (simulated delivery receipt)")
    sos["status"] = derive_status(sos)
    return sos


def mark_acknowledged(sos: dict, recipient: str | None, actor: str, note: str | None = None) -> dict:
    now = utc_now_iso()
    for target in _targets(sos, recipient):
        if not target["received_at"]:
            target["received_at"] = now
            target["delivery_status"] = "RECEIVED"
        if target["acknowledged_at"]:
            continue
        target["acknowledged_at"] = now
        target["acknowledged_by"] = actor
        target["delivery_status"] = "ACKNOWLEDGED"
        append_event(sos, f"{target['name']} acknowledged the alert — {actor}")
    if note:
        append_event(sos, f"Note: {note}")
    sos["status"] = derive_status(sos)
    return sos


def mark_response(sos: dict, recipient: str | None, actor: str, note: str | None = None) -> dict:
    now = utc_now_iso()
    for target in _targets(sos, recipient):
        if not target["acknowledged_at"]:
            target["acknowledged_at"] = now
            target["acknowledged_by"] = actor
        if target["response_at"]:
            continue
        target["response_at"] = now
        target["delivery_status"] = "RESPONSE_INITIATED"
        append_event(
            sos,
            f"{target['name']} initiated response — {note or 'team dispatched to the site'} "
            "(prototype workflow action)",
        )
    sos["status"] = derive_status(sos)
    return sos


def mark_resolved(sos: dict, actor: str, note: str | None = None) -> dict:
    now = utc_now_iso()
    for target in sos["recipients"]:
        target["resolved_at"] = now
        target["delivery_status"] = "RESOLVED"
    sos["resolved_at"] = now
    append_event(sos, f"Incident resolved by {actor}")
    if note:
        append_event(sos, f"Closing note: {note}")
    sos["status"] = "RESOLVED"
    return sos


def pending_delivery(sos: dict) -> bool:
    """True when the simulated delivery receipt for this SOS is now due."""
    if sos["status"] != "SENT":
        return False
    sent = datetime.fromisoformat(sos["sent_at"])
    return (datetime.now(timezone.utc) - sent).total_seconds() >= DELIVERY_DELAY_SECONDS
