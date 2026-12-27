"""Potential escalation window — a prototype TREND estimate, never a forecast.

Only produced when there is enough evidence: at least four live readings in
which ground-movement velocity is rising consistently. The window is a range,
expressed in SIMULATED hours, because the demo compresses time.
"""

from __future__ import annotations

import numpy as np

NOTICE = "Prototype trend estimate — not a guaranteed forecast."


def estimate(zone: dict, recent: list[dict], state: str) -> dict:
    base = {"notice": NOTICE, "available": False}
    if state == "EMERGENCY":
        return {**base, "message": "Emergency conditions already confirmed — escalation window not applicable."}
    pts = [(r["simulated_hours"], r["displacement_velocity"]) for r in recent[-6:] if "simulated_hours" in r]
    if len(pts) < 4:
        return {**base, "message": "Insufficient evidence for reliable lead-time estimate."}
    t = np.array([p[0] for p in pts], dtype=float)
    v = np.array([p[1] for p in pts], dtype=float)
    if np.ptp(t) == 0:
        return {**base, "message": "Insufficient evidence for reliable lead-time estimate."}
    slope, intercept = np.polyfit(t, v, 1)
    pred = slope * t + intercept
    ss_res = float(((v - pred) ** 2).sum())
    ss_tot = float(((v - v.mean()) ** 2).sum()) or 1e-9
    r2 = 1 - ss_res / ss_tot
    target = 1.5 * zone["thresholds"]["displacement_velocity"]
    if slope <= 0 or r2 < 0.6:
        return {**base, "message": "Insufficient evidence for reliable lead-time estimate — movement trend is not consistent.", "trend_fit": round(r2, 2)}
    hours = (target - v[-1]) / slope
    if hours <= 0:
        return {**base, "message": "Movement already beyond the critical-velocity reference — escalation window not applicable."}
    lo, hi = max(0.5, hours * 0.7), hours * 1.4
    return {**base, "available": True, "low_hours": round(lo, 1), "high_hours": round(hi, 1),
            "label": f"~{lo:.0f}–{hi:.0f} hours (simulated time)",
            "message": "Potential escalation window, extrapolated from the recent ground-movement trend.",
            "trend_fit": round(r2, 2), "basis": f"{len(pts)} readings, velocity rising {slope:.3f} mm/h per hour"}
