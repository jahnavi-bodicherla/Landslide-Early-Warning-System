"""Simulated emergency message. No SMS or messaging provider is contacted.

MESSAGE_COMPOSED -> LOCATION_ATTACHED -> MESSAGE_SENT -> DELIVERED (simulated receipt)
-> ACKNOWLEDGED -> RESPONSE_INITIATED -> RESOLVED
"""
from __future__ import annotations
from datetime import datetime, timezone
from ..utils.timeutils import utc_now_iso

DELIVERY_SECONDS = 2.5


def default_text(zone: dict, incident_type: str = "Possible landslide emergency") -> str:
    return (f"Emergency reported near {zone['name']}, {zone['state']}.\n"
            f"{incident_type}.\nImmediate assistance required.\n"
            "Please dispatch appropriate response support.")


def compose(zone: dict, text: str | None, recipient: str) -> dict:
    return {"status": "MESSAGE_COMPOSED", "text": text or default_text(zone), "recipient": recipient,
            "sent_at": None, "delivered_at": None, "updated_at": utc_now_iso(),
            "label": "SIMULATED EMERGENCY MESSAGE"}


def send(msg: dict) -> dict:
    msg.update(status="MESSAGE_SENT", sent_at=utc_now_iso(), updated_at=utc_now_iso())
    return msg


def advance(msg: dict) -> str | None:
    if msg["status"] == "MESSAGE_SENT":
        if (datetime.now(timezone.utc) - datetime.fromisoformat(msg["updated_at"])).total_seconds() >= DELIVERY_SECONDS:
            msg.update(status="DELIVERED", delivered_at=utc_now_iso(), updated_at=utc_now_iso())
            return "DELIVERED"
    return None


def deliver_now(msg: dict) -> dict:
    if msg["status"] == "MESSAGE_SENT":
        msg.update(status="DELIVERED", delivered_at=utc_now_iso(), updated_at=utc_now_iso())
    return msg
