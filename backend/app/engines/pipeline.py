"""The assessment pipeline, in the order the architecture describes:

  data quality -> feature processing -> susceptibility (A) + trigger (B)
  -> risk fusion -> multi-signal confirmation -> risk state
  -> confidence -> explanation -> escalation window -> impact

Every page, the simulated sensor feed, the scenario lab and the demo all call
this one function. There is no second assessment path.
"""

from __future__ import annotations

from ..utils.timeutils import utc_now_iso
from . import anomaly, confidence, explain, fusion, impact, leadtime, trigger
from .states import MEANING, RANK, legacy_band


def _trend(prev: dict | None, state: str, score: int) -> dict:
    if not prev:
        return {"direction": "STEADY", "label": "→ Steady", "delta": 0}
    d_state = RANK[state] - RANK[prev["state"]]
    delta = score - prev["fused"]["score"]
    if d_state >= 2 or delta >= 18:
        return {"direction": "ESCALATING_RAPIDLY", "label": "↑ Escalating rapidly", "delta": delta}
    if d_state >= 1 or delta >= 6:
        return {"direction": "ESCALATING", "label": "↑ Escalating", "delta": delta}
    if d_state <= -1 or delta <= -6:
        return {"direction": "EASING", "label": "↓ Easing", "delta": delta}
    return {"direction": "STEADY", "label": "→ Steady", "delta": delta}


def parameter_trends(recent: list[dict]) -> dict:
    """Rate of change for the dynamic signals over the last few readings."""
    if len(recent) < 2:
        return {}
    out = {}
    first, last = recent[max(0, len(recent) - 5)], recent[-1]
    hours = max(last.get("simulated_hours", 0) - first.get("simulated_hours", 0), 1e-6)
    for key, unit in [("soil_moisture", "%"), ("rainfall_24h", "mm"), ("displacement", "mm"),
                      ("displacement_velocity", "mm/h"), ("crack_width", "mm")]:
        a, b = first.get(key, 0), last.get(key, 0)
        change = round(b - a, 3)
        out[key] = {
            "series": [r.get(key) for r in recent[-5:]],
            "change": change,
            "per_hour": round(change / hours, 3),
            "unit": unit,
            "direction": "UP" if change > 0.001 else "DOWN" if change < -0.001 else "FLAT",
        }
    accel = [r.get("displacement_acceleration", 0) for r in recent[-3:]]
    out["movement"] = {
        "status": "ACCELERATING" if len(accel) >= 2 and all(a > 0 for a in accel) else
                  "DECELERATING" if len(accel) >= 2 and all(a < 0 for a in accel) else "STEADY",
    }
    return out


def assess(zone: dict, reading: dict, prev_reading: dict | None, health: dict,
           recent: list[dict], prev: dict | None, rf_probability: float | None = None) -> dict:
    prox = trigger.proximities(zone, reading)
    anomalies = anomaly.check(zone, reading, prev_reading, health, prox)
    agree = anomaly.agreement(zone, reading, health, prox)
    trig = trigger.evaluate(zone, reading, prox, health, anomalies["suppressed"], recent, rf_probability)
    fused = fusion.fuse(zone, trig, prox)
    state = fused["state"]
    conf = confidence.evaluate(zone, trig["rf"]["probability"], state, health, agree, anomalies)
    expl = explain.build(zone, reading, prox, trig, fused)
    return {
        "zone_id": zone["id"],
        "state": state,
        "meaning": MEANING[state],
        "trend": _trend(prev, state, fused["score"]),
        "score": fused["score"],
        "fused": fused,
        "susceptibility": zone["susceptibility"],
        "thresholds": {k: prox[k] for k in ("rainfall", "wetness", "deformation", "acceleration")},
        "threshold_profile": zone["thresholds"],
        "signals": trig["signals"],
        "confirmed_signals": sum(1 for s in trig["signals"].values() if s["confirmed"]),
        "rf": trig["rf"],
        "legacy_risk_level": legacy_band(trig["rf"]["score"]),
        "anomalies": anomalies,
        "agreement": agree,
        "confidence": conf,
        "explanation": expl,
        "parameter_trends": parameter_trends(recent),
        "escalation_window": leadtime.estimate(zone, recent, state),
        "impact": impact.propagation(zone, state),
        "timestamp": utc_now_iso(),
        "data_source": reading.get("data_source", "SIMULATION"),
    }
