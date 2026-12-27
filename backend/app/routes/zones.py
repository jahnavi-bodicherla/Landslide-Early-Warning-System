"""Monitoring zones, risk state, sensor stream, thresholds, data health, explanation, exposure."""
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from ..core.platform import platform
from ..core.sensors import MODES, simulator
from .deps import found, zone_or_404

router = APIRouter(prefix="/api", tags=["monitoring zones"])


@router.get("/monitoring-zones", summary="All simulated monitoring zones (map-weight records)")
def zones(state: str | None = None, risk_state: str | None = None, search: str | None = None,
          min_rank: int | None = Query(None, ge=0, le=4)):
    from ..engines.states import RANK
    rows = platform.zone_briefs()
    if state:
        rows = [r for r in rows if r["state_name"].lower() == state.lower()]
    if risk_state:
        rows = [r for r in rows if r["state"] == risk_state.upper()]
    if min_rank is not None:
        rows = [r for r in rows if RANK[r["state"]] >= min_rank]
    if search:
        q = search.lower()
        rows = [r for r in rows if q in f"{r['name']} {r['code']} {r['district']} {r['state_name']}".lower()]
    return {"count": len(rows), "label": "Simulated prototype monitoring zones — not deployed sensor sites", "zones": rows}


@router.get("/monitoring-zones/{zone_id}", summary="Full location intelligence for one zone")
def zone(zone_id: str):
    zone_or_404(zone_id)
    return platform.zone_detail(zone_id)


@router.get("/risk-state/{zone_id}", summary="Current risk state, trend, confirmation and confidence")
def risk_state(zone_id: str):
    zone_or_404(zone_id)
    a = platform.assessments[zone_id]
    return {k: a[k] for k in ("zone_id", "state", "meaning", "trend", "score", "fused", "signals",
                              "confirmed_signals", "confidence", "escalation_window", "timestamp")} | \
           {"memory": platform.escalation_memory(zone_id)}


@router.get("/sensor-stream/{zone_id}", summary="Simulated sensor stream and rate of change")
def sensor_stream(zone_id: str):
    zone_or_404(zone_id)
    st = simulator.stations.get(zone_id)
    return {"zone_id": zone_id, "station": st.public() if st else None,
            "reading": platform.readings[zone_id], "trends": platform.assessments[zone_id]["parameter_trends"],
            "modes": [{"key": k, "label": v["label"], "description": v["description"]} for k, v in MODES.items()],
            "notice": "SIMULATED SENSOR and SIMULATED DEFORMATION SENSOR values. No physical instrument is installed."}


class StreamStart(BaseModel):
    mode: str = Field("CRITICAL_COMBINED")
    interval_seconds: int = Field(6, ge=3, le=120)


@router.post("/sensor-stream/{zone_id}/start", summary="Start the simulated sensor stream")
def start(zone_id: str, body: StreamStart | None = None):
    zone_or_404(zone_id)
    b = body or StreamStart()
    return platform.start_sensor(zone_id, b.mode.upper(), b.interval_seconds)


@router.post("/sensor-stream/{zone_id}/stop", summary="Stop the simulated sensor stream")
def stop(zone_id: str):
    zone_or_404(zone_id)
    return found(platform.stop_sensor(zone_id), "Simulated station")


@router.post("/sensor-stream/{zone_id}/tick", summary="Take one simulated reading now")
def tick(zone_id: str):
    zone_or_404(zone_id)
    if zone_id not in simulator.stations:
        platform.start_sensor(zone_id, "NORMAL", 3600)
    return platform.tick_sensor(zone_id)


class Fault(BaseModel):
    instrument: str
    fault: str | None = Field(None, description="STUCK_HIGH | DROPOUT | SPIKE | OFFLINE | CLEAR")


@router.post("/sensor-stream/{zone_id}/fault", summary="Inject or clear a simulated instrument fault")
def fault(zone_id: str, body: Fault):
    zone_or_404(zone_id)
    return platform.inject_fault(zone_id, body.instrument, body.fault)


@router.get("/thresholds/{zone_id}", summary="Location threshold status (prototype site profile)")
def thresholds(zone_id: str):
    z = zone_or_404(zone_id)
    a = platform.assessments[zone_id]
    return {"zone_id": zone_id, "profile": z["thresholds"], "status": a["thresholds"],
            "combined": a["state"], "evidence_groups": a["fused"]["evidence_groups"],
            "notice": "Thresholds are prototype site-specific profiles and are not operational government thresholds."}


class ThresholdUpdate(BaseModel):
    rainfall_24h: float | None = Field(None, gt=0)
    rainfall_7d: float | None = Field(None, gt=0)
    soil_moisture: float | None = Field(None, gt=0, le=100)
    displacement_velocity: float | None = Field(None, gt=0)
    displacement_acceleration: float | None = Field(None, gt=0)
    reset: bool = False


@router.put("/thresholds/{zone_id}", summary="Configure this zone's prototype threshold profile")
def set_thresholds(zone_id: str, body: ThresholdUpdate):
    zone_or_404(zone_id)
    prof = platform.reset_thresholds(zone_id) if body.reset else platform.set_thresholds(zone_id, body.model_dump())
    platform.ingest(zone_id, {**platform.readings[zone_id]})  # re-assess under the new profile
    return {"profile": prof, "state": platform.assessments[zone_id]["state"]}


@router.get("/data-health/{zone_id}", summary="Instrument status, anomalies and evidence agreement")
def data_health(zone_id: str):
    zone_or_404(zone_id)
    return platform.data_health(zone_id)


@router.get("/explanation/{zone_id}", summary="Why this warning — and why not escalated")
def explanation(zone_id: str):
    zone_or_404(zone_id)
    a = platform.assessments[zone_id]
    return {"zone_id": zone_id, "state": a["state"], **a["explanation"],
            "confirmation": {"cap": a["fused"]["confirmation_cap"], "reason": a["fused"]["confirmation_reason"],
                             "groups": a["fused"]["evidence_groups"], "guard_note": a["fused"]["guard_note"]},
            "agreement": a["agreement"], "anomalies": a["anomalies"]}


@router.get("/exposure/{zone_id}", summary="Exposure intelligence and impact propagation (prototype estimate)")
def exposure(zone_id: str):
    z = zone_or_404(zone_id)
    return {"zone_id": zone_id, "exposure": z["exposure"], "impact": platform.assessments[zone_id]["impact"]}
