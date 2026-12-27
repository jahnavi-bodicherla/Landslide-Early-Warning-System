"""Scenario lab and demo mode."""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..core.platform import platform
from ..ops import scenario_lab
from ..ops.demo_director import director
from .deps import zone_or_404

router = APIRouter(prefix="/api", tags=["scenario lab & demo"])


class ScenarioBody(BaseModel):
    zone_id: str = "SK-02"
    rainfall_pct: float = Field(0, ge=-100, le=400)
    soil_moisture_pct: float = Field(0, ge=-80, le=200)
    deformation_pct: float = Field(0, ge=-100, le=1000)
    acceleration_pct: float = Field(0, ge=-200, le=1000)
    temperature_delta: float = Field(0, ge=-20, le=20)


@router.post("/scenario/run", summary="Prototype what-if simulation (nothing is stored or sent)")
def run(body: ScenarioBody):
    zone_or_404(body.zone_id)
    return scenario_lab.run(platform, body.zone_id, body.model_dump(exclude={"zone_id"}))


@router.get("/scenario/runs", summary="Recent scenario runs")
def runs():
    return {"runs": platform.scenario_runs}


class DemoStart(BaseModel):
    scenario: str = "hero"
    zone_id: str = "SK-02"
    auto: bool = False
    interval_seconds: int = Field(7, ge=3, le=60)


@router.post("/demo/start", summary="Start a demo scenario (resets the platform first)")
def start(body: DemoStart | None = None):
    b = body or DemoStart()
    zone_or_404(b.zone_id)
    return director.start(platform, b.scenario, b.zone_id, b.auto, b.interval_seconds)


@router.post("/demo/next", summary="Advance the demo one stage")
def nxt():
    return director.step(platform)


class AutoBody(BaseModel):
    auto: bool
    interval_seconds: int | None = Field(None, ge=3, le=60)


@router.post("/demo/auto", summary="Toggle automatic stage advance")
def auto(body: AutoBody):
    director.set_auto(body.auto, body.interval_seconds)
    return director.status(platform)


@router.get("/demo/status", summary="Demo status")
def status():
    return director.status(platform)


@router.post("/demo/reset", summary="Reset to the opening state")
def reset():
    return director.reset(platform)
