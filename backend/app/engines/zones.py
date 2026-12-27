"""Prototype monitoring zones for the eight NER states.

Every zone here is a SIMULATED PROTOTYPE MONITORING LOCATION. None of them is a
deployed sensor site. District anchor coordinates are approximate public
coordinates of district headquarters; each zone is placed deterministically
around its anchor so the map looks like a real hill network without claiming
to be one. Exposure figures are prototype vulnerability estimates, not census
or official statistics.

The 35 points from the earlier prototype are kept with their original IDs, so
the tested Mangan Slope demonstration (SK-02) is unchanged.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from zlib import crc32

import numpy as np

from .susceptibility import assess_susceptibility
from .thresholds import build_threshold_profile

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
LEGACY_FILE = DATA_DIR / "ner_locations.json"

STATE_CODE = {
    "Sikkim": "SK",
    "Arunachal Pradesh": "AR",
    "Assam": "AS",
    "Meghalaya": "ML",
    "Manipur": "MN",
    "Mizoram": "MZ",
    "Nagaland": "NL",
    "Tripura": "TR",
}

# Target zone count per state (total 160).
STATE_TARGET = {
    "Arunachal Pradesh": 30,
    "Sikkim": 25,
    "Assam": 22,
    "Meghalaya": 22,
    "Nagaland": 17,
    "Manipur": 16,
    "Mizoram": 16,
    "Tripura": 12,
}

# District anchors: (district, headquarters town, lat, lon, typical elevation m)
DISTRICTS = {
    "Sikkim": [
        ("Gangtok", "Gangtok", 27.33, 88.61, 1650),
        ("Mangan", "Mangan", 27.51, 88.53, 1100),
        ("Namchi", "Namchi", 27.17, 88.36, 1500),
        ("Gyalshing", "Gyalshing", 27.29, 88.26, 1700),
        ("Pakyong", "Pakyong", 27.23, 88.59, 1400),
        ("Soreng", "Soreng", 27.17, 88.20, 1300),
    ],
    "Arunachal Pradesh": [
        ("Tawang", "Tawang", 27.59, 91.86, 2900),
        ("West Kameng", "Bomdila", 27.26, 92.42, 2300),
        ("East Kameng", "Seppa", 27.33, 92.78, 400),
        ("Papum Pare", "Itanagar", 27.08, 93.61, 450),
        ("Lower Subansiri", "Ziro", 27.54, 93.83, 1600),
        ("Upper Subansiri", "Daporijo", 27.99, 94.22, 650),
        ("West Siang", "Aalo", 28.17, 94.80, 300),
        ("East Siang", "Pasighat", 28.07, 95.33, 160),
        ("Upper Siang", "Yingkiong", 28.62, 95.03, 700),
        ("Dibang Valley", "Anini", 28.80, 95.90, 1900),
        ("Lohit", "Tezu", 27.92, 96.17, 200),
        ("Changlang", "Changlang", 27.13, 95.73, 450),
        ("Tirap", "Khonsa", 26.99, 95.50, 1200),
    ],
    "Assam": [
        ("Dima Hasao", "Haflong", 25.17, 93.02, 680),
        ("Karbi Anglong", "Diphu", 25.84, 93.43, 190),
        ("West Karbi Anglong", "Hamren", 25.97, 92.63, 400),
        ("Kamrup Metropolitan", "Guwahati", 26.18, 91.77, 150),
        ("Cachar", "Silchar", 24.83, 92.80, 60),
        ("Karimganj", "Karimganj", 24.87, 92.35, 40),
        ("Hojai", "Umrangso", 25.42, 92.70, 500),
        ("Goalpara", "Goalpara", 26.17, 90.62, 70),
    ],
    "Meghalaya": [
        ("East Khasi Hills", "Shillong", 25.57, 91.88, 1450),
        ("West Khasi Hills", "Nongstoin", 25.52, 91.26, 1400),
        ("West Jaintia Hills", "Jowai", 25.45, 92.20, 1380),
        ("East Jaintia Hills", "Khliehriat", 25.35, 92.37, 1250),
        ("West Garo Hills", "Tura", 25.51, 90.20, 400),
        ("South West Khasi Hills", "Mawkyrwat", 25.37, 91.45, 1300),
        ("Ri Bhoi", "Nongpoh", 25.90, 91.88, 500),
        ("East Garo Hills", "Williamnagar", 25.49, 90.62, 150),
    ],
    "Manipur": [
        ("Noney", "Noney", 24.83, 93.65, 450),
        ("Churachandpur", "Churachandpur", 24.33, 93.68, 900),
        ("Ukhrul", "Ukhrul", 25.05, 94.36, 1650),
        ("Senapati", "Senapati", 25.27, 94.02, 1100),
        ("Tamenglong", "Tamenglong", 24.99, 93.50, 1250),
        ("Kangpokpi", "Kangpokpi", 25.14, 93.97, 1000),
        ("Chandel", "Chandel", 24.32, 94.00, 900),
    ],
    "Mizoram": [
        ("Aizawl", "Aizawl", 23.73, 92.72, 1130),
        ("Lunglei", "Lunglei", 22.88, 92.73, 870),
        ("Serchhip", "Serchhip", 23.30, 92.85, 900),
        ("Champhai", "Champhai", 23.47, 93.33, 1650),
        ("Kolasib", "Kolasib", 24.22, 92.68, 550),
        ("Lawngtlai", "Lawngtlai", 22.53, 92.90, 700),
        ("Mamit", "Mamit", 23.93, 92.48, 600),
        ("Saiha", "Saiha", 22.49, 92.98, 900),
    ],
    "Nagaland": [
        ("Kohima", "Kohima", 25.67, 94.11, 1450),
        ("Mokokchung", "Mokokchung", 26.32, 94.52, 1320),
        ("Phek", "Phek", 25.66, 94.50, 1500),
        ("Zunheboto", "Zunheboto", 25.97, 94.52, 1850),
        ("Wokha", "Wokha", 26.10, 94.26, 1300),
        ("Mon", "Mon", 26.73, 95.03, 900),
        ("Tuensang", "Tuensang", 26.28, 94.83, 1370),
        ("Kiphire", "Kiphire", 25.90, 94.78, 900),
    ],
    "Tripura": [
        ("North Tripura", "Jampui", 23.95, 92.28, 850),
        ("Dhalai", "Ambassa", 23.93, 91.85, 150),
        ("Gomati", "Amarpur", 23.52, 91.65, 60),
        ("Unakoti", "Kailashahar", 24.33, 92.00, 50),
        ("South Tripura", "Belonia", 23.25, 91.45, 40),
    ],
}

STATE_ROADS = {
    "Sikkim": ["NH-10", "NH-310", "NH-510", "NH-710"],
    "Arunachal Pradesh": ["NH-13", "NH-15", "NH-113", "NH-313", "NH-415", "NH-515"],
    "Assam": ["NH-27", "NH-127", "NH-306", "NH-329", "NH-37"],
    "Meghalaya": ["NH-6", "NH-106", "NH-206", "NH-217", "NH-40"],
    "Manipur": ["NH-2", "NH-37", "NH-102", "NH-202"],
    "Mizoram": ["NH-6", "NH-54", "NH-102B", "NH-306"],
    "Nagaland": ["NH-2", "NH-29", "NH-61", "NH-202", "NH-702"],
    "Tripura": ["NH-8", "NH-108", "NH-208"],
}

SITE_FORMS = [
    "{t} Ridge Cut",
    "{t} Upper Slope",
    "{t} Road Cut km {k}",
    "{t} Valley Wall",
    "{t} Hillside Ward",
    "{t} Stream Bank Slope",
    "{t} Retaining Wall Zone",
    "{t} Spur",
]

GEOLOGY = ["Phyllite / schist", "Weathered gneiss", "Sandstone-shale", "Unconsolidated colluvium",
           "Quartzite", "Mudstone"]
LAND_COVER = ["Dense forest", "Degraded forest", "Terrace cultivation", "Built-up slope",
              "Scrub / grassland", "Road cutting"]
ASPECTS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
INFRA = ["Primary health centre", "Government school", "Water intake", "Power substation",
         "Bridge approach", "Market", "Fuel depot", "Telecom tower", "Community hall"]


def _rng(key: str) -> np.random.Generator:
    return np.random.default_rng(2026 + crc32(key.encode()) % 1_000_000)


def _abbrev(district: str) -> str:
    letters = "".join(w[0] for w in district.split())
    return (letters + district.replace(" ", "")[1:3]).upper()[:3]


def _exposure(zone: dict, rng: np.random.Generator) -> dict:
    town = zone["town"]
    n_settle = int(rng.integers(1, 4))
    settlements = []
    for i in range(n_settle):
        dist = float(rng.uniform(0.2, 1.8))
        ang = rng.uniform(0, 2 * math.pi)
        settlements.append(
            {
                "name": f"{town} settlement {chr(65 + i)}",
                "population_estimate": int(round(rng.uniform(180, 2400) * (0.6 + zone["susceptibility"]["index"]), -1)),
                "distance_km": round(dist, 1),
                # Prototype position for the map only — not a surveyed location.
                "lat": round(zone["lat"] + dist / 111 * math.cos(ang), 5),
                "lon": round(zone["lon"] + dist / (111 * math.cos(math.radians(zone["lat"]))) * math.sin(ang), 5),
            }
        )
    roads = list(rng.choice(STATE_ROADS[zone["state"]], size=min(2, len(STATE_ROADS[zone["state"]])), replace=False))
    infra = list(rng.choice(INFRA, size=int(rng.integers(1, 4)), replace=False))
    safe_zones = []
    for i in range(int(rng.integers(1, 3))):
        ang = rng.uniform(0, 2 * math.pi)
        dist = rng.uniform(1.8, 3.5)  # km, deliberately outside the largest risk radius
        safe_zones.append(
            {
                "id": f"{zone['id']}-S{i + 1}",
                "name": f"Prototype safe zone S-{i + 1:02d} ({'community ground' if i == 0 else 'relief assembly point'})",
                "lat": round(zone["lat"] + dist / 111 * math.cos(ang), 5),
                "lon": round(zone["lon"] + dist / (111 * math.cos(math.radians(zone["lat"]))) * math.sin(ang), 5),
                "distance_km": round(float(dist), 1),
                "capacity_estimate": int(rng.integers(150, 900)),
            }
        )
    return {
        "label": "Prototype vulnerability estimate — not official population or infrastructure data",
        "settlements": settlements,
        "population_estimate": int(sum(s["population_estimate"] for s in settlements)),
        "roads": [str(r) for r in roads],
        "critical_infrastructure": [str(i) for i in infra],
        "safe_zones": safe_zones,
        "evacuation_zone": f"Prototype evacuation sector {zone['code']}-E",
    }


def _finish(zone: dict) -> dict:
    """Attach derived blocks shared by legacy and generated zones."""
    rng = _rng(zone["id"])
    zone["susceptibility"] = assess_susceptibility(zone)
    zone["thresholds"] = build_threshold_profile(zone)
    zone["exposure"] = _exposure(zone, rng)
    zone["station"] = {
        "id": f"SIM-{zone['id']}",
        "label": "Simulated sensor station — no physical instrument installed",
        "instruments": [
            "Rain gauge A", "Rain gauge B", "Soil moisture probe", "Extensometer (displacement)",
            "Crack meter", "Tiltmeter", "Geophone (vibration)", "Weather feed",
        ],
    }
    zone["is_prototype"] = True
    return zone


def build_zones() -> list[dict]:
    legacy = json.loads(LEGACY_FILE.read_text())["locations"]
    zones: list[dict] = []
    per_state: dict[str, int] = {}

    for loc in legacy:
        rng = _rng(loc["id"])
        state = loc["state"]
        per_state[state] = per_state.get(state, 0) + 1
        z = {
            "id": loc["id"],
            "code": f"{STATE_CODE[state]}-{_abbrev(loc['district'])}-{per_state[state]:02d}",
            "name": loc["name"],
            "town": loc["vulnerability"]["settlements"][0].split()[0],
            "state": state,
            "district": loc["district"],
            "lat": loc["lat"],
            "lon": loc["lon"],
            "elevation_m": loc["elevation_m"],
            "slope_deg": loc["slope_deg"],
            "aspect": str(rng.choice(ASPECTS)),
            "geology": str(rng.choice(GEOLOGY[:4])) if loc["susceptibility"] > 0.6 else str(rng.choice(GEOLOGY)),
            "land_cover": str(rng.choice(LAND_COVER[2:])) if loc["susceptibility"] > 0.6 else str(rng.choice(LAND_COVER)),
            "previous_landslide": loc["previous_landslide"],
            "historical_events": int(loc["previous_landslide"]) * int(rng.integers(1, 4)),
            "legacy_susceptibility": loc["susceptibility"],
        }
        zones.append(_finish(z))

    for state, anchors in DISTRICTS.items():
        needed = STATE_TARGET[state] - per_state.get(state, 0)
        for i in range(needed):
            district, town, alat, alon, aelev = anchors[i % len(anchors)]
            per_state[state] = per_state.get(state, 0) + 1
            n = per_state[state]
            zid = f"{STATE_CODE[state]}-{n:02d}"
            rng = _rng(zid)
            ang = rng.uniform(0, 2 * math.pi)
            dist_km = rng.uniform(3, 22)
            lat = alat + dist_km / 111 * math.cos(ang)
            lon = alon + dist_km / (111 * math.cos(math.radians(alat))) * math.sin(ang)
            slope = float(np.clip(rng.normal(31 if aelev > 600 else 24, 8), 10, 55))
            prev = int(rng.random() < (0.18 + 0.012 * max(slope - 25, 0)))
            form = SITE_FORMS[int(rng.integers(0, len(SITE_FORMS)))]
            z = {
                "id": zid,
                "code": f"{STATE_CODE[state]}-{_abbrev(district)}-{n:02d}",
                "name": form.format(t=town, k=int(rng.integers(3, 48))),
                "town": town,
                "state": state,
                "district": district,
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "elevation_m": int(max(30, aelev + rng.normal(0, aelev * 0.25 + 60))),
                "slope_deg": round(slope),
                "aspect": str(rng.choice(ASPECTS)),
                "geology": str(rng.choice(GEOLOGY)),
                "land_cover": str(rng.choice(LAND_COVER)),
                "previous_landslide": prev,
                "historical_events": prev * int(rng.integers(1, 4)),
            }
            zones.append(_finish(z))

    return zones


def zone_counts(zones: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for z in zones:
        out[z["state"]] = out.get(z["state"], 0) + 1
    return out
