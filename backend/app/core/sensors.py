"""Simulated sensor stations.

There are NO physical sensors anywhere in this project. Every value produced
here is labelled SIMULATED. Deformation readings in particular come from a
SIMULATED DEFORMATION SENSOR model.

Readings evolve physically rather than being redrawn:
  * rainfall has momentum and fills six accumulation windows;
  * soil moisture lags rainfall;
  * slope velocity responds to saturation above a site-specific level, so
    ground movement follows wetness instead of appearing from nowhere;
  * displacement integrates velocity, acceleration is its derivative, crack
    width and tilt follow displacement.

`SensorSimulator.next_reading()` is the only place a live reading is invented.
Replace it with a gateway / IoT API and the rest of the system is unchanged.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from zlib import crc32

import numpy as np

from ..utils.timeutils import utc_now_iso

STATE_RAIN_INDEX = {
    "Meghalaya": 1.55, "Sikkim": 1.30, "Arunachal Pradesh": 1.25, "Assam": 1.10,
    "Mizoram": 1.05, "Nagaland": 0.95, "Manipur": 0.85, "Tripura": 0.80,
}

INSTRUMENTS = ["rain_gauge_a", "rain_gauge_b", "soil_moisture", "extensometer",
               "crack_meter", "tiltmeter", "geophone", "weather_feed"]
INSTRUMENT_LABEL = {
    "rain_gauge_a": "Rain gauge A", "rain_gauge_b": "Rain gauge B",
    "soil_moisture": "Soil moisture probe", "extensometer": "Deformation (extensometer)",
    "crack_meter": "Crack meter", "tiltmeter": "Tiltmeter", "geophone": "Vibration (geophone)",
    "weather_feed": "Weather feed",
}

MODES = {
    "NORMAL": {"label": "Normal", "description": "Ordinary weather with natural variation.",
               "rain_target": 1.0, "rain_climb": 0.0, "hours": 1, "soil_push": 0.0, "creep": 0.0},
    "RAIN_EVENT": {"label": "Rain event", "description": "A heavy monsoon spell. Rain climbs; the ground mostly holds.",
                   "rain_target": 7.0, "rain_climb": 0.9, "hours": 4, "soil_push": 0.0, "creep": 0.0},
    "SATURATION_EVENT": {"label": "Saturation event", "description": "Sustained wet period. Soil saturates and the slope starts to creep.",
                         "rain_target": 3.5, "rain_climb": 0.5, "hours": 5, "soil_push": 4.0, "creep": 0.0},
    "DEFORMATION_EVENT": {"label": "Deformation event", "description": "Ground movement without heavy rain — tests the false-alarm guard.",
                          "rain_target": 1.0, "rain_climb": 0.0, "hours": 3, "soil_push": 0.0, "creep": 0.35},
    "CRITICAL_COMBINED": {"label": "Critical combined event", "description": "Heavy rain on a saturating slope with accelerating movement.",
                          "rain_target": 10.0, "rain_climb": 1.2, "hours": 5, "soil_push": 2.5, "creep": 0.12},
}

WINDOW_HOURS = {"rainfall_6h": 6, "rainfall_24h": 24, "rainfall_7d": 168,
                "rainfall_30d": 720, "rainfall_90d": 2160}


def _rng(key: str, salt: int = 0) -> np.random.Generator:
    return np.random.default_rng(2026 + salt + crc32(key.encode()) % 1_000_000)


# ------------------------------------------------------------------ baseline
STORM_ZONES = {"SK-01", "ML-01", "MZ-01"}
WET_ZONES = {"SK-05", "AS-02", "MN-01", "AR-02", "ML-05"}


def daily_series(zone: dict, days: int = 90, warmup: int = 90) -> list[dict]:
    """Deterministic daily prototype history ending today (for charts/analytics)."""
    rng = _rng(zone["id"], 7)
    total = days + warmup
    idx = STATE_RAIN_INDEX.get(zone["state"], 1.0)
    oro = 1 + 0.2 * zone["elevation_m"] / 3500
    wet = rng.random(total) < 0.34 + 0.10 * (idx - 1)
    daily = np.where(wet, rng.gamma(2.0, 17.0, total), rng.gamma(1.1, 3.0, total)) * idx * oro
    daily *= 0.75 + 0.55 * np.sin(np.linspace(0.15, math.pi - 0.15, total))
    tier = 3.6 if zone["id"] in STORM_ZONES else 1.9 if zone["id"] in WET_ZONES else 1.0
    daily[-6:] *= np.linspace(1.0, tier, 6)

    out, now = [], datetime.now(timezone.utc)
    for d in range(days):
        i = warmup + d
        r24 = float(daily[i])
        rec = {
            "date": (now - timedelta(days=days - 1 - d)).date().isoformat(),
            "rainfall_24h": round(r24, 1),
            "rainfall_7d": round(float(daily[i - 6:i + 1].sum()), 1),
            "rainfall_30d": round(float(daily[i - 29:i + 1].sum()), 1),
            "rainfall_90d": round(float(daily[i - 89:i + 1].sum()), 1),
        }
        out.append(rec)
    return out


def baseline_reading(zone: dict, day: dict) -> dict:
    """Instantaneous reading for a zone, built from its latest daily record."""
    rng = _rng(zone["id"], 11)
    sus = zone["susceptibility"]["index"]
    r24, r7, r30, r90 = day["rainfall_24h"], day["rainfall_7d"], day["rainfall_30d"], day["rainfall_90d"]
    r6 = r24 * float(rng.uniform(0.35, 0.6))
    r1 = r6 * float(rng.uniform(0.18, 0.4))
    soil = float(np.clip(24 + 0.055 * r7 + 0.045 * r24 + 0.0065 * r30 + 0.0015 * r90
                         - 0.10 * (zone["slope_deg"] - 30) + 14 * sus + rng.normal(0, 3), 8, 100))
    temp = float(np.clip(29.5 - 0.0058 * zone["elevation_m"] - 0.012 * soil + rng.normal(0, 1.5), -5, 40))
    wet_excess = max(0.0, soil - 0.85 * zone["thresholds"]["soil_moisture"]) / 20
    velocity = 0.02 + 0.05 * sus + 0.9 * sus * wet_excess ** 1.5
    if zone["id"] in STORM_ZONES:
        # Storm zones carry slow ongoing movement so the opening map has real
        # multi-signal escalations, not just rainfall watches.
        velocity = max(velocity, 0.75 * zone["thresholds"]["displacement_velocity"])
    normal_24h = max(8.0, r30 / 30)
    return {
        "rainfall_1h": round(r1, 1), "rainfall_6h": round(r6, 1), "rainfall_24h": round(r24, 1),
        "rainfall_7d": round(r7, 1), "rainfall_30d": round(r30, 1), "rainfall_90d": round(r90, 1),
        "rain_gauge_b_24h": round(r24 * float(rng.uniform(0.96, 1.04)), 1),
        "rainfall_intensity": round(r1, 1),
        "rainfall_anomaly": round(r24 / normal_24h, 2),
        "forecast_24h": round(max(0.0, r24 * float(rng.uniform(0.6, 1.3))), 1),
        "soil_moisture": round(soil, 1),
        "saturation": round(min(100.0, soil / 0.92), 1),
        "antecedent_wetness": round(min(100.0, 100 * (0.6 * r30 / 900 + 0.4 * r90 / 2600)), 1),
        "drainage": "POOR" if soil > 80 else "IMPEDED" if soil > 62 else "GOOD",
        "slope": float(zone["slope_deg"]), "elevation": float(zone["elevation_m"]),
        "temperature": round(temp, 1), "previous_landslide": int(zone["previous_landslide"]),
        "displacement": round(float(rng.uniform(1.5, 6)) + 12 * sus, 2),
        "displacement_velocity": round(velocity, 3),
        "displacement_acceleration": 0.0,
        "crack_width": round(0.4 + 2.2 * sus + float(rng.uniform(0, 0.4)), 2),
        "tilt": round(0.02 + 0.12 * sus, 3),
        "vibration": round(0.15 + float(rng.uniform(0, 0.2)), 2),
        "simulated_hours": 0.0,
        "timestamp": utc_now_iso(),
        "data_source": "SIMULATION",
    }


def baseline_health(zone: dict) -> dict:
    """Instrument status. A small deterministic share of stations is degraded,
    so the data-health view and confidence degradation have something real to show."""
    rng = _rng(zone["id"], 23)
    status = {k: "ONLINE" for k in INSTRUMENTS}
    roll = rng.random()
    if roll < 0.05:
        status[str(rng.choice(["extensometer", "tiltmeter", "crack_meter"]))] = "OFFLINE"
    elif roll < 0.12:
        status[str(rng.choice(INSTRUMENTS))] = "DELAYED"
    if zone["id"] == "SK-02":  # demo zone always starts fully healthy
        status = {k: "ONLINE" for k in INSTRUMENTS}
    return {k: {"status": v, "last_reading": utc_now_iso(), "missing_last_24h": 0 if v == "ONLINE" else int(rng.integers(2, 9))}
            for k, v in status.items()}


# ----------------------------------------------------------------- live feed
@dataclass
class Station:
    zone_id: str
    mode: str
    interval_seconds: int
    started_at: str
    rain_intensity: float = 1.0
    rain_rate: float = 0.5
    baseline_rate: float = 1.0
    readings: int = 0
    running: bool = True
    last_reading_at: str | None = None
    next_update_at: str | None = None
    recent: list[dict] = field(default_factory=list)
    faults: dict = field(default_factory=dict)
    # The true simulated physical state. Injected faults change what the
    # instrument REPORTS, never what the hillside is doing.
    true_soil: float | None = None
    true_velocity: float | None = None

    def public(self) -> dict:
        m = MODES[self.mode]
        return {
            "zone_id": self.zone_id, "station_id": f"SIM-{self.zone_id}",
            "status": "CONNECTED_SIMULATED" if self.running else "PAUSED",
            "status_label": "Connected — simulated" if self.running else "Paused — simulated",
            "mode": self.mode, "mode_label": m["label"], "mode_description": m["description"],
            "interval_seconds": self.interval_seconds, "hours_per_reading": m["hours"],
            "time_note": f"Each reading advances {m['hours']} simulated hour{'s' if m['hours'] > 1 else ''} so events develop within a demonstration.",
            "readings": self.readings, "started_at": self.started_at,
            "last_reading_at": self.last_reading_at, "next_update_at": self.next_update_at,
            "faults": self.faults, "recent": self.recent[-12:],
            "is_simulation": True,
            "notice": "Simulated sensor station. No physical instrument is installed.",
        }


class SensorSimulator:
    def __init__(self) -> None:
        self.stations: dict[str, Station] = {}

    def clear(self) -> None:
        self.stations = {}

    def start(self, zone_id: str, reading: dict, mode: str = "CRITICAL_COMBINED", interval: int = 6) -> Station:
        mode = mode if mode in MODES else "CRITICAL_COMBINED"
        prev = self.stations.get(zone_id)
        st = Station(
            zone_id=zone_id, mode=mode, interval_seconds=interval, started_at=utc_now_iso(),
            rain_intensity=prev.rain_intensity if prev else 1.0,
            rain_rate=float(reading.get("rainfall_1h", 0.5)),
            baseline_rate=max(1.0, float(reading.get("rainfall_24h", 12)) / 24),
            readings=prev.readings if prev else 0,
            recent=prev.recent if prev else [],
            faults=prev.faults if prev else {},
            true_soil=prev.true_soil if prev else None,
            true_velocity=prev.true_velocity if prev else None,
        )
        st.next_update_at = (datetime.now(timezone.utc) + timedelta(seconds=interval)).isoformat(timespec="seconds")
        self.stations[zone_id] = st
        return st

    def stop(self, zone_id: str) -> Station | None:
        st = self.stations.get(zone_id)
        if st:
            st.running, st.next_update_at = False, None
        return st

    def due(self) -> list[Station]:
        now = datetime.now(timezone.utc)
        return [s for s in self.stations.values() if s.running and
                (not s.next_update_at or datetime.fromisoformat(s.next_update_at) <= now)]

    def next_reading(self, st: Station, zone: dict, cur: dict) -> dict:
        m = MODES[st.mode]
        h = m["hours"]
        rng = np.random.default_rng()
        thr = zone["thresholds"]
        sus = zone["susceptibility"]["index"]

        # --- rain with momentum (a storm does not stop between readings)
        st.rain_intensity = min(m["rain_target"], st.rain_intensity + m["rain_climb"])
        target = st.baseline_rate * st.rain_intensity
        floor = 0.75 * target if m["rain_climb"] > 0 else 0.0
        st.rain_rate = float(np.clip(0.55 * st.rain_rate + 0.45 * target + rng.normal(0, 0.15 * max(target, 1)), floor, 140))
        r1 = st.rain_rate
        out = dict(cur)
        out["rainfall_1h"] = round(r1, 1)
        out["rainfall_intensity"] = round(r1, 1)
        for key, window in WINDOW_HOURS.items():
            prev = float(cur.get(key) or 0)
            out[key] = round(max(0.0, prev * (1 - min(h / window, 1)) + r1 * h), 1)
        out["rainfall_6h"] = max(out["rainfall_6h"], out["rainfall_1h"])
        out["rainfall_24h"] = max(out["rainfall_24h"], out["rainfall_6h"])
        out["rainfall_7d"] = max(out["rainfall_7d"], out["rainfall_24h"])
        out["rainfall_30d"] = max(out["rainfall_30d"], out["rainfall_7d"])
        out["rainfall_90d"] = max(out["rainfall_90d"], out["rainfall_30d"])
        out["rain_gauge_b_24h"] = round(out["rainfall_24h"] * float(rng.uniform(0.95, 1.05)), 1)
        normal_24h = max(8.0, out["rainfall_30d"] / 30)
        out["rainfall_anomaly"] = round(out["rainfall_24h"] / normal_24h, 2)
        out["forecast_24h"] = round(max(0.0, r1 * 24 * float(rng.uniform(0.7, 1.1))), 1)

        # --- hydrology: soil lags rain
        eq = float(np.clip(24 + 0.055 * out["rainfall_7d"] + 0.045 * out["rainfall_24h"]
                           + 0.0065 * out["rainfall_30d"] + 0.0015 * out["rainfall_90d"]
                           - 0.10 * (zone["slope_deg"] - 30) + 14 * sus, 8, 100))
        soil = st.true_soil if st.true_soil is not None else float(cur.get("soil_moisture", 40))
        soil = soil + (eq - soil) * min(0.45, 0.10 * h) + m["soil_push"]
        out["soil_moisture"] = round(float(np.clip(soil, 8, 98.5)), 1)
        out["saturation"] = round(min(100.0, out["soil_moisture"] / 0.92), 1)
        out["antecedent_wetness"] = round(min(100.0, 100 * (0.6 * out["rainfall_30d"] / 900 + 0.4 * out["rainfall_90d"] / 2600)), 1)
        out["drainage"] = "POOR" if out["soil_moisture"] > 80 else "IMPEDED" if out["soil_moisture"] > 62 else "GOOD"

        # --- simulated deformation: movement follows saturation
        st.true_soil = out["soil_moisture"]
        wet_excess = max(0.0, st.true_soil - 0.80 * thr["soil_moisture"]) / 15
        v_old = st.true_velocity if st.true_velocity is not None else float(cur.get("displacement_velocity", 0.05))
        creep = m["creep"] * (st.readings + 1)  # deformation-only events build over time
        v_target = 0.02 + 0.05 * sus + 1.6 * (0.4 + sus) * wet_excess ** 1.6 + creep
        v_new = max(0.0, v_old + (v_target - v_old) * 0.55 + rng.normal(0, 0.02 * max(v_target, 0.1)))
        st.true_velocity = v_new
        out["displacement_velocity"] = round(v_new, 3)
        out["displacement_acceleration"] = round((v_new - v_old) / h, 4)
        inc = v_new * h
        out["displacement"] = round(float(cur.get("displacement", 5)) + inc, 2)
        out["crack_width"] = round(float(cur.get("crack_width", 1)) + 0.035 * inc, 2)
        out["tilt"] = round(float(cur.get("tilt", 0.05)) + 0.004 * inc, 3)
        out["vibration"] = round(0.15 + 0.35 * v_new + abs(rng.normal(0, 0.05)), 2)

        temp = float(cur.get("temperature", 22))
        out["temperature"] = round(float(np.clip(0.8 * temp + 0.2 * (temp - 0.06 * r1 + 0.1 * h), -5, 40)), 1)

        # --- injected faults (for the anomaly engine / data-health demo)
        if st.faults.get("soil_moisture") == "STUCK_HIGH":
            out["soil_moisture"] = 99.0
        if st.faults.get("rain_gauge_b") == "DROPOUT":
            out["rain_gauge_b_24h"] = round(out["rainfall_24h"] * 0.2, 1)
        if st.faults.get("extensometer") == "SPIKE":
            out["displacement_velocity"] = round(v_new * 6 + 1.5, 3)
            out["displacement_acceleration"] = round((out["displacement_velocity"] - v_old) / h, 4)

        out["simulated_hours"] = round(float(cur.get("simulated_hours", 0)) + h, 1)
        out["timestamp"] = utc_now_iso()
        out["data_source"] = "SIMULATED_SENSOR"
        out["station_id"] = f"SIM-{zone['id']}"
        return out

    def record(self, st: Station, reading: dict, state: str, score: int) -> None:
        st.readings += 1
        st.last_reading_at = reading["timestamp"]
        st.next_update_at = (datetime.now(timezone.utc) + timedelta(seconds=st.interval_seconds)).isoformat(timespec="seconds")
        st.recent.append({
            "time": reading["timestamp"][11:19], "timestamp": reading["timestamp"],
            "simulated_hours": reading["simulated_hours"],
            "rainfall_1h": reading["rainfall_1h"], "rainfall_24h": reading["rainfall_24h"],
            "rainfall_7d": reading["rainfall_7d"], "rainfall_30d": reading["rainfall_30d"],
            "rainfall_90d": reading["rainfall_90d"], "soil_moisture": reading["soil_moisture"],
            "displacement": reading["displacement"], "displacement_velocity": reading["displacement_velocity"],
            "displacement_acceleration": reading["displacement_acceleration"],
            "crack_width": reading["crack_width"], "tilt": reading["tilt"],
            "state": state, "score": score,
        })
        st.recent = st.recent[-60:]


simulator = SensorSimulator()
