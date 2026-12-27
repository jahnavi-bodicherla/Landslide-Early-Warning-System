"""Explanation engine: WHY THIS WARNING? and WHY NOT ESCALATED?

Everything is phrased as contributing signals and model-associated factors.
Nothing here is causal proof.
"""

from __future__ import annotations

from .states import RANK, STATES

NEXT_NEEDED = {
    "STABLE": "any one abnormal signal",
    "WATCH": "a second independent evidence group",
    "PREPARE": "rainfall, wetness and ground movement together, from independent sources",
    "EVACUATE": "sustained acceleration of ground movement",
}


def build(zone: dict, reading: dict, prox: dict, trig: dict, fused: dict) -> dict:
    state = fused["state"]
    sig = trig["signals"]
    contributing = [
        {"signal": "24 h rainfall", "proximity": prox["rainfall"], "detail": f"{reading['rainfall_24h']} mm vs site trigger {zone['thresholds']['rainfall_24h']} mm"},
        {"signal": "Soil wetness", "proximity": prox["wetness"], "detail": f"{reading['soil_moisture']}% vs site trigger {zone['thresholds']['soil_moisture']}%"},
        {"signal": "Ground displacement rate", "proximity": prox["deformation"], "detail": f"{reading['displacement_velocity']} mm/h vs {zone['thresholds']['displacement_velocity']} mm/h (simulated deformation sensor)"},
        {"signal": "Movement acceleration", "proximity": prox["acceleration"], "detail": f"{reading['displacement_acceleration']} mm/h² (simulated)"},
        {"signal": "Slope susceptibility", "proximity": round(zone["susceptibility"]["index"] * 100, 1), "detail": f"{zone['susceptibility']['class']} — {zone['geology'].lower()}, {zone['slope_deg']}° slope"},
    ]
    contributing.sort(key=lambda c: -c["proximity"])
    history = "HIGH" if zone.get("historical_events", 0) >= 2 else "PRESENT" if zone.get("previous_landslide") else "NONE RECORDED"

    parts = []
    if sig["rainfall_anomaly"]["confirmed"]:
        parts.append("intense recent rainfall" if reading["rainfall_24h"] > zone["thresholds"]["rainfall_24h"] else "above-normal rainfall")
    if sig["wetness_increase"]["confirmed"]:
        parts.append("has pushed soil wetness close to saturation" if parts else "soil wetness is close to saturation")
    move = ""
    if sig["acceleration_detected"]["confirmed"]:
        move = "while ground displacement is accelerating"
    elif sig["deformation_anomaly"]["confirmed"]:
        move = "and the slope is moving faster than its site trigger"
    where = f"on a {zone['susceptibility']['class'].lower()}-susceptibility slope"
    if parts or move:
        sentence = f"Risk is {'escalating' if RANK[state] >= 2 else 'elevated'} because " + " ".join(parts) + (f" {move}" if move else "") + f" {where}."
    else:
        sentence = f"No signal has crossed its site-specific trigger; the site remains {state.lower()}."
    sentence = sentence.replace("because  ", "because ").replace("  ", " ")

    checklist = [{"signal": v["label"], "confirmed": v["confirmed"], "raw": v["raw"],
                  "available": v["available"], "suppressed": v["suppressed"], "proximity": v["proximity"]}
                 for v in sig.values()]
    negative = None
    if state != "EMERGENCY":
        missing = [c["signal"] for c in checklist if not c["confirmed"]]
        why = f"Required multi-signal evidence has not been reached — escalation beyond {state} needs {NEXT_NEEDED[state]}."
        if fused["guard_active"]:
            why = fused["guard_note"] + " " + why
        suppressed = [c["signal"] for c in checklist if c["suppressed"]]
        if suppressed:
            why += f" Excluded as a likely sensor anomaly: {', '.join(suppressed)}."
        negative = {"title": f"Why is this location still {state}?", "checklist": checklist, "missing": missing, "reason": why}

    return {
        "title": "Why this warning?" if RANK[state] >= 1 else "Current assessment",
        "sentence": sentence,
        "contributing_signals": contributing,
        "historical_landslide": history,
        "model_factors": trig["rf"]["contributors"][:6],
        "positive": {"checklist": checklist, "confirmation": fused["confirmation_reason"]},
        "negative": negative,
        "wording_note": "Contributing signals and model-associated factors — evidence for the current assessment, not proof of cause.",
    }
