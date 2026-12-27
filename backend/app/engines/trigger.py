"""ENGINE B — Trigger / nowcast engine.

Question: are conditions at this site becoming dangerous right now?

Two components:
  * the trained Random Forest (unchanged, verified metrics) scores the
    hydro-meteorological inputs it was trained on;
  * a transparent rule layer turns threshold proximity and SIMULATED
    deformation into four confirmation signals. Deformation is rule-based
    because the prototype has no training data for it — no accuracy is
    claimed for this part.
"""

from __future__ import annotations

from ..ml.predictor import predictor
from . import thresholds as T

SIGNAL_LABEL = {
    "rainfall_anomaly": "Rainfall anomaly",
    "wetness_increase": "Wetness increase",
    "deformation_anomaly": "Deformation anomaly",
    "acceleration_detected": "Acceleration detected",
}
SIGNAL_SOURCE = {
    "rainfall_anomaly": ["rain_gauge_a"],
    "wetness_increase": ["soil_moisture"],
    "deformation_anomaly": ["extensometer"],
    "acceleration_detected": ["extensometer"],
}


def proximities(zone: dict, reading: dict) -> dict:
    r = dict(reading)
    # Redundant gauges: when they disagree, the lower one is used (see anomaly engine).
    a = r.get("rainfall_24h", 0)
    b = r.get("rain_gauge_b_24h", a)
    if max(a, b) > 20 and abs(a - b) / max(a, b) > 0.35:
        r["rainfall_24h"] = min(a, b)
    return T.threshold_status(r, zone["thresholds"])


def evaluate(zone: dict, reading: dict, prox: dict, health: dict, suppressed: list[str], recent: list[dict],
             rf_probability: float | None = None) -> dict:
    rf = predictor.predict(reading, probability=rf_probability)

    # Sustained acceleration: positive over the last three readings, not one blip.
    accel_series = [x.get("displacement_acceleration", 0) for x in recent[-3:]]
    sustained = len(accel_series) >= 2 and all(a > 0 for a in accel_series)

    raw = {
        "rainfall_anomaly": prox["rainfall"] >= 70 or reading.get("rainfall_anomaly", 0) >= 2.5,
        "wetness_increase": prox["wetness"] >= 88,
        "deformation_anomaly": prox["deformation"] >= 60,
        "acceleration_detected": prox["acceleration"] >= 60 and prox["deformation"] >= 60 and (sustained or prox["acceleration"] >= 100),
    }
    prox_of = {"rainfall_anomaly": prox["rainfall"], "wetness_increase": prox["wetness"],
               "deformation_anomaly": prox["deformation"], "acceleration_detected": prox["acceleration"]}
    signals = {}
    for key, active in raw.items():
        available = all(health.get(s, {}).get("status", "ONLINE") != "OFFLINE" for s in SIGNAL_SOURCE[key])
        sup = key in suppressed
        signals[key] = {
            "label": SIGNAL_LABEL[key],
            "raw": bool(active),
            "available": available,
            "suppressed": sup,
            "confirmed": bool(active) and available and not sup,
            "proximity": round(prox_of[key], 1),
        }
    return {
        "rf": {"probability": rf["probability"], "score": rf["risk_score"], "band": rf["risk_level"],
               "contributors": rf["contributors"], "triggered_conditions": rf["triggered_conditions"],
               "inference": rf["inference"], "model": rf["model"]},
        "signals": signals,
        "sustained_acceleration": sustained,
    }
