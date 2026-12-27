"""Incidents, public warnings, SOS, alerts, response operations and notifications."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core.platform import platform
from ..services.sos_service import RECIPIENT_GROUPS, STATUS_ORDER
from .deps import found, zone_or_404

router = APIRouter(prefix="/api", tags=["incident command"])
DEFAULT_ACTOR = "District disaster management team"


class IncidentCreate(BaseModel):
    zone_id: str
    cause: str | None = None
    priority: str | None = Field(None, pattern="^P[1-3]$")


class Actor(BaseModel):
    actor: str = Field(DEFAULT_ACTOR, max_length=120)
    note: str | None = Field(None, max_length=300)
    recipient: str | None = None


@router.get("/incidents", summary="Incidents, newest first")
def incidents(status: str | None = None):
    rows = [platform.incident_view(i) for i in platform.incidents]
    if status:
        rows = [r for r in rows if r["status"] == status.upper()]
    return {"count": len(rows), "incidents": rows}


@router.post("/incidents", summary="Open an incident for a zone")
def create_incident(body: IncidentCreate):
    zone_or_404(body.zone_id)
    return platform.incident_view(platform.create_incident(body.zone_id, "OPERATOR", body.cause, body.priority))


@router.get("/incidents/{incident_id}", summary="One incident with timeline and response status")
def incident(incident_id: str):
    return platform.incident_view(found(platform.incident(incident_id), "Incident"))


@router.get("/incidents/{incident_id}/replay", summary="Recorded frames for incident replay")
def replay(incident_id: str):
    inc = found(platform.incident(incident_id), "Incident")
    return {"incident_id": incident_id, "zone_id": inc["zone_id"], "lat": inc["lat"], "lon": inc["lon"],
            "frames": inc["frames"], "label": "Simulated incident replay — frames recorded as the incident happened."}


@router.post("/incidents/{incident_id}/resolve", summary="Resolve an incident")
def resolve_incident(incident_id: str, body: Actor | None = None):
    b = body or Actor()
    return platform.incident_view(found(platform.resolve_incident(incident_id, b.actor, b.note), "Incident"))


class DispatchBody(BaseModel):
    types: list[str] | None = None


@router.post("/incidents/{incident_id}/dispatch", summary="Dispatch simulated response teams")
def dispatch(incident_id: str, body: DispatchBody | None = None):
    found(platform.incident(incident_id), "Incident")
    return {"dispatched": platform.dispatch(incident_id, (body or DispatchBody()).types)}


@router.get("/response/{incident_id}", summary="Response status for an incident")
def response(incident_id: str):
    return platform.response_summary(found(platform.incident(incident_id), "Incident"))


@router.get("/response-teams", summary="Simulated response teams")
def teams(state: str | None = None):
    rows = platform.teams if not state else [t for t in platform.teams if t["state"].lower() == state.lower()]
    return {"count": len(rows), "teams": rows, "label": "Simulated response teams."}


class WarningBody(BaseModel):
    zone_id: str


@router.post("/public-warning/generate", summary="Generate a simulated geo-targeted public warning")
def gen_warning(body: WarningBody):
    zone_or_404(body.zone_id)
    w = platform.generate_warning(body.zone_id)
    if not w:
        raise HTTPException(status_code=409, detail="A public warning needs the zone to be at EVACUATE or EMERGENCY.")
    return w


@router.get("/public-warnings", summary="All simulated public warnings")
def warnings():
    return {"count": len(platform.warnings), "warnings": platform.warnings,
            "notice": "Simulated public warnings. Nothing is transmitted through any government or telecom system."}


@router.get("/public-warning/{warning_id}", summary="One simulated public warning")
def warning(warning_id: str):
    return found(platform.warning(warning_id), "Public warning")


@router.get("/sos", summary="SOS messages (simulated recipients)")
def sos_list():
    return {"sos": platform.sos, "recipient_groups": RECIPIENT_GROUPS, "status_flow": STATUS_ORDER,
            "notice": "SIMULATED RECIPIENTS. No SMS, email or messaging service is contacted."}


class SOSBody(BaseModel):
    zone_id: str | None = None
    alert_id: str | None = None
    location_id: str | None = None  # legacy name


@router.post("/sos/generate", summary="Generate an SOS for a zone")
def sos_generate(body: SOSBody):
    zid = body.zone_id or body.location_id
    if not zid and body.alert_id:
        al = next((a for a in platform.alerts if a["id"] == body.alert_id), None)
        zid = al["zone_id"] if al else None
    zone_or_404(zid or "")
    return found(platform.generate_sos(zid), "SOS")


@router.get("/sos/{sos_id}", summary="One SOS")
def sos_one(sos_id: str):
    return found(platform.sos_by_id(sos_id), "SOS")


@router.post("/sos/{sos_id}/{action}", summary="receive | acknowledge | respond | resolve")
def sos_action(sos_id: str, action: str, body: Actor | None = None):
    if action not in ("receive", "acknowledge", "respond", "resolve"):
        raise HTTPException(status_code=404, detail="Action must be receive, acknowledge, respond or resolve")
    b = body or Actor()
    return found(platform.sos_action(sos_id, action, b.recipient, b.actor, b.note), "SOS")


@router.get("/alerts", summary="Alerts with warning, SOS and response status")
def alerts(status: str | None = None):
    rows = [platform.alert_view(a) for a in platform.alerts]
    if status and status.upper() != "ALL":
        rows = [r for r in rows if r["status"] == status.upper()]
    return {"count": len(rows), "alerts": rows}


@router.post("/alerts/{alert_id}/acknowledge", summary="Acknowledge an alert")
def ack(alert_id: str, body: Actor | None = None):
    return found(platform.acknowledge_alert(alert_id, (body or Actor()).actor), "Alert")


@router.post("/alerts/{alert_id}/resolve", summary="Resolve an alert")
def resolve(alert_id: str, body: Actor | None = None):
    return found(platform.resolve_alert(alert_id, (body or Actor()).actor), "Alert")


@router.get("/notifications", summary="Notification centre")
def notifications(kind: str | None = None, limit: int = 80):
    rows = platform.notifications if not kind else [n for n in platform.notifications if n["type"] == kind.upper()]
    return {"unread": sum(1 for n in platform.notifications if not n["read"]), "notifications": rows[:limit]}


@router.post("/notifications/read", summary="Mark all notifications read")
def read_all():
    for n in platform.notifications:
        n["read"] = True
    return {"unread": 0}
