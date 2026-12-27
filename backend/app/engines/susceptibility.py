"""ENGINE A — Susceptibility engine.

Question: how naturally vulnerable is this location, before any weather?

This is a transparent weighted index over static terrain attributes. It is a
PROTOTYPE heuristic, not a trained susceptibility model: a real deployment
would replace it with a model trained on a landslide inventory and DEM,
geology and land-cover rasters (for example GSI's national susceptibility
mapping). The weights are written down so they can be questioned.
"""

from __future__ import annotations

GEOLOGY_WEIGHT = {
    "Unconsolidated colluvium": 1.00,
    "Phyllite / schist": 0.85,
    "Mudstone": 0.80,
    "Sandstone-shale": 0.65,
    "Weathered gneiss": 0.55,
    "Quartzite": 0.30,
}
LAND_COVER_WEIGHT = {
    "Road cutting": 1.00,
    "Built-up slope": 0.85,
    "Terrace cultivation": 0.70,
    "Degraded forest": 0.60,
    "Scrub / grassland": 0.50,
    "Dense forest": 0.25,
}
# (component, weight) — sums to 1.0
WEIGHTS = {"slope": 0.34, "geology": 0.20, "land_cover": 0.16, "history": 0.20, "relief": 0.10}

CLASSES = [("LOW", 0.0), ("MODERATE", 0.40), ("HIGH", 0.58), ("VERY HIGH", 0.72)]


def assess_susceptibility(zone: dict) -> dict:
    slope = min(max((zone["slope_deg"] - 10) / 40, 0), 1)
    geology = GEOLOGY_WEIGHT.get(zone.get("geology"), 0.6)
    cover = LAND_COVER_WEIGHT.get(zone.get("land_cover"), 0.6)
    history = min(1.0, 0.55 * zone.get("previous_landslide", 0) + 0.15 * zone.get("historical_events", 0))
    relief = min(max(zone.get("elevation_m", 500) / 2500, 0), 1)

    parts = {
        "slope": slope,
        "geology": geology,
        "land_cover": cover,
        "history": history,
        "relief": relief,
    }
    index = sum(WEIGHTS[k] * v for k, v in parts.items())
    cls = "LOW"
    for name, floor in CLASSES:
        if index >= floor:
            cls = name
    return {
        "index": round(index, 3),
        "class": cls,
        "components": {k: round(v, 2) for k, v in parts.items()},
        "weights": WEIGHTS,
        "method": "Prototype weighted terrain index (not a trained susceptibility model)",
    }
