"""Feature contract shared by the training script, the predictor and the API.

Every feature here is used by the model. Nothing is included for decoration.
"""

FEATURES = [
    "rainfall_1h",
    "rainfall_6h",
    "rainfall_24h",
    "rainfall_7d",
    "rainfall_30d",
    "rainfall_90d",
    "soil_moisture",
    "slope",
    "elevation",
    "temperature",
    "previous_landslide",
]

FEATURE_META = {
    "rainfall_1h": {
        "label": "Rainfall (1 h)",
        "unit": "mm",
        "min": 0,
        "max": 120,
        "step": 1,
        "why": "Short, intense bursts drive shallow debris slides on cut slopes.",
    },
    "rainfall_6h": {
        "label": "Rainfall (6 h)",
        "unit": "mm",
        "min": 0,
        "max": 300,
        "step": 5,
        "why": "Six-hour totals capture the storm cell that usually triggers failure.",
    },
    "rainfall_24h": {
        "label": "Rainfall (24 h)",
        "unit": "mm",
        "min": 0,
        "max": 500,
        "step": 5,
        "why": "The standard daily threshold used by most rainfall-based warning schemes.",
    },
    "rainfall_7d": {
        "label": "Rainfall (7 d)",
        "unit": "mm",
        "min": 0,
        "max": 1200,
        "step": 10,
        "why": "Antecedent rainfall: how wet the hillside already was before the storm.",
    },
    "rainfall_30d": {
        "label": "Rainfall (30 d)",
        "unit": "mm",
        "min": 0,
        "max": 3000,
        "step": 25,
        "why": (
            "Monthly accumulation: how deeply the slope has been wetted over the "
            "season, which governs pore pressure at depth rather than at the surface."
        ),
    },
    "rainfall_90d": {
        "label": "Rainfall (90 d)",
        "unit": "mm",
        "min": 0,
        "max": 7000,
        "step": 50,
        "why": (
            "Seasonal preconditioning: a hillside three months into a wet monsoon "
            "fails under rainfall that a dry slope would absorb."
        ),
    },
    "soil_moisture": {
        "label": "Soil moisture",
        "unit": "%",
        "min": 5,
        "max": 100,
        "step": 1,
        "why": "Saturated soil loses shear strength as pore-water pressure rises.",
    },
    "slope": {
        "label": "Slope angle",
        "unit": "°",
        "min": 0,
        "max": 60,
        "step": 1,
        "why": "Gravity driving force grows with slope; most failures sit above ~25°.",
    },
    "elevation": {
        "label": "Elevation",
        "unit": "m",
        "min": 0,
        "max": 3500,
        "step": 10,
        "why": "Proxy for relief and orographic rainfall in the Eastern Himalaya.",
    },
    "temperature": {
        "label": "Temperature",
        "unit": "°C",
        "min": -5,
        "max": 40,
        "step": 1,
        "why": "Weak proxy for evapotranspiration and drying between rain spells.",
    },
    "previous_landslide": {
        "label": "Previous landslide here",
        "unit": "0/1",
        "min": 0,
        "max": 1,
        "step": 1,
        "why": "Reactivation of an existing scar is the single strongest site indicator.",
    },
}

# Risk banding used everywhere in the system (0-100 scale).
RISK_BANDS = [
    ("LOW", 0, 30),
    ("MODERATE", 31, 50),
    ("HIGH", 51, 75),
    ("CRITICAL", 76, 100),
]


def risk_level(score: float) -> str:
    """Map a 0-100 risk score to its band."""
    s = max(0, min(100, round(score)))
    for name, lo, hi in RISK_BANDS:
        if lo <= s <= hi:
            return name
    return "LOW"
