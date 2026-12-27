"""Scenario lab — PROTOTYPE SCENARIO SIMULATION.

Takes a zone's current reading, applies the judge's adjustments, and runs the
same assessment pipeline without storing anything. Shows what changed.
"""

from __future__ import annotations

import itertools

from ..engines.pipeline import assess
from ..ops import recommend
from ..utils.timeutils import utc_now_iso

_n = itertools.count(1)
RAIN_KEYS = ["rainfall_1h", "rainfall_6h", "rainfall_24h", "rainfall_7d", "rain_gauge_b_24h", "rainfall_intensity"]


def apply(zone: dict, reading: dict, adj: dict) -> tuple[dict, list[dict]]:
    r = dict(reading)
    thr = zone["thresholds"]
    rp = adj.get("rainfall_pct", 0) / 100
    for k in RAIN_KEYS:
        r[k] = round(max(0.0, r.get(k, 0) * (1 + rp)), 1)
    r["rainfall_30d"] = round(max(r["rainfall_7d"], r["rainfall_30d"] * (1 + rp / 3)), 1)
    r["rainfall_90d"] = round(max(r["rainfall_30d"], r["rainfall_90d"] * (1 + rp / 6)), 1)
    r["soil_moisture"] = round(min(100.0, max(5.0, r["soil_moisture"] * (1 + adj.get("soil_moisture_pct", 0) / 100))), 1)
    dp = adj.get("deformation_pct", 0) / 100
    # Relative change plus a floor tied to the site trigger, so a zero-movement
    # site still responds to a positive deformation adjustment.
    r["displacement_velocity"] = round(max(0.0, r["displacement_velocity"] * (1 + dp) + max(dp, 0) * 0.5 * thr["displacement_velocity"]), 3)
    ap = adj.get("acceleration_pct", 0) / 100
    r["displacement_acceleration"] = round(r.get("displacement_acceleration", 0) + ap * thr["displacement_acceleration"], 4)
    r["temperature"] = round(r["temperature"] + adj.get("temperature_delta", 0), 1)
    # A positive acceleration in a scenario is assumed sustained; stated in the result.
    recent = []
    if r["displacement_acceleration"] > 0:
        recent = [{**r, "displacement_acceleration": r["displacement_acceleration"]}] * 3
    return r, recent


def run(platform, zone_id: str, adj: dict) -> dict:
    z = platform.zones[zone_id]
    before = platform.assessments[zone_id]
    reading, recent = apply(z, platform.readings[zone_id], adj)
    # prev_reading=None: a scenario is a hypothetical state, not a single-reading
    # transition, so the anomaly engine's jump-plausibility check must not apply.
    # Range checks still do.
    after = assess(z, reading, None, platform.health[zone_id], recent, before)
    changes = [{"signal": lbl, "before": before["thresholds"][k], "after": after["thresholds"][k]}
               for k, lbl in [("rainfall", "Rainfall trigger"), ("wetness", "Wetness"),
                              ("deformation", "Deformation"), ("acceleration", "Acceleration")]]
    result = {
        "id": f"SCN-{next(_n):04d}", "zone_id": zone_id, "zone_name": z["name"], "adjustments": adj,
        "before": {"state": before["state"], "score": before["score"], "confirmed": before["confirmed_signals"]},
        "after": {"state": after["state"], "score": after["score"], "confirmed": after["confirmed_signals"],
                  "trend": after["trend"]["label"], "explanation": after["explanation"],
                  "signals": after["signals"], "confidence": after["confidence"],
                  "impact": after["impact"]["boundary"], "guard": after["fused"]["guard_note"],
                  "evidence_groups": after["fused"]["evidence_groups"]},
        "what_changed": changes,
        "recommended": recommend.for_state(after["state"]),
        "assumptions": ["A positive acceleration adjustment is assumed to be sustained across readings."] if recent else [],
        "at": utc_now_iso(),
        "label": "Prototype scenario simulation — nothing is stored or sent.",
    }
    platform.scenario_runs.insert(0, {k: v for k, v in result.items() if k != "after"} | {"after_state": after["state"]})
    platform.scenario_runs = platform.scenario_runs[:50]
    return result
