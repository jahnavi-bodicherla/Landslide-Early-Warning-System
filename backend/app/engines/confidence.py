"""Prototype model confidence and evidence quality.

Confidence is computed from the prototype's own state, never asserted:
  * model margin     — how far the Random Forest probability is from 0.5
  * availability     — share of critical evidence sources online
  * agreement        — whether independent sources agree with the state
  * freshness        — whether readings are current
It is labelled "Prototype model confidence" everywhere and is not a
calibrated probability.
"""

from __future__ import annotations

from .states import RANK

CRITICAL = [("Rainfall", ["rain_gauge_a", "rain_gauge_b"]), ("Soil moisture", ["soil_moisture"]),
            ("Deformation", ["extensometer"]), ("Weather feed", ["weather_feed"])]


def evaluate(zone: dict, rf_prob: float, state: str, health: dict, agree: dict, anomalies: dict) -> dict:
    evidence, reasons, available = [], [], 0
    for label, insts in CRITICAL:
        statuses = [health.get(i, {}).get("status", "ONLINE") for i in insts]
        if all(s == "OFFLINE" for s in statuses):
            evidence.append({"source": label, "status": "UNAVAILABLE"})
            reasons.append(f"Risk confidence reduced because {label.lower()} data is unavailable.")
        elif any(s != "ONLINE" for s in statuses):
            evidence.append({"source": label, "status": "DEGRADED"})
            available += 0.6
            reasons.append(f"{label} feed is delayed or partially offline.")
        else:
            evidence.append({"source": label, "status": "AVAILABLE"})
            available += 1
    evidence.append({"source": "Terrain", "status": "AVAILABLE"})
    hist_ok = zone.get("historical_events", 0) > 0
    evidence.append({"source": "Historical events", "status": "AVAILABLE" if hist_ok else "LIMITED"})
    if not hist_ok:
        reasons.append("Historical landslide data for this zone is limited.")

    availability = available / len(CRITICAL)
    margin = min(1.0, abs(rf_prob - 0.5) * 2)
    if RANK[state] >= 2:
        agreement = agree["high"] / max(agree["available"], 1)
    else:
        agreement = 1 - agree["high"] / max(agree["available"], 1) * 0.6
    fresh = 0.7 if any(v["status"] == "DELAYED" for v in health.values()) else 1.0
    penalty = 0.08 * len([a for a in anomalies["items"] if a["verdict"] != "LIKELY_ENVIRONMENTAL"])
    if penalty:
        reasons.append("An unresolved sensor anomaly lowers confidence.")

    value = max(0.05, 0.35 * margin + 0.30 * availability + 0.25 * agreement + 0.10 * fresh - penalty)
    issues = sum(1 for e in evidence if e["status"] != "AVAILABLE")
    quality = "HIGH" if issues == 0 and not penalty else "MODERATE" if issues <= 2 else "LOW"
    return {
        "value": int(round(100 * value)),
        "label": "Prototype model confidence",
        "evidence_quality": quality,
        "evidence": evidence,
        "components": {"model_margin": round(margin, 2), "availability": round(availability, 2),
                       "agreement": round(agreement, 2), "freshness": fresh},
        "reasons": reasons,
        "note": "Computed from model margin, data availability, source agreement and freshness. Not a calibrated probability.",
    }
