"""Pydantic models for request validation and API documentation."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class PredictionRequest(BaseModel):
    """Environmental + terrain conditions for one location at one moment.

    Only rainfall_6h and rainfall_7d are optional: if they are missing they are
    derived from the other rainfall windows and the response says so.
    """

    rainfall_1h: float = Field(..., ge=0, le=250, description="Rainfall in the last hour (mm)")
    rainfall_6h: float | None = Field(None, ge=0, le=600, description="Rainfall in the last 6 hours (mm)")
    rainfall_24h: float = Field(..., ge=0, le=1000, description="Rainfall in the last 24 hours (mm)")
    rainfall_7d: float | None = Field(None, ge=0, le=2500, description="Rainfall in the last 7 days (mm)")
    rainfall_30d: float | None = Field(
        None, ge=0, le=6000, description="Rainfall in the last 30 days (mm). Derived from rainfall_7d if omitted."
    )
    rainfall_90d: float | None = Field(
        None, ge=0, le=12000, description="Rainfall in the last 90 days (mm). Derived from rainfall_30d if omitted."
    )
    soil_moisture: float = Field(..., ge=0, le=100, description="Volumetric soil moisture (%)")
    slope: float = Field(..., ge=0, le=90, description="Slope angle (degrees)")
    elevation: float = Field(..., ge=0, le=9000, description="Elevation (m)")
    temperature: float = Field(..., ge=-25, le=55, description="Air temperature (°C)")
    previous_landslide: int = Field(0, ge=0, le=1, description="1 if a landslide has occurred here before")
    location_id: str | None = Field(None, description="Optional monitoring point to attach the result to")
    persist: bool = Field(True, description="Store the result and raise an alert if the risk is HIGH or CRITICAL")

    model_config = {
        "json_schema_extra": {
            "example": {
                "rainfall_1h": 40,
                "rainfall_6h": 150,
                "rainfall_24h": 260,
                "rainfall_7d": 520,
                "rainfall_30d": 1550,
                "rainfall_90d": 4200,
                "soil_moisture": 88,
                "slope": 42,
                "elevation": 1650,
                "temperature": 20,
                "previous_landslide": 1,
                "location_id": "SK-01",
            }
        }
    }


class Contributor(BaseModel):
    feature: str
    label: str
    value: float
    unit: str
    percent: float
    global_importance: float


class PredictionResponse(BaseModel):
    risk_score: int
    risk_level: Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]
    probability: float
    warning: bool
    contributors: list[Contributor]
    triggered_conditions: list[str]
    recommended_action: str
    model: str
    inference: str
    inputs_used: dict[str, float]
    timestamp: str
    location_id: str | None = None
    previous_risk_score: int | None = None
    risk_change: int | None = None
    rapid_escalation: bool = False
    alert_id: str | None = None
    data_source: str = "SIMULATION"


class SensorFeedRequest(BaseModel):
    """Start the simulated sensor feed on one monitoring point."""

    profile: Literal["steady", "deteriorating", "critical"] = Field(
        "deteriorating",
        description=(
            "steady: normal conditions with small drift. deteriorating: rainfall and "
            "soil moisture climb gradually. critical: a fast-developing storm."
        ),
    )
    interval_seconds: int = Field(8, ge=3, le=120, description="Seconds between simulated readings")


class SOSRequest(BaseModel):
    alert_id: str | None = Field(None, description="Raise the SOS from an existing alert")
    location_id: str | None = Field(None, description="Or raise it directly for a monitoring point")


class SOSAction(BaseModel):
    recipient: str | None = Field(
        None, max_length=120, description="Which recipient group is acting. Omit to act for all."
    )
    actor: str = Field("District Disaster Management Authority", max_length=120)
    note: str | None = Field(None, max_length=300)


class ScenarioRequest(BaseModel):
    scenario: Literal["safe", "deteriorating", "critical"]
    location_id: str | None = Field(None, description="Defaults to the scenario's own demo location")


class AlertAction(BaseModel):
    actor: str = Field("District Disaster Management Authority", max_length=120)
    note: str | None = Field(None, max_length=300)
