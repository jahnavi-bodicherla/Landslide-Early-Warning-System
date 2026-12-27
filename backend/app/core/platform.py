"""The platform: one authoritative in-memory store, optionally mirrored to MongoDB.

Every reading — baseline, simulated sensor, demo step — enters through
`ingest()`. That single path runs the assessment pipeline, records escalation
memory, raises alerts, opens incidents, issues the simulated public warning and
SOS, and captures replay frames. Nothing else changes a zone's risk state.

State consistency
-----------------
All mutable state lives in a single `PlatformState` (see `state.py`). A restart
builds a complete new state off to the side and then swaps it in with one
assignment, under a lock created once in `__init__` that survives every
restart. Consequences:

  * an API request never sees a half-built platform — no KeyError, no 404 for a
    zone that exists;
  * the previous state keeps serving requests for the few seconds a rebuild
    takes, so there is no downtime window at all;
  * every method takes its own snapshot (`st = self._state`) and uses it for
    the whole call, so a swap midway cannot mix two generations.
"""

from __future__ import annotations

import functools
import logging
import threading
from datetime import datetime, timezone

from ..comms import communication_service as comms
from ..comms import emergency_request_service as ers
from ..comms import call_simulation, location_attachment, message_simulation
from ..comms.incident_report_service import SEVERITY_PRIORITY, validate
from ..database.mongo import mongo
from ..engines.pipeline import assess
from ..engines.states import RANK
from ..engines.thresholds import build_threshold_profile
from ..engines.zones import build_zones
from ..ml.predictor import predictor
from ..ops import notifications as N
from ..ops import public_warning, recommend, response_ops
from ..services import sos_service
from ..utils.timeutils import utc_now_iso
from .sensors import INSTRUMENT_LABEL, baseline_health, baseline_reading, daily_series, simulator
from .state import STATE_FIELDS, PlatformState

log = logging.getLogger("alie.platform")

def _now() -> datetime:
    return datetime.now(timezone.utc)


class Platform:
    def __init__(self) -> None:
        # Created ONCE, here. Never recreated by seed() — a lock that did not
        # survive a restart would protect nothing during the restart itself.
        self._lock = threading.RLock()
        self._state = PlatformState()
        self._rebuilding = False

    # ================================================================ state
    @property
    def state(self) -> PlatformState:
        """Atomic snapshot. Assignment to `self._state` is the only way this changes."""
        return self._state

    @property
    def lock(self):
        """The platform lock. Callers that touch platform state and the sensor
        simulator together must hold it for the whole operation."""
        return self._lock

    @property
    def ready(self) -> bool:
        return self._state.ready

    @property
    def rebuilding(self) -> bool:
        return self._rebuilding

    # Existing code (routes, ops modules, the demo director) reads
    # `platform.zones`, `platform.alerts` and so on. Those names resolve to the
    # current state object.
    def __getattr__(self, name: str):
        if name in STATE_FIELDS:
            return getattr(self.__dict__["_state"], name)
        raise AttributeError(name)

    def __setattr__(self, name: str, value) -> None:
        if name in STATE_FIELDS and "_state" in self.__dict__:
            setattr(self._state, name, value)
        else:
            object.__setattr__(self, name, value)

    # ================================================================ setup
    def _build_state(self) -> PlatformState:
        """Build a complete state WITHOUT touching the live one.

        Nothing here reads or writes `self._state`, so requests continue to be
        served from the current state for the whole rebuild.
        """
        st = PlatformState(generation=self._state.generation + 1, teams=response_ops.build_teams())
        zones = build_zones()
        for z in zones:
            zid = z["id"]
            st.zones[zid] = z
            series = daily_series(z)
            st.daily[zid] = series
            st.readings[zid] = baseline_reading(z, series[-1])
            st.health[zid] = baseline_health(z)
            st.recent[zid] = []
            st.memory[zid] = []
            st.frames[zid] = []
        # One batched model call for all zones instead of 160 separate ones:
        # same model, same inputs, ~10x faster rebuild and a shorter restart.
        probs = predictor.predict_many([st.readings[z["id"]] for z in zones])
        for z, prob in zip(zones, probs):
            zid = z["id"]
            a = assess(z, st.readings[zid], None, st.health[zid], [], None, rf_probability=prob)
            st.assessments[zid] = a
            if RANK[a["state"]] >= RANK["WATCH"]:
                self._remember_in(st, z, None, a)
            if RANK[a["state"]] >= RANK["PREPARE"]:
                self._raise_alert_in(st, z, a)
            if a["fused"]["guard_active"]:
                st.guard_activations += 1
        st.seeded_at = utc_now_iso()
        st.ready = True
        if not st.is_consistent():   # a zone without its reading/assessment must never ship
            raise RuntimeError("Rebuilt platform state is inconsistent; keeping the previous state")
        return st

    def seed(self) -> None:
        """Rebuild everything, then swap it in atomically."""
        log.info("DEMO RESTART STARTED (generation %d)", self._state.generation + 1)
        self._rebuilding = True
        try:
            new_state = self._build_state()             # slow work, no lock held
            log.info("STATE REBUILT: %d zones, %d alerts", len(new_state.zones), len(new_state.alerts))
            with self._lock:                            # swap: O(1)
                simulator.clear()                       # stations belong to the old generation
                self._state = new_state
            log.info("STATE SWAPPED (generation %d)", new_state.generation)
        finally:
            self._rebuilding = False
        st = self._state
        self.notify("SYSTEM", "Platform initialised", f"{len(st.zones)} simulated monitoring zones loaded.")
        if mongo.connected:
            mongo.upsert_many("monitoring_zones", list(st.zones.values()))
            mongo.upsert_many("threshold_profiles", [{"id": k, **z["thresholds"]} for k, z in st.zones.items()])
        log.info("DEMO READY (generation %d)", st.generation)

    def zone_briefs(self) -> list[dict]:
        """Every zone brief from ONE snapshot, so the map never mixes generations."""
        st = self._state
        return [self.zone_brief(zid, st) for zid in st.zones]

    # ============================================================ ingestion
    def ingest(self, zone_id: str, reading: dict) -> dict:
        st = self._state
        z = st.zones[zone_id]
        prev_reading = st.readings.get(zone_id)
        prev = st.assessments.get(zone_id)
        st.prev_readings[zone_id] = prev_reading
        st.readings[zone_id] = reading
        st.recent[zone_id] = (st.recent[zone_id] + [reading])[-30:]
        for inst, h in st.health[zone_id].items():
            if h["status"] != "OFFLINE":
                h["last_reading"] = reading["timestamp"]

        a = assess(z, reading, prev_reading, st.health[zone_id], st.recent[zone_id], prev)
        st.assessments[zone_id] = a
        if a["fused"]["guard_active"]:
            st.guard_activations += 1

        if prev and prev["state"] != a["state"]:
            self._remember(z, prev, a)
            if RANK[a["state"]] > RANK[prev["state"]]:
                self.notify("WARNING" if a["state"] != "EMERGENCY" else "EMERGENCY",
                            f"{z['name']} entered {a['state']}", a["explanation"]["sentence"], zone_id)
        self._frame(zone_id, a)

        if RANK[a["state"]] >= RANK["PREPARE"]:
            self._raise_alert(z, a)
        if a["state"] == "EMERGENCY":
            self._open_emergency(z, a)

        mongo.insert("sensor_readings", {"zone_id": zone_id, **reading})
        mongo.insert("risk_assessments", {"zone_id": zone_id, "state": a["state"], "score": a["score"], "at": a["timestamp"]})
        return a

    # ---------------------------------------------------- escalation memory
    def _remember(self, z: dict, prev: dict | None, a: dict) -> None:
        self._remember_in(self._state, z, prev, a)

    def _remember_in(self, st, z: dict, prev: dict | None, a: dict) -> None:
        mem = st.memory[z["id"]]
        entry = {
            "at": a["timestamp"],
            "simulated_hours": st.readings[z["id"]].get("simulated_hours", 0),
            "from": prev["state"] if prev else "STABLE",
            "to": a["state"],
            "evidence": [s["label"] for s in a["signals"].values() if s["confirmed"]],
            "summary": a["explanation"]["sentence"],
            "thresholds": a["thresholds"],
            "confidence": a["confidence"]["value"],
            "evidence_quality": a["confidence"]["evidence_quality"],
            "score": a["score"],
        }
        if a["state"] == "STABLE":
            entry["summary"] = "Conditions returned to stable."
        mem.append(entry)
        mongo.insert("risk_assessments", {"zone_id": z["id"], "transition": entry})

    def escalation_memory(self, zone_id: str) -> dict:
        st = self._state
        mem = st.memory.get(zone_id, [])
        # The current episode starts at the last return to STABLE.
        start = 0
        for i, m in enumerate(mem):
            if m["to"] == "STABLE":
                start = i + 1
        episode = mem[start:]
        began = None
        if episode:
            mins = (_now() - datetime.fromisoformat(episode[0]["at"])).total_seconds() / 60
            began = f"Escalation began {int(mins)} minute{'s' if int(mins) != 1 else ''} ago (wall-clock)."
        return {"transitions": mem, "current_episode": episode, "began": began,
                "trajectory": " → ".join(["STABLE"] + [m["to"] for m in episode]) if episode else None,
                "note": "Recorded as transitions happen. Nothing here is back-filled."}

    # -------------------------------------------------------- replay frames
    def _frame(self, zone_id: str, a: dict, event: str | None = None, category: str | None = None) -> None:
        st = self._state
        b = a["impact"]["boundary"]
        frame = {"at": utc_now_iso(), "simulated_hours": st.readings[zone_id].get("simulated_hours", 0),
                 "state": a["state"], "score": a["score"], "radius_km": b["radius_km"], "area_km2": b["area_km2"],
                 "polygon": b["polygon"],
                 "signals": {k: v["confirmed"] for k, v in a["signals"].items()},
                 "event": event, "category": category or ("reading" if not event else "event")}
        st.frames[zone_id] = (st.frames[zone_id] + [frame])[-120:]
        inc = self.active_incident(zone_id)
        if inc:
            inc["frames"].append(frame)

    def _event(self, zone_id: str, text: str, category: str, incident: dict | None = None) -> None:
        st = self._state
        self._frame(zone_id, st.assessments[zone_id], event=text, category=category)
        inc = incident or self.active_incident(zone_id)
        if inc:
            inc["timeline"].append({"at": utc_now_iso(), "event": text, "category": category})

    # ================================================================ alerts
    def _raise_alert(self, z: dict, a: dict) -> dict:
        return self._raise_alert_in(self._state, z, a)

    def _raise_alert_in(self, st, z: dict, a: dict) -> dict:
        alert = next((x for x in st.alerts if x["zone_id"] == z["id"] and x["status"] != "RESOLVED"), None)
        fields = {
            "state": a["state"], "score": a["score"], "trigger": a["explanation"]["sentence"],
            "confirmed_signals": [s["label"] for s in a["signals"].values() if s["confirmed"]],
            "confidence": a["confidence"]["value"], "evidence_quality": a["confidence"]["evidence_quality"],
            "updated_at": a["timestamp"],
        }
        if alert:
            if RANK[a["state"]] > RANK[alert["peak_state"]]:
                alert["peak_state"] = a["state"]
            alert.update(fields)
            return alert
        st.alert_counter += 1
        alert = {"id": f"ALT-{_now():%Y%m%d}-{st.alert_counter:04d}", "zone_id": z["id"], "zone_code": z["code"],
                 "name": z["name"], "state_name": z["state"], "district": z["district"], "lat": z["lat"], "lon": z["lon"],
                 "status": "ACTIVE", "created_at": a["timestamp"], "peak_state": a["state"],
                 "incident_id": None, "warning_id": None, "sos_id": None, "acknowledged_by": None,
                 "recommended": recommend.for_state(a["state"]), **fields}
        st.alerts.insert(0, alert)
        mongo.insert("alerts", alert)
        return alert

    def alert_view(self, alert: dict) -> dict:
        w = self.warning(alert.get("warning_id")) if alert.get("warning_id") else None
        s = self.sos_by_id(alert.get("sos_id")) if alert.get("sos_id") else None
        inc = self.incident(alert.get("incident_id")) if alert.get("incident_id") else None
        return {**alert,
                "public_warning_status": w["delivery_status"] if w else "NOT_ISSUED",
                "sos_status": s["status"] if s else "NONE",
                "response_status": self.response_summary(inc)["response"] if inc else "NOT_STARTED"}

    def acknowledge_alert(self, alert_id: str, actor: str) -> dict | None:
        st = self._state
        al = next((x for x in st.alerts if x["id"] == alert_id), None)
        if not al or al["status"] == "RESOLVED":
            return None
        al["status"], al["acknowledged_by"] = "ACKNOWLEDGED", actor
        if al.get("incident_id"):
            inc = self.incident(al["incident_id"])
            if inc:
                inc["timeline"].append({"at": utc_now_iso(), "event": f"Alert acknowledged by {actor}", "category": "response"})
        return al

    def resolve_alert(self, alert_id: str, actor: str) -> dict | None:
        st = self._state
        al = next((x for x in st.alerts if x["id"] == alert_id), None)
        if not al:
            return None
        al["status"], al["resolved_at"] = "RESOLVED", utc_now_iso()
        return al

    # ========================================================= incidents
    def active_incident(self, zone_id: str) -> dict | None:
        st = self._state
        return next((i for i in st.incidents if i["zone_id"] == zone_id and i["status"] == "ACTIVE"), None)

    def incident(self, incident_id: str | None) -> dict | None:
        st = self._state
        return next((i for i in st.incidents if i["id"] == incident_id), None)

    def create_incident(self, zone_id: str, origin: str, cause: str | None = None, priority: str | None = None) -> dict:
        st = self._state
        existing = self.active_incident(zone_id)
        if existing:
            return existing
        z, a = st.zones[zone_id], st.assessments[zone_id]
        code = z["code"].split("-")[0]
        st.inc_counters[code] = st.inc_counters.get(code, 0) + 1
        inc = {
            "id": f"INC-{_now():%Y}-{code}-{st.inc_counters[code]:03d}",
            "zone_id": zone_id, "zone_code": z["code"], "name": z["name"], "state_name": z["state"],
            "district": z["district"], "lat": z["lat"], "lon": z["lon"],
            "priority": priority or ("P1" if a["state"] == "EMERGENCY" else "P2"),
            "status": "ACTIVE", "origin": origin,
            "cause": cause or " + ".join(s["label"].lower() for s in a["signals"].values() if s["confirmed"]) or a["explanation"]["sentence"],
            "opened_at": utc_now_iso(), "resolved_at": None,
            "state_at_open": a["state"], "warning_id": None, "sos_id": None,
            "emergency_ids": [], "team_ids": [],
            "exposure": a["impact"], "recommended": recommend.for_state(a["state"] if RANK[a["state"]] >= 2 else "PREPARE"),
            "memory": self.escalation_memory(zone_id)["current_episode"],
            "timeline": [{"at": m["at"], "event": f"{m['from']} → {m['to']}: {', '.join(m['evidence']) or 'no confirmed signal'}",
                          "category": "state"} for m in self.escalation_memory(zone_id)["current_episode"]],
            "frames": list(st.frames[zone_id]),
            "is_simulation": True,
        }
        inc["timeline"].append({"at": utc_now_iso(), "event": f"Incident {inc['id']} opened ({origin.replace('_', ' ').lower()})", "category": "incident"})
        st.incidents.insert(0, inc)
        al = next((x for x in st.alerts if x["zone_id"] == zone_id and x["status"] != "RESOLVED"), None)
        if al:
            al["incident_id"] = inc["id"]
        self.notify("EMERGENCY", f"Incident {inc['id']} opened", f"{z['name']}, {z['state']} — priority {inc['priority']}", zone_id, inc["id"])
        mongo.insert("incidents", {k: v for k, v in inc.items() if k != "frames"})
        return inc

    def _open_emergency(self, z: dict, a: dict) -> None:
        inc = self.active_incident(z["id"]) or self.create_incident(z["id"], "AI_DETECTED")
        if not inc["warning_id"]:
            self.generate_warning(z["id"])
        if not inc["sos_id"]:
            self.generate_sos(z["id"])

    def resolve_incident(self, incident_id: str, actor: str, note: str | None = None) -> dict | None:
        st = self._state
        inc = self.incident(incident_id)
        if not inc:
            return None
        if inc["status"] == "RESOLVED":
            return inc
        zid = inc["zone_id"]
        if inc["sos_id"]:
            s = self.sos_by_id(inc["sos_id"])
            if s and s["status"] != "RESOLVED":
                sos_service.mark_resolved(s, actor, note)
        for eid in inc["emergency_ids"]:
            r = self.emergency(eid)
            if r and r["resolution_status"] != "RESOLVED":
                r.update(resolution_status="RESOLVED", response_status="RESPONSE_COMPLETED", status="RESOLVED")
                ers.event(r, f"Resolved by {actor}")
        for t in st.teams:
            if t["incident_id"] == incident_id and t["status"] != "COMPLETED":
                t["status"], t["updated_at"] = "COMPLETED", utc_now_iso()
        for al in st.alerts:
            if al["zone_id"] == zid and al["status"] != "RESOLVED":
                al["status"], al["resolved_at"] = "RESOLVED", utc_now_iso()
        self._event(zid, f"Incident resolved by {actor}" + (f" — {note}" if note else ""), "resolution", inc)
        inc["status"], inc["resolved_at"] = "RESOLVED", utc_now_iso()
        self.notify("RESPONSE", f"Incident {incident_id} resolved", f"{inc['name']} — {actor}", zid, incident_id)
        return inc

    def response_summary(self, inc: dict | None) -> dict:
        st = self._state
        if not inc:
            return {}
        s = self.sos_by_id(inc["sos_id"]) if inc.get("sos_id") else None
        rec = {r["id"]: r for r in (s["recipients"] if s else [])}
        teams = [t for t in st.teams if t["incident_id"] == inc["id"]]

        def rstat(rid: str) -> str:
            r = rec.get(rid)
            if not r:
                return "Not notified"
            return {"SENT": "Alerted", "RECEIVED": "Received", "ACKNOWLEDGED": "Acknowledged",
                    "RESPONSE_INITIATED": "Responding", "RESOLVED": "Stood down"}.get(r["delivery_status"], r["delivery_status"])

        on_scene = any(t["status"] == "ON_SCENE" for t in teams)
        response = ("Completed" if inc["status"] == "RESOLVED" and teams else "On scene" if on_scene else
                    "Initiated" if teams else "Not started")
        return {"residents": rstat("residents"), "police": rstat("police"), "disaster_management": rstat("ddma"),
                "response": response, "incident": "Resolved" if inc["status"] == "RESOLVED" else "Active",
                "teams": teams}

    # ====================================================== public warning
    def warning(self, warning_id: str | None) -> dict | None:
        st = self._state
        return next((w for w in st.warnings if w["id"] == warning_id), None)

    def generate_warning(self, zone_id: str) -> dict | None:
        st = self._state
        a = st.assessments[zone_id]
        if RANK[a["state"]] < RANK["EVACUATE"]:
            return None
        inc = self.active_incident(zone_id) or self.create_incident(zone_id, "AI_DETECTED")
        if inc["warning_id"]:
            return self.warning(inc["warning_id"])
        w = public_warning.build(st.zones[zone_id], a, inc["id"])
        w["dissemination"] = [
            {"at": a["timestamp"], "event": "AI detected emergency escalation"},
            {"at": w["issued_at"], "event": "Emergency warning generated"},
            {"at": w["issued_at"], "event": f"Risk zone identified — {w['area_detail']}"},
        ]
        st.warnings.insert(0, w)
        inc["warning_id"] = w["id"]
        for al in st.alerts:
            if al["zone_id"] == zone_id and al["status"] != "RESOLVED":
                al["warning_id"] = w["id"]
        self._event(zone_id, "Geo-targeted public warning generated (simulated)", "warning", inc)
        self.notify("PUBLIC_ALERT", "Public warning simulated", f"{w['area']} — geo-targeted simulated alert", zone_id, inc["id"])
        mongo.insert("public_warnings", {k: v for k, v in w.items() if k != "polygon"})
        return w

    # ================================================================== SOS
    def sos_by_id(self, sos_id: str | None) -> dict | None:
        st = self._state
        return next((s for s in st.sos if s["id"] == sos_id), None)

    def generate_sos(self, zone_id: str) -> dict | None:
        st = self._state
        z, a = st.zones[zone_id], st.assessments[zone_id]
        inc = self.active_incident(zone_id) or self.create_incident(zone_id, "AI_DETECTED")
        if inc["sos_id"]:
            return self.sos_by_id(inc["sos_id"])
        loc = {"id": z["id"], "name": z["name"], "state": z["state"], "district": z["district"],
               "lat": z["lat"], "lon": z["lon"], "vulnerability": {"population_exposed": a["impact"]["population_in_reach"] or z["exposure"]["population_estimate"]}}
        assessment = {"risk_level": a["state"], "risk_score": a["score"],
                      "triggered_conditions": [s["label"] for s in a["signals"].values() if s["confirmed"]] + a["rf"]["triggered_conditions"][:2],
                      "contributors": a["rf"]["contributors"],
                      "recommended_action": " ".join(recommend.for_state(a["state"])["actions"][:3])}
        s = sos_service.build_sos(loc, assessment)
        s["incident_id"] = inc["id"]
        s["origin"] = "AUTOMATIC"
        st.sos.insert(0, s)
        inc["sos_id"] = s["id"]
        for al in st.alerts:
            if al["zone_id"] == zone_id and al["status"] != "RESOLVED":
                al["sos_id"] = s["id"]
        self._event(zone_id, "SOS generated", "sos", inc)
        for r in s["recipients"]:
            self._event(zone_id, f"{r['name']} notified — simulated", "sos", inc)
        w = self.warning(inc["warning_id"])
        if w:
            for r in s["recipients"]:
                w["dissemination"].append({"at": utc_now_iso(), "event": f"{r['name']} notified — simulated"})
        self.notify("SOS", "SOS generated", f"{z['name']} — dispatched to 3 simulated recipient groups", zone_id, inc["id"])
        mongo.insert("sos_events", s)
        return s

    def sos_action(self, sos_id: str, action: str, recipient: str | None, actor: str, note: str | None) -> dict | None:
        s = self.sos_by_id(sos_id)
        if not s:
            return None
        inc = self.incident(s.get("incident_id"))
        if action == "receive":
            sos_service.mark_received(s, recipient)
        elif action == "acknowledge":
            sos_service.mark_acknowledged(s, recipient, actor, note)
            self._event(s["location_id"], f"{actor} acknowledged the SOS", "response", inc)
            self.notify("RESPONSE", "SOS acknowledged", f"{actor} — {s['location_name']}", s["location_id"], s.get("incident_id"))
        elif action == "respond":
            sos_service.mark_response(s, recipient, actor, note)
            if inc:
                self.dispatch(inc["id"], ["Police", "Disaster Management"] if recipient is None else None)
            self._event(s["location_id"], f"Response initiated — {actor}", "response", inc)
        elif action == "resolve":
            if inc:
                self.resolve_incident(inc["id"], actor, note)
            else:
                sos_service.mark_resolved(s, actor, note)
        else:
            return None
        if inc and inc["warning_id"]:
            w = self.warning(inc["warning_id"])
            if w and action in ("acknowledge", "respond"):
                w["dissemination"].append({"at": utc_now_iso(), "event": {"acknowledge": f"{actor} acknowledgement received",
                                                                          "respond": "Response initiated"}[action]})
        mongo.upsert_many("sos_events", [s])
        return s

    # ======================================================= response teams
    def dispatch(self, incident_id: str, types: list[str] | None = None) -> list[dict]:
        st = self._state
        inc = self.incident(incident_id)
        if not inc:
            return []
        types = types or ["Police", "Disaster Management", "Search & Rescue", "Medical"]
        out = []
        for t in types:
            if any(x["incident_id"] == incident_id and x["type"] == t for x in st.teams):
                continue
            team = next((x for x in st.teams if x["type"] == t and x["state"] == inc["state_name"] and x["status"] == "AVAILABLE"), None)
            if not team:
                continue
            team.update(status="DISPATCHED", incident_id=incident_id, zone_id=inc["zone_id"], updated_at=utc_now_iso())
            inc["team_ids"].append(team["id"])
            out.append(team)
            self._event(inc["zone_id"], f"{team['name']} dispatched — simulated", "response", inc)
        if out:
            self.notify("RESPONSE", "Response initiated", f"{len(out)} simulated team(s) dispatched to {inc['name']}", inc["zone_id"], incident_id)
            mongo.insert("response_actions", {"incident_id": incident_id, "teams": [t["id"] for t in out], "at": utc_now_iso()})
        return out

    # ================================================ emergency assistance
    def emergency(self, req_id: str) -> dict | None:
        st = self._state
        return next((r for r in st.emergencies if r["id"] == req_id), None)

    def _new_request(self, zone_id: str, **kw) -> dict:
        st = self._state
        a = st.assessments[zone_id]
        inc = self.active_incident(zone_id)
        r = ers.new(st.zones[zone_id], a["state"], inc["id"] if inc else None, **kw)
        st.emergencies.insert(0, r)
        return r

    def _link_request(self, r: dict, text: str, category: str = "communication") -> None:
        ers.event(r, text)
        inc = self.incident(r["incident_id"]) if r.get("incident_id") else None
        if inc:
            if r["id"] not in inc["emergency_ids"]:
                inc["emergency_ids"].append(r["id"])
            self._event(r["location_id"], text, category, inc)

    def emergency_call(self, zone_id: str, authority: str, no_signal: bool) -> dict:
        r = self._new_request(zone_id, channel="CALL")
        r["call"] = comms.dispatch_call(authority, no_signal)
        r["call_status"] = r["call"]["status"]
        self._link_request(r, f"Emergency call initiated to {r['call']['authority']} — simulated")
        return r

    def simulate_call_failure(self, req_id: str, reason: str = "NO_SIGNAL") -> dict | None:
        r = self.emergency(req_id)
        if not r or not r.get("call"):
            return None
        call_simulation.fail(r["call"], reason)
        r["call_status"] = "CALL_FAILED"
        self._link_request(r, "Call failed — no signal. Message fallback offered.")
        self.notify("COMMUNICATION", "Emergency call unavailable", "Message fallback offered to the resident", r["location_id"], r.get("incident_id"))
        return r

    def emergency_message(self, zone_id: str, text: str | None, attach_location: bool, recipient: str,
                          req_id: str | None = None, incident_type: str | None = None) -> dict:
        st = self._state
        r = self.emergency(req_id) if req_id else None
        if not r:
            r = self._new_request(zone_id, channel="MESSAGE", incident_type=incident_type or "Possible landslide emergency")
        z = st.zones[r["location_id"]]
        ers.event(r, "Emergency message composed")
        if attach_location:
            r["location"] = location_attachment.attach(z, st.assessments[z["id"]]["state"], r.get("incident_id"))
            r["location_status"] = "LOCATION_ATTACHED"
            self._link_request(r, "Location attached")
        else:
            r["location_status"] = "LOCATION_UNAVAILABLE"
        r["message"] = comms.dispatch_message(z, text, recipient)
        r["message_status"] = r["message"]["status"]
        r["channel"] = "MESSAGE" if not r.get("call") else "CALL_THEN_MESSAGE"
        self._link_request(r, f"Emergency message sent to {recipient} — simulated")
        self.notify("EMERGENCY_REPORT", "New emergency message", f"{z['name']} — location {'attached' if attach_location else 'not attached'}", z["id"], r.get("incident_id"))
        return r

    def simulate_message_delivery(self, req_id: str) -> dict | None:
        r = self.emergency(req_id)
        if not r or not r.get("message"):
            return None
        if r["message"]["status"] == "MESSAGE_SENT":
            message_simulation.deliver_now(r["message"])
            r["message_status"] = "DELIVERED"
            self._link_request(r, "Authority received the message — simulated")
        return r

    def emergency_report(self, zone_id: str, incident_type: str, description: str, severity: str, reporter: str) -> dict:
        st = self._state
        t, s = validate(incident_type, severity)
        inc = self.active_incident(zone_id) or self.create_incident(
            zone_id, "RESIDENT_REPORT", cause=f"Reported: {t.lower()}", priority=SEVERITY_PRIORITY[s])
        r = self._new_request(zone_id, channel="REPORT", incident_type=t, description=description, severity=s, reporter=reporter)
        r["incident_id"] = inc["id"]
        r["location"] = location_attachment.attach(st.zones[zone_id], st.assessments[zone_id]["state"], inc["id"])
        r["location_status"] = "LOCATION_ATTACHED"
        self._link_request(r, f"Emergency report received: {t} ({s})", "report")
        self._link_request(r, "Location attached")
        self.notify("EMERGENCY_REPORT", "New emergency report", f"{t} — {st.zones[zone_id]['name']} ({s})", zone_id, inc["id"])
        mongo.insert("emergency_requests", r)
        return r

    def emergency_acknowledge(self, req_id: str, actor: str) -> dict | None:
        r = self.emergency(req_id)
        if not r:
            return None
        if r.get("message") and r["message"]["status"] in ("MESSAGE_SENT", "DELIVERED"):
            r["message"]["status"] = r["message_status"] = "MESSAGE_ACKNOWLEDGED"
        r["acknowledgement_status"], r["status"] = "ACKNOWLEDGED", "ACKNOWLEDGED"
        self._link_request(r, f"Authority acknowledged — {actor} (simulated)", "response")
        self.notify("RESPONSE", "Emergency request acknowledged", f"{actor} — {r['zone_name']}", r["location_id"], r.get("incident_id"))
        return r

    def emergency_dispatch(self, req_id: str, types: list[str] | None) -> dict | None:
        r = self.emergency(req_id)
        if not r:
            return None
        if not r.get("incident_id"):
            inc = self.active_incident(r["location_id"]) or self.create_incident(r["location_id"], "RESIDENT_REPORT")
            r["incident_id"] = inc["id"]
        if r["acknowledgement_status"] != "ACKNOWLEDGED":
            self.emergency_acknowledge(req_id, "Local emergency response")
        teams = self.dispatch(r["incident_id"], types)
        r["response_status"], r["status"] = "RESPONSE_INITIATED", "RESPONDING"
        self._link_request(r, f"Response dispatched — {len(teams)} simulated team(s)", "response")
        return r

    def emergency_resolve(self, req_id: str, actor: str) -> dict | None:
        r = self.emergency(req_id)
        if not r:
            return None
        r.update(resolution_status="RESOLVED", response_status="RESPONSE_COMPLETED", status="RESOLVED")
        self._link_request(r, f"Emergency request resolved — {actor}", "resolution")
        return r

    def emergency_relocate(self, req_id: str, zone_id: str) -> dict | None:
        st = self._state
        r = self.emergency(req_id)
        if not r or zone_id not in st.zones:
            return None
        z = st.zones[zone_id]
        r["location_id"], r["zone_code"], r["zone_name"] = zone_id, z["code"], z["name"]
        r["location"] = location_attachment.attach(z, st.assessments[zone_id]["state"], r.get("incident_id"))
        r["location_status"] = "LOCATION_ATTACHED"
        ers.event(r, f"Location changed to {z['name']}")
        return r

    # ======================================================== sensors
    def start_sensor(self, zone_id: str, mode: str, interval: int) -> dict:
        st = self._state
        station = simulator.start(zone_id, st.readings[zone_id], mode, interval)
        self.notify("DATA_QUALITY", f"Simulated sensor started at {st.zones[zone_id]['name']}", station.public()["mode_label"], zone_id)
        return station.public()

    def stop_sensor(self, zone_id: str) -> dict | None:
        st = self._state
        station = simulator.stop(zone_id)
        return station.public() if station else None

    def tick_sensor(self, zone_id: str) -> dict | None:
        st = self._state
        station = simulator.stations.get(zone_id)
        if not station or zone_id not in st.zones:
            return None  # station from a previous generation, or zone gone
        reading = simulator.next_reading(station, st.zones[zone_id], st.readings[zone_id])
        a = self.ingest(zone_id, reading)
        simulator.record(station, reading, a["state"], a["score"])
        return {"station": station.public(), "reading": reading, "state": a["state"], "score": a["score"]}

    def inject_fault(self, zone_id: str, instrument: str, fault: str | None) -> dict:
        st = self._state
        station = simulator.stations.get(zone_id) or simulator.start(zone_id, st.readings[zone_id], "NORMAL", 6)
        if fault in (None, "", "CLEAR"):
            station.faults.pop(instrument, None)
            if instrument in st.health[zone_id]:
                st.health[zone_id][instrument]["status"] = "ONLINE"
        elif fault == "OFFLINE":
            st.health[zone_id][instrument]["status"] = "OFFLINE"
        else:
            station.faults[instrument] = fault
        self.notify("DATA_QUALITY", f"Fault {'cleared' if not fault or fault == 'CLEAR' else 'injected'}: {INSTRUMENT_LABEL.get(instrument, instrument)}",
                    st.zones[zone_id]["name"], zone_id)
        return station.public()

    # ====================================================== thresholds
    def set_thresholds(self, zone_id: str, updates: dict) -> dict:
        st = self._state
        prof = st.zones[zone_id]["thresholds"]
        for k in ("rainfall_24h", "rainfall_7d", "soil_moisture", "displacement_velocity", "displacement_acceleration"):
            if updates.get(k) is not None and float(updates[k]) > 0:
                prof[k] = float(updates[k])
        prof["source"] = "PROTOTYPE_SITE_PROFILE (edited)"
        mongo.upsert_many("threshold_profiles", [{"id": zone_id, **prof}])
        return prof

    def reset_thresholds(self, zone_id: str) -> dict:
        st = self._state
        st.zones[zone_id]["thresholds"] = build_threshold_profile(st.zones[zone_id])
        return st.zones[zone_id]["thresholds"]

    # ===================================================== timers / ticker
    def advance_timers(self) -> None:
        st = self._state
        for station in simulator.due():
            self.tick_sensor(station.zone_id)
        for s in st.sos:
            if sos_service.pending_delivery(s):
                sos_service.mark_received(s)
                inc = self.incident(s.get("incident_id"))
                self._event(s["location_id"], "SOS received by all recipient groups — simulated delivery receipt", "sos", inc)
                w = self.warning(inc["warning_id"]) if inc and inc.get("warning_id") else None
                if w:
                    w["dissemination"].append({"at": utc_now_iso(), "event": "Delivery receipts received — simulated"})
        for r in st.emergencies:
            if r.get("call") and r["call"]["status"] not in ("CALL_FAILED", "RESPONSE_DISPATCHED"):
                new = call_simulation.advance(r["call"])
                if new:
                    r["call_status"] = new
                    self._link_request(r, call_simulation.EVENT[new])
                    if new == "RESPONSE_DISPATCHED" and r.get("incident_id"):
                        self.dispatch(r["incident_id"], ["Police", "Disaster Management"])
                        r["response_status"] = "RESPONSE_INITIATED"
            if r.get("message") and message_simulation.advance(r["message"]):
                r["message_status"] = "DELIVERED"
                self._link_request(r, "Authority received the message — simulated")
        for t in response_ops.advance(st.teams):
            inc = self.incident(t["incident_id"])
            if inc:
                self._event(t["zone_id"], f"{t['name']} {t['status'].replace('_', ' ').lower()}", "response", inc)

    # ================================================== notifications
    def notify(self, kind: str, title: str, detail: str = "", zone_id: str | None = None, incident_id: str | None = None) -> None:
        st = self._state
        n = N.make(kind, title, detail, zone_id, incident_id)
        st.notifications.insert(0, n)
        st.notifications = st.notifications[:300]
        mongo.insert("notifications", n)

    # ================================================= views
    def zone_brief(self, zid: str, st=None) -> dict:
        st = st or self._state
        z, a = st.zones[zid], st.assessments[zid]
        worst = min((h["status"] for h in st.health[zid].values()), key=lambda s: {"OFFLINE": 0, "DELAYED": 1, "ONLINE": 2}[s])
        station = simulator.stations.get(zid)
        return {"id": zid, "code": z["code"], "name": z["name"], "state_name": z["state"], "district": z["district"],
                "lat": z["lat"], "lon": z["lon"], "state": a["state"], "score": a["score"], "trend": a["trend"]["label"],
                "susceptibility": z["susceptibility"]["class"], "confirmed_signals": a["confirmed_signals"],
                "confidence": a["confidence"]["value"], "data_quality": worst,
                "sensor_live": bool(station and station.running), "station_id": z["station"]["id"],
                "rainfall_24h": st.readings[zid]["rainfall_24h"], "soil_moisture": st.readings[zid]["soil_moisture"],
                "displacement_velocity": st.readings[zid]["displacement_velocity"],
                "has_incident": bool(self.active_incident(zid)),
                "has_warning": any(w["zone_id"] == zid and not self._incident_resolved(w["incident_id"]) for w in st.warnings),
                "historical_event": z["historical_events"] > 0,
                "population_estimate": z["exposure"]["population_estimate"],
                "last_update": st.readings[zid]["timestamp"], "is_prototype": True,
                "overlay": self._overlay(zid) if RANK[a["state"]] >= RANK["PREPARE"] or self.active_incident(zid) else None}

    def _overlay(self, zid: str) -> dict:
        """Map geometry for elevated zones only, so the map never fetches per zone."""
        st = self._state
        z, a = st.zones[zid], st.assessments[zid]
        b = a["impact"]["boundary"]
        return {"polygon": b["polygon"], "kind": b["kind"], "area_km2": b["area_km2"],
                "safe_zones": z["exposure"]["safe_zones"], "settlements": z["exposure"]["settlements"],
                "roads": z["exposure"]["roads"]}

    def _incident_resolved(self, incident_id: str | None) -> bool:
        inc = self.incident(incident_id)
        return bool(inc and inc["status"] == "RESOLVED")

    def zone_detail(self, zid: str) -> dict:
        st = self._state
        z, a = st.zones[zid], st.assessments[zid]
        station = simulator.stations.get(zid)
        inc = self.active_incident(zid) or next((i for i in st.incidents if i["zone_id"] == zid), None)
        return {
            "zone": z, "brief": self.zone_brief(zid), "assessment": a, "reading": st.readings[zid],
            "health": self.data_health(zid), "memory": self.escalation_memory(zid),
            "station": station.public() if station else None,
            "incident": self.incident_view(inc) if inc else None,
            "warning": self.warning(inc["warning_id"]) if inc and inc.get("warning_id") else None,
            "emergencies": [r for r in st.emergencies if r["location_id"] == zid][:10],
            "alerts": [self.alert_view(x) for x in st.alerts if x["zone_id"] == zid][:10],
            "recommended": recommend.for_state(a["state"]),
            "history": st.daily[zid][-30:],
        }

    def incident_view(self, inc: dict) -> dict:
        st = self._state
        return {**{k: v for k, v in inc.items() if k != "frames"},
                "frame_count": len(inc["frames"]),
                "current_state": st.assessments[inc["zone_id"]]["state"],
                "response_status": self.response_summary(inc),
                "sos": self.sos_by_id(inc["sos_id"]) if inc.get("sos_id") else None,
                "warning": self.warning(inc["warning_id"]) if inc.get("warning_id") else None,
                "emergencies": [self.emergency(e) for e in inc["emergency_ids"] if self.emergency(e)],
                "timeline": sorted(inc["timeline"], key=lambda t: t["at"])}

    def data_health(self, zid: str) -> dict:
        st = self._state
        h = st.health[zid]
        a = st.assessments[zid]
        rows = []
        for inst, v in h.items():
            age = (_now() - datetime.fromisoformat(v["last_reading"])).total_seconds()
            rows.append({"instrument": inst, "label": INSTRUMENT_LABEL[inst], "status": v["status"],
                         "last_reading": v["last_reading"], "age_seconds": int(age),
                         "missing_last_24h": v["missing_last_24h"],
                         "stale": v["status"] != "OFFLINE" and age > 3600,
                         "reliability": "RELIABLE" if v["status"] == "ONLINE" and v["missing_last_24h"] == 0
                         else "DEGRADED" if v["status"] != "OFFLINE" else "UNAVAILABLE"})
        return {"station_id": st.zones[zid]["station"]["id"], "instruments": rows,
                "anomalies": a["anomalies"]["items"], "agreement": a["agreement"],
                "confidence_reasons": a["confidence"]["reasons"],
                "notice": "Simulated sensor station. Statuses are prototype values."}

    def summary(self) -> dict:
        st = self._state
        counts = {s: 0 for s in ("STABLE", "WATCH", "PREPARE", "EVACUATE", "EMERGENCY")}
        for a in st.assessments.values():
            counts[a["state"]] += 1
        instruments = [h["status"] for zh in st.health.values() for h in zh.values()]
        online = sum(1 for s in instruments if s == "ONLINE")
        return {
            "zones": len(st.zones), "states_covered": len({z["state"] for z in st.zones.values()}),
            "state_counts": counts,
            "active_sensor_streams": sum(1 for s in simulator.stations.values() if s.running),
            "warnings": counts["PREPARE"] + counts["EVACUATE"],
            "emergencies": counts["EMERGENCY"],
            "active_incidents": sum(1 for i in st.incidents if i["status"] == "ACTIVE"),
            "active_alerts": sum(1 for x in st.alerts if x["status"] == "ACTIVE"),
            "active_sos": sum(1 for s in st.sos if s["status"] != "RESOLVED"),
            "open_emergency_requests": sum(1 for r in st.emergencies if r["resolution_status"] != "RESOLVED"),
            "public_warnings": len(st.warnings),
            "system_health": round(100 * online / max(len(instruments), 1), 1),
            "system_health_basis": "Share of simulated instruments online",
            "guard_activations": st.guard_activations,
            "unread_notifications": sum(1 for n in st.notifications if not n["read"]),
            "seeded_at": st.seeded_at,
        }


def _guarded(fn):
    """Run under the platform lock so a state swap cannot land mid-method."""
    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return fn(self, *args, **kwargs)
    return wrapper


# seed() is deliberately NOT guarded: it builds off to the side and takes the
# lock only for the swap, so a rebuild never blocks readers.
for _name in (
    "ingest", "zone_brief", "zone_briefs", "zone_detail", "incident_view", "data_health", "summary",
    "escalation_memory", "response_summary", "create_incident", "resolve_incident", "generate_warning",
    "generate_sos", "sos_action", "dispatch", "acknowledge_alert", "resolve_alert", "alert_view",
    "emergency_call", "emergency_message", "emergency_report", "emergency_acknowledge", "emergency_dispatch",
    "emergency_resolve", "emergency_relocate", "simulate_call_failure", "simulate_message_delivery",
    "start_sensor", "stop_sensor", "tick_sensor", "inject_fault", "set_thresholds", "reset_thresholds",
    "advance_timers", "notify",
):
    setattr(Platform, _name, _guarded(getattr(Platform, _name)))

platform = Platform()
