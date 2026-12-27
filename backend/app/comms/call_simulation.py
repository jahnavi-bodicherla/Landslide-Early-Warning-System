"""Simulated emergency call. No telephony integration exists; no call is placed.

States: CALL_INITIATED -> CONNECTING -> CONNECTED_SIMULATED -> AUTHORITY_RECEIVED
        -> RESPONSE_DISPATCHED, or CONNECTING -> CALL_FAILED (NO_SIGNAL) with the
        message fallback offered immediately.
"""
from __future__ import annotations
from datetime import datetime, timezone
from ..utils.timeutils import utc_now_iso

AUTHORITIES = ["Police / Local Emergency", "Disaster Response", "Medical Emergency",
               "Search & Rescue", "Local Administration"]
FLOW = [("CALL_INITIATED", "CONNECTING", 1.5), ("CONNECTING", "CONNECTED_SIMULATED", 2.5),
        ("CONNECTED_SIMULATED", "AUTHORITY_RECEIVED", 3.0), ("AUTHORITY_RECEIVED", "RESPONSE_DISPATCHED", 4.0)]
EVENT = {"CONNECTING": "Connecting to authority — simulated",
         "CONNECTED_SIMULATED": "Authority connection simulated",
         "AUTHORITY_RECEIVED": "Emergency request received by authority — simulated",
         "RESPONSE_DISPATCHED": "Response team notified — simulated",
         "CALL_FAILED": "Call failed — no signal. Message fallback offered."}


def start(authority: str, no_signal: bool) -> dict:
    return {"authority": authority if authority in AUTHORITIES else AUTHORITIES[0],
            "status": "CALL_INITIATED", "no_signal": bool(no_signal), "failure_reason": None,
            "fallback_offered": False, "updated_at": utc_now_iso(), "label": "SIMULATED EMERGENCY CALL"}


def advance(call: dict) -> str | None:
    """Advance one step if due. Returns the new status, or None."""
    elapsed = (datetime.now(timezone.utc) - datetime.fromisoformat(call["updated_at"])).total_seconds()
    for frm, to, secs in FLOW:
        if call["status"] == frm and elapsed >= secs:
            if frm == "CONNECTING" and call["no_signal"]:
                call.update(status="CALL_FAILED", failure_reason="NO_SIGNAL", fallback_offered=True, updated_at=utc_now_iso())
                return "CALL_FAILED"
            call.update(status=to, updated_at=utc_now_iso())
            return to
    return None


def fail(call: dict, reason: str = "NO_SIGNAL") -> dict:
    call.update(status="CALL_FAILED", failure_reason=reason, fallback_offered=True, updated_at=utc_now_iso())
    return call
