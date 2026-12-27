"""Emergency assistance & two-way help. Every call and message is SIMULATED."""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..comms import communication_service
from ..comms.call_simulation import AUTHORITIES
from ..comms.emergency_request_service import SEVERITIES, TYPES
from ..core.platform import platform
from .deps import found, zone_or_404

router = APIRouter(prefix="/api/emergency", tags=["emergency assistance"])


@router.get("/options", summary="Authorities, report types and communication status")
def options():
    return {"authorities": AUTHORITIES, "types": TYPES, "severities": SEVERITIES,
            "communication": communication_service.status()}


@router.get("", summary="All emergency requests")
def all_requests():
    return {"count": len(platform.emergencies), "requests": platform.emergencies}


class CallBody(BaseModel):
    zone_id: str
    authority: str = "Police / Local Emergency"
    no_signal: bool = Field(False, description="Simulate a call that cannot connect")


@router.post("/call", summary="Simulated emergency call")
def call(body: CallBody):
    zone_or_404(body.zone_id)
    return platform.emergency_call(body.zone_id, body.authority, body.no_signal)


class FailBody(BaseModel):
    request_id: str
    reason: str = "NO_SIGNAL"


@router.post("/simulate-call-failure", summary="Force the simulated call to fail (no signal)")
def call_failure(body: FailBody):
    return found(platform.simulate_call_failure(body.request_id, body.reason), "Emergency call")


class MessageBody(BaseModel):
    zone_id: str
    text: str | None = Field(None, max_length=1000)
    attach_location: bool = True
    recipient: str = "Local Emergency Response"
    request_id: str | None = Field(None, description="Continue an existing request, e.g. after a failed call")
    incident_type: str | None = None


@router.post("/message", summary="Simulated emergency message with optional location")
def message(body: MessageBody):
    zone_or_404(body.zone_id)
    return platform.emergency_message(body.zone_id, body.text, body.attach_location, body.recipient,
                                      body.request_id, body.incident_type)


class DeliveryBody(BaseModel):
    request_id: str


@router.post("/simulate-message-delivery", summary="Deliver a simulated message immediately")
def delivery(body: DeliveryBody):
    return found(platform.simulate_message_delivery(body.request_id), "Emergency message")


class ReportBody(BaseModel):
    zone_id: str
    incident_type: str = "Landslide occurrence"
    description: str = Field("", max_length=1000)
    severity: str = "HIGH"
    reporter: str = Field("Simulated resident", max_length=120)


@router.post("/report", summary="Report an emergency or accident")
def report(body: ReportBody):
    zone_or_404(body.zone_id)
    return platform.emergency_report(body.zone_id, body.incident_type, body.description, body.severity, body.reporter)


@router.get("/{request_id}", summary="One emergency request")
def one(request_id: str):
    return found(platform.emergency(request_id), "Emergency request")


@router.get("/{request_id}/timeline", summary="Communication timeline")
def timeline(request_id: str):
    return {"timeline": found(platform.emergency(request_id), "Emergency request")["timeline"]}


class ActorBody(BaseModel):
    actor: str = Field("Local emergency response", max_length=120)


@router.post("/{request_id}/acknowledge", summary="Authority acknowledgement (simulated)")
def acknowledge(request_id: str, body: ActorBody | None = None):
    return found(platform.emergency_acknowledge(request_id, (body or ActorBody()).actor), "Emergency request")


class DispatchBody(BaseModel):
    types: list[str] | None = None


@router.post("/{request_id}/dispatch", summary="Dispatch simulated response")
def dispatch(request_id: str, body: DispatchBody | None = None):
    return found(platform.emergency_dispatch(request_id, (body or DispatchBody()).types), "Emergency request")


@router.post("/{request_id}/resolve", summary="Resolve an emergency request")
def resolve(request_id: str, body: ActorBody | None = None):
    return found(platform.emergency_resolve(request_id, (body or ActorBody()).actor), "Emergency request")


class LocationBody(BaseModel):
    zone_id: str


@router.post("/{request_id}/location", summary="Change the attached (prototype) location")
def location(request_id: str, body: LocationBody):
    zone_or_404(body.zone_id)
    return found(platform.emergency_relocate(request_id, body.zone_id), "Emergency request")
