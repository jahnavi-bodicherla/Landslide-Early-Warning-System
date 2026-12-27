"""SENSOR ANOMALY ENGINE and sensor cross-validation.

A single abnormal reading is never trusted blindly. For each abnormal value the
engine cross-checks the physically related signals and classifies it as:

  LIKELY_SENSOR_ANOMALY   related signals do not support it
  LIKELY_ENVIRONMENTAL    related signals agree with it
  UNCERTAIN               evidence is mixed

A signal classified as a likely sensor anomaly is suppressed from the
multi-signal confirmation engine — that is the false-alarm guard.
Expected ranges are PROTOTYPE ranges per zone, not instrument specifications.
"""

from __future__ import annotations


def _expected_soil(zone: dict) -> tuple[float, float]:
    t = zone["thresholds"]["soil_moisture"]
    return round(max(15.0, t - 45), 0), round(min(95.0, t + 4), 0)


def check(zone: dict, reading: dict, prev: dict | None, health: dict, prox: dict) -> dict:
    items, suppressed = [], set()
    soil = reading.get("soil_moisture", 0)
    lo, hi = _expected_soil(zone)

    # --- soil moisture out of expected range, or an implausible jump
    jump = abs(soil - (prev or {}).get("soil_moisture", soil))
    if soil > hi or soil < lo - 10 or jump > 22:
        thr = zone["thresholds"]
        # Near-saturation needs genuinely heavy rain to explain it, on both gauges.
        rain_ok = prox["rainfall"] >= 80
        rain_ok_b = reading.get("rain_gauge_b_24h", 0) >= 0.8 * thr["rainfall_24h"]
        deform_ok = prox["deformation"] >= 40
        # Soil moisture lags rainfall; a very large single-reading jump is physically implausible.
        plausible = jump <= 22
        support = sum([rain_ok, rain_ok_b, deform_ok])
        if not plausible and support < 3:
            verdict = "LIKELY_SENSOR_ANOMALY"
        else:
            verdict = "LIKELY_ENVIRONMENTAL" if support >= 2 else "LIKELY_SENSOR_ANOMALY" if support == 0 else "UNCERTAIN"
        if verdict == "LIKELY_SENSOR_ANOMALY":
            suppressed.add("wetness_increase")
        items.append({
            "sensor": f"SIM-{zone['id']} / soil moisture probe", "signal": "soil_moisture",
            "value": soil, "expected_range": f"{lo:.0f}–{hi:.0f}%",
            "cross_checks": {"Rain gauge A": rain_ok, "Rain gauge B": rain_ok_b, "Deformation": deform_ok,
                             "Physically plausible change": plausible},
            "verdict": verdict,
            "summary": {"LIKELY_ENVIRONMENTAL": "Environmental anomaly more likely — related signals agree.",
                        "LIKELY_SENSOR_ANOMALY": "Possible sensor anomaly — related signals do not support this reading. Excluded from confirmation.",
                        "UNCERTAIN": "Uncertain — evidence is mixed. Kept, with reduced confidence."}[verdict],
        })

    # --- rain gauge redundancy
    a, b = reading.get("rainfall_24h", 0), reading.get("rain_gauge_b_24h", 0)
    if max(a, b) > 20 and abs(a - b) / max(a, b) > 0.35:
        items.append({
            "sensor": f"SIM-{zone['id']} / rain gauges A and B", "signal": "rainfall",
            "value": f"A {a} mm · B {b} mm", "expected_range": "Gauges within 35% of each other",
            "cross_checks": {"Soil moisture rising": reading.get("soil_moisture", 0) > (prev or {}).get("soil_moisture", 0)},
            "verdict": "UNCERTAIN",
            "summary": "Rain gauges disagree. The lower gauge is used for the rainfall signal until they agree.",
        })

    # --- deformation spike without hydrological support
    v, v0 = reading.get("displacement_velocity", 0), (prev or {}).get("displacement_velocity", 0)
    if v0 and v > 5 * v0 and v > 0.8 and prox["wetness"] < 80 and prox["rainfall"] < 60:
        suppressed.update({"deformation_anomaly", "acceleration_detected"})
        items.append({
            "sensor": f"SIM-{zone['id']} / extensometer", "signal": "displacement_velocity",
            "value": f"{v} mm/h (previous {v0})", "expected_range": "Gradual change",
            "cross_checks": {"Rainfall": False, "Soil wetness": False, "Tilt change": reading.get("tilt", 0) - (prev or {}).get("tilt", 0) > 0.01},
            "verdict": "LIKELY_SENSOR_ANOMALY",
            "summary": "Sudden movement spike with dry, unsaturated ground — possible instrument disturbance. Excluded from confirmation.",
        })

    return {"items": items, "suppressed": sorted(suppressed)}


def agreement(zone: dict, reading: dict, health: dict, prox: dict) -> dict:
    """Evidence agreement across independent sources."""
    thr = zone["thresholds"]
    sources = [
        ("Rain gauge A", "rain_gauge_a", reading.get("rainfall_24h", 0) >= 0.7 * thr["rainfall_24h"] or prox["rainfall"] >= 70),
        ("Rain gauge B", "rain_gauge_b", reading.get("rain_gauge_b_24h", 0) >= 0.7 * thr["rainfall_24h"]),
        ("Soil moisture", "soil_moisture", prox["wetness"] >= 85),
        ("Deformation", "extensometer", prox["deformation"] >= 60),
        ("Tiltmeter", "tiltmeter", reading.get("tilt", 0) > 0.05 + 0.2 * zone["susceptibility"]["index"]),
    ]
    rows, high, avail = [], 0, 0
    for label, inst, is_high in sources:
        online = health.get(inst, {}).get("status", "ONLINE") != "OFFLINE"
        status = "UNAVAILABLE" if not online else "HIGH" if is_high else "NORMAL"
        rows.append({"source": label, "status": status})
        if online:
            avail += 1
            high += int(is_high)
    if high == 0:
        verdict, label = "NO_ANOMALY", "No abnormal signals"
    elif high >= 3 and high / max(avail, 1) >= 0.6:
        verdict, label = "STRONG_AGREEMENT", "Strong multi-signal agreement"
    elif high == 1 and avail >= 3:
        verdict, label = "DISAGREEMENT", "Evidence disagreement — escalation not confirmed"
    else:
        verdict, label = "PARTIAL", "Partial agreement"
    return {"sources": rows, "high": high, "available": avail, "verdict": verdict, "label": label,
            "summary": f"{high}/{avail} sources"}
