"""Impact propagation and dynamic risk-zone boundaries.

The affected area is a PROTOTYPE estimate: an ellipse elongated downslope whose
size grows with the risk state. It is not a validated runout model.
"""

from __future__ import annotations

import math

RADIUS_KM = {"STABLE": 0.2, "WATCH": 0.35, "PREPARE": 0.7, "EVACUATE": 1.1, "EMERGENCY": 1.6}
ZONE_KIND = {"STABLE": "Monitoring point", "WATCH": "Monitoring zone", "PREPARE": "Caution zone",
             "EVACUATE": "Affected zone", "EMERGENCY": "Critical impact zone"}
ASPECT_DEG = {"N": 0, "NE": 45, "E": 90, "SE": 135, "S": 180, "SW": 225, "W": 270, "NW": 315}
NOTICE = "Prototype affected-area estimate — not a validated runout model."


def boundary(zone: dict, state: str) -> dict:
    r = RADIUS_KM[state] * (0.8 + 0.4 * zone["susceptibility"]["index"])
    a, b = r * 1.35, r * 0.7  # semi-axes, downslope elongation
    theta = math.radians(ASPECT_DEG.get(zone.get("aspect", "S"), 180))
    lat0, lon0 = zone["lat"], zone["lon"]
    cy, cx = 0.35 * r * math.cos(theta), 0.35 * r * math.sin(theta)
    kx = 111 * math.cos(math.radians(lat0))
    pts = []
    for i in range(28):
        t = 2 * math.pi * i / 28
        x, y = b * math.cos(t), a * math.sin(t)
        xr = x * math.cos(theta) + y * math.sin(theta)
        yr = -x * math.sin(theta) + y * math.cos(theta)
        pts.append([round(lat0 + (yr + cy) / 111, 5), round(lon0 + (xr + cx) / kx, 5)])
    return {"kind": ZONE_KIND[state], "radius_km": round(r, 2), "area_km2": round(math.pi * a * b, 2),
            "polygon": pts, "direction": f"Downslope toward {zone.get('aspect', 'S')}", "notice": NOTICE}


def propagation(zone: dict, state: str) -> dict:
    bnd = boundary(zone, state)
    exp = zone["exposure"]
    reach = bnd["radius_km"] * 1.35
    settle = [s for s in exp["settlements"] if s["distance_km"] <= reach]
    safe = sorted(exp["safe_zones"], key=lambda s: s["distance_km"])
    chain = [
        {"step": "SOURCE", "name": zone["name"], "detail": f"{zone['slope_deg']}° slope, {zone['susceptibility']['class'].lower()} susceptibility"},
        {"step": "POTENTIAL IMPACT", "name": bnd["kind"], "detail": f"~{bnd['area_km2']} km² prototype estimate, {bnd['direction'].lower()}"},
        {"step": "ROAD", "name": exp["roads"][0] if exp["roads"] else "Local road", "detail": "Stretch below the monitored slope"},
        {"step": "SETTLEMENT", "name": settle[0]["name"] if settle else exp["settlements"][0]["name"],
         "detail": f"~{(settle[0] if settle else exp['settlements'][0])['population_estimate']:,} people (prototype estimate)"},
        {"step": "SAFE ZONE", "name": safe[0]["name"] if safe else "Not defined", "detail": f"{safe[0]['distance_km']} km away" if safe else ""},
    ]
    return {
        "boundary": bnd,
        "chain": chain,
        "settlements_in_reach": settle,
        "population_in_reach": int(sum(s["population_estimate"] for s in settle)),
        "roads": exp["roads"],
        "critical_infrastructure": exp["critical_infrastructure"],
        "safe_zones": exp["safe_zones"],
        "response_route": f"{zone['district']} HQ → {exp['roads'][0] if exp['roads'] else 'local road'} → {safe[0]['name'] if safe else 'staging point'}",
        "notice": "Prototype vulnerability estimate — not official population or infrastructure data.",
    }
