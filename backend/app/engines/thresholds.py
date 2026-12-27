"""Adaptive threshold engine — site-specific prototype threshold profiles.

There is no universal rainfall threshold. Each zone gets its own profile,
lowered for more susceptible terrain and for sites with failure history, and
editable per zone through the API.

These are PROTOTYPE site-specific profiles. They are NOT operational
government warning thresholds.
"""

from __future__ import annotations

NOTICE = (
    "Thresholds are prototype site-specific profiles and are not operational "
    "government thresholds."
)

# Reference values for an average site; scaled per zone.
REFERENCE = {
    "rainfall_24h": 150.0,       # mm
    "rainfall_7d": 380.0,        # mm
    "soil_moisture": 78.0,       # %
    "displacement_velocity": 2.0,  # mm/h
    "displacement_acceleration": 0.25,  # mm/h per hour
}


def build_threshold_profile(zone: dict) -> dict:
    sus = zone.get("susceptibility", {}).get("index", 0.5)
    # A very susceptible slope trips earlier: up to ~35% lower thresholds.
    factor = 1.18 - 0.62 * sus
    if zone.get("previous_landslide"):
        factor *= 0.92
    factor = max(0.55, min(1.2, factor))
    return {
        "rainfall_24h": round(REFERENCE["rainfall_24h"] * factor, 1),
        "rainfall_7d": round(REFERENCE["rainfall_7d"] * factor, 1),
        # Soil saturation thresholds move less than rainfall ones.
        "soil_moisture": round(min(92.0, REFERENCE["soil_moisture"] * (0.85 + 0.15 * factor)), 1),
        "displacement_velocity": round(REFERENCE["displacement_velocity"] * factor, 2),
        "displacement_acceleration": round(REFERENCE["displacement_acceleration"] * factor, 3),
        "scale_factor": round(factor, 3),
        "source": "PROTOTYPE_SITE_PROFILE",
        "notice": NOTICE,
    }


def proximity(value: float, threshold: float) -> float:
    """How close a value is to its trigger, as a percentage (can exceed 100)."""
    if threshold <= 0:
        return 0.0
    return round(100.0 * max(value, 0.0) / threshold, 1)


def threshold_status(reading: dict, profile: dict) -> dict:
    rain = max(
        proximity(reading.get("rainfall_24h", 0), profile["rainfall_24h"]),
        proximity(reading.get("rainfall_7d", 0), profile["rainfall_7d"]),
    )
    wet = proximity(reading.get("soil_moisture", 0), profile["soil_moisture"])
    deform = proximity(abs(reading.get("displacement_velocity", 0)), profile["displacement_velocity"])
    accel = proximity(max(reading.get("displacement_acceleration", 0), 0), profile["displacement_acceleration"])
    return {
        "rainfall": rain,
        "wetness": wet,
        "deformation": deform,
        "acceleration": accel,
        "profile": profile,
        "notice": NOTICE,
    }
