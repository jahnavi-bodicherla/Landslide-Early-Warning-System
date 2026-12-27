"""Communication facade. The ONLY module that routes outbound communication.

Everything here is simulated. If a real telephony or SMS provider is added, it
plugs in behind `dispatch_call()` / `dispatch_message()` and nothing else in
the system changes. Communication logic is kept apart from the risk engine.
"""
from __future__ import annotations
from . import call_simulation, message_simulation

PROVIDER = "SIMULATED"  # no real provider configured


def dispatch_call(authority: str, no_signal: bool) -> dict:
    return call_simulation.start(authority, no_signal)


def dispatch_message(zone: dict, text: str | None, recipient: str) -> dict:
    return message_simulation.send(message_simulation.compose(zone, text, recipient))


def status() -> dict:
    return {"provider": PROVIDER, "telephony": "SIMULATED", "sms": "SIMULATED",
            "notice": "No real call, SMS or messaging provider is configured."}
