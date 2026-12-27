"""Demo director — the hero demonstration, step by step.

Stages 1-4 feed readings into platform.ingest(). The readings are built from
the chosen zone's own thresholds, so any zone can be the demo location, and the
states that appear are whatever the engines conclude — nothing is scripted
except the inputs. Later stages drive the (simulated) communication workflow
through the same service methods the UI buttons call.
"""

from __future__ import annotations

from datetime import datetime, timezone

from ..core.sensors import simulator
from ..utils.timeutils import utc_now_iso

SCENARIOS = {
    "hero": {
        "title": "Mangan Slope emergency — full lifecycle",
        "stages": ["normal", "rain", "wetness", "deformation", "acceleration", "warning",
                   "call_no_signal", "message_fallback", "acknowledge", "dispatch", "ease", "resolve"],
    },
    "no_signal": {
        "title": "No-signal emergency — message fallback",
        "stages": ["normal", "rapid_escalation", "warning", "call_no_signal", "message_fallback",
                   "acknowledge", "dispatch", "ease", "resolve"],
    },
}

STAGE_INFO = {
    "normal": ("Normal conditions", "Simulated sensor connected. All signals inside their site thresholds."),
    "rain": ("Rainfall increases", "24-hour rainfall climbs toward the site's rainfall trigger."),
    "wetness": ("Soil wetness increases", "Soil moisture approaches saturation. Two signals now agree."),
    "deformation": ("Ground movement detected", "Simulated deformation sensor shows the slope moving faster than its trigger."),
    "acceleration": ("Movement accelerating", "Displacement velocity rises across consecutive readings. Multi-signal confirmation evaluates."),
    "rapid_escalation": ("Rapid escalation", "Rain, saturation and accelerating movement arrive together."),
    "warning": ("Public warning and SOS", "Geo-targeted simulated public alert issued; SOS delivered to simulated recipients."),
    "call_no_signal": ("Resident calls authority — no signal", "The simulated call cannot connect. The message fallback is offered immediately."),
    "message_fallback": ("Message fallback sent", "Emergency message sent with the zone location attached — simulated."),
    "acknowledge": ("Authority acknowledges", "Police acknowledge the SOS and the resident's message — simulated."),
    "dispatch": ("Response dispatched", "Simulated police, disaster management, search & rescue and medical teams dispatched."),
    "ease": ("Conditions ease", "Rain stops and ground movement decelerates."),
    "resolve": ("Incident resolved", "Incident closed. The full record is available for replay."),
}


def _profile(zone: dict, stage: str) -> dict:
    """Target values for a stage, relative to the zone's own thresholds."""
    t = zone["thresholds"]
    v, acc = t["displacement_velocity"], t["displacement_acceleration"]
    return {
        "normal": dict(r24=0.30 * t["rainfall_24h"], r7=0.45 * t["rainfall_7d"], soil=0.70 * t["soil_moisture"], vel=0.08 * v),
        "rain": dict(r24=0.90 * t["rainfall_24h"], r7=0.85 * t["rainfall_7d"], soil=0.80 * t["soil_moisture"], vel=0.12 * v),
        "wetness": dict(r24=1.05 * t["rainfall_24h"], r7=1.00 * t["rainfall_7d"], soil=0.95 * t["soil_moisture"], vel=0.25 * v),
        "deformation": dict(r24=1.15 * t["rainfall_24h"], r7=1.10 * t["rainfall_7d"], soil=0.98 * t["soil_moisture"], vel=0.85 * v),
        "acceleration": dict(r24=1.25 * t["rainfall_24h"], r7=1.20 * t["rainfall_7d"], soil=1.00 * t["soil_moisture"], vel=1.70 * v),
        "ease": dict(r24=0.25 * t["rainfall_24h"], r7=0.60 * t["rainfall_7d"], soil=0.72 * t["soil_moisture"], vel=0.10 * v),
    }[stage]


def _feed(platform, zone_id: str, target: dict, steps: int = 3, hours: float = 2.0) -> dict:
    """Walk the zone from its current reading to `target` over a few readings."""
    zone = platform.zones[zone_id]
    a = None
    for i in range(1, steps + 1):
        cur = platform.readings[zone_id]
        f = 1.0 / (steps - i + 1)
        r24 = cur["rainfall_24h"] + (target["r24"] - cur["rainfall_24h"]) * f
        r7 = cur["rainfall_7d"] + (target["r7"] - cur["rainfall_7d"]) * f
        soil = cur["soil_moisture"] + (target["soil"] - cur["soil_moisture"]) * f
        vel = max(0.0, cur["displacement_velocity"] + (target["vel"] - cur["displacement_velocity"]) * f)
        nxt = dict(cur)
        nxt.update(
            rainfall_1h=round(r24 / 9, 1), rainfall_intensity=round(r24 / 9, 1), rainfall_6h=round(r24 * 0.5, 1),
            rainfall_24h=round(r24, 1), rain_gauge_b_24h=round(r24 * 1.02, 1), rainfall_7d=round(max(r7, r24), 1),
            rainfall_30d=round(max(cur["rainfall_30d"], r7) + r24 * 0.2, 1),
            rainfall_90d=round(max(cur["rainfall_90d"], cur["rainfall_30d"]) + r24 * 0.2, 1),
            soil_moisture=round(soil, 1), saturation=round(min(100, soil / 0.92), 1),
            drainage="POOR" if soil > 80 else "IMPEDED" if soil > 62 else "GOOD",
            displacement_velocity=round(vel, 3),
            displacement_acceleration=round((vel - cur["displacement_velocity"]) / hours, 4),
            displacement=round(cur["displacement"] + vel * hours, 2),
            crack_width=round(cur["crack_width"] + 0.035 * vel * hours, 2),
            tilt=round(cur["tilt"] + 0.004 * vel * hours, 3),
            vibration=round(0.15 + 0.35 * vel, 2),
            rainfall_anomaly=round(r24 / max(8.0, cur["rainfall_30d"] / 30), 2),
            simulated_hours=round(cur.get("simulated_hours", 0) + hours, 1),
            timestamp=utc_now_iso(), data_source="SIMULATED_SENSOR", station_id=f"SIM-{zone_id}",
        )
        # ingest and the station record are one operation: take the lock once so
        # the background ticker cannot interleave with them.
        with platform.lock:
            a = platform.ingest(zone_id, nxt)
            station = simulator.stations.get(zone_id)
            if station:
                simulator.record(station, nxt, a["state"], a["score"])
    return a


class DemoDirector:
    """Holds no references to platform dictionaries.

    Only a zone id and its own stage list are kept; zones, readings and
    assessments are fetched from the platform on every step, so a restart can
    never leave the director pointing at a previous generation's state.
    """

    def __init__(self) -> None:
        self.state: dict | None = None
        self.restarting = False

    def status(self, platform) -> dict:
        common = {"restarting": self.restarting or platform.rebuilding,
                  "platform_ready": platform.ready, "generation": platform.state.generation,
                  "scenarios": [{"key": k, "title": v["title"]} for k, v in SCENARIOS.items()]}
        if not self.state:
            return {"active": False, **common}
        s = self.state
        zid = s["zone_id"]
        if zid not in platform.zones:      # zone gone (shouldn't happen): report honestly
            return {"active": False, **common, "note": "Demo zone is not in the current platform state."}
        return {**s, "active": True, **common,
                "zone": platform.zone_brief(zid),
                "incident_id": (platform.active_incident(zid) or {}).get("id") or s.get("incident_id"),
                "notice": "Demo mode — every state shown is computed by the engines from the stage inputs."}

    def start(self, platform, scenario: str, zone_id: str, auto: bool, interval: int) -> dict:
        self.restarting = True
        self.state = None                      # drop the previous run before rebuilding
        try:
            platform.seed()                    # atomic: old state serves requests until the swap
        finally:
            self.restarting = False
        scenario = scenario if scenario in SCENARIOS else "hero"
        platform.start_sensor(zone_id, "NORMAL", 3600)  # visible station, driven by the director
        self.state = {
            "scenario": scenario, "title": SCENARIOS[scenario]["title"], "zone_id": zone_id,
            "index": -1, "auto": auto, "interval": interval, "last_step_at": None,
            "stages": [{"key": k, "title": STAGE_INFO[k][0], "caption": STAGE_INFO[k][1], "done": False,
                        "at": None, "state_after": None} for k in SCENARIOS[scenario]["stages"]],
            "request_id": None, "incident_id": None, "log": [],
        }
        self.step(platform)
        return self.status(platform)

    def step(self, platform) -> dict:
        s = self.state
        if not s or s["index"] >= len(s["stages"]) - 1:
            return self.status(platform)
        s["index"] += 1
        stage = s["stages"][s["index"]]
        zid = s["zone_id"]
        zone = platform.zones[zid]
        key = stage["key"]

        if key in ("normal", "rain", "wetness", "deformation", "acceleration", "ease"):
            _feed(platform, zid, _profile(zone, key), steps=3 if key != "normal" else 1)
        elif key == "rapid_escalation":
            for k in ("rain", "wetness", "deformation", "acceleration"):
                _feed(platform, zid, _profile(zone, k), steps=2)
        elif key == "warning":
            inc = platform.active_incident(zid)
            if inc:
                s["incident_id"] = inc["id"]
                sos = platform.sos_by_id(inc["sos_id"])
                if sos:
                    platform.sos_action(sos["id"], "receive", None, "system", None)
        elif key == "call_no_signal":
            r = platform.emergency_call(zid, "Police / Local Emergency", no_signal=True)
            platform.simulate_call_failure(r["id"])
            s["request_id"] = r["id"]
        elif key == "message_fallback":
            r = platform.emergency_message(zid, None, True, "Local Emergency Response", req_id=s["request_id"],
                                           incident_type="Possible landslide emergency — person needs help")
            platform.simulate_message_delivery(r["id"])
            s["request_id"] = r["id"]
        elif key == "acknowledge":
            inc = platform.active_incident(zid)
            if inc and inc.get("sos_id"):
                platform.sos_action(inc["sos_id"], "acknowledge", "police", f"{zone['town']} police station", None)
            if s["request_id"]:
                platform.emergency_acknowledge(s["request_id"], f"{zone['town']} police station")
        elif key == "dispatch":
            if s["request_id"]:
                platform.emergency_dispatch(s["request_id"], ["Police", "Disaster Management", "Search & Rescue", "Medical"])
            inc = platform.active_incident(zid)
            if inc and inc.get("sos_id"):
                platform.sos_action(inc["sos_id"], "respond", "ddma", "District disaster management team", "Teams dispatched")
        elif key == "resolve":
            inc = platform.active_incident(zid)
            if inc:
                s["incident_id"] = inc["id"]
                platform.resolve_incident(inc["id"], "District disaster management team", "Slope inspected, area cleared")
            platform.stop_sensor(zid)

        stage.update(done=True, at=utc_now_iso(), state_after=platform.assessments[zid]["state"])
        s["last_step_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        s["log"].append({"at": stage["at"], "stage": stage["title"], "state": stage["state_after"]})
        return self.status(platform)

    def tick(self, platform) -> None:
        s = self.state
        if not s or not s["auto"] or s["index"] >= len(s["stages"]) - 1 or not s["last_step_at"]:
            return
        if (datetime.now(timezone.utc) - datetime.fromisoformat(s["last_step_at"])).total_seconds() >= s["interval"]:
            self.step(platform)

    def set_auto(self, auto: bool, interval: int | None) -> None:
        if self.state:
            self.state["auto"] = auto
            if interval:
                self.state["interval"] = interval

    def reset(self, platform) -> dict:
        self.state = None
        self.restarting = True
        try:
            platform.seed()
        finally:
            self.restarting = False
        return self.status(platform)


director = DemoDirector()
