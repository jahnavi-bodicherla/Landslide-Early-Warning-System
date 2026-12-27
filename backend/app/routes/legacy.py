"""Compatibility endpoints from the previous prototype, mapped onto the new platform."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..core.platform import platform
from ..ml.features import FEATURE_META, FEATURES, RISK_BANDS
from ..ml.predictor import predictor
from ..models.schemas import PredictionRequest
from ..ops.recommend import for_state
from .deps import zone_or_404

router = APIRouter(prefix="/api", tags=["legacy compatibility"])


def _legacy(zid: str) -> dict:
    b = platform.zone_brief(zid)
    a = platform.assessments[zid]
    return {**b, "state": b["state_name"], "risk_state": a["state"], "risk_score": a["rf"]["score"],
            "risk_level": a["legacy_risk_level"], "reading": platform.readings[zid],
            "contributors": a["rf"]["contributors"], "last_updated": a["timestamp"]}


@router.get("/locations", summary="Legacy: monitoring points")
def locations():
    return {"count": len(platform.zones), "locations": [_legacy(z) for z in platform.zones]}


@router.get("/locations/{zone_id}", summary="Legacy: one monitoring point")
def location(zone_id: str):
    zone_or_404(zone_id)
    return {**_legacy(zone_id), "history": platform.daily[zone_id][-30:]}


@router.get("/history/{zone_id}", summary="Legacy: daily history")
def history(zone_id: str, days: int = 30):
    zone_or_404(zone_id)
    return {"location_id": zone_id, "history": platform.daily[zone_id][-days:]}


@router.post("/predict", summary="Run the Random Forest on raw conditions (unchanged behaviour)")
def predict(payload: PredictionRequest):
    body = payload.model_dump()
    zid = body.pop("location_id", None)
    body.pop("persist", None)
    r = predictor.predict(body)
    return {**r, "recommended_action": " ".join(for_state({"LOW": "STABLE", "MODERATE": "WATCH", "HIGH": "PREPARE", "CRITICAL": "EVACUATE"}[r["risk_level"]])["actions"][:2]),
            "location_id": zid, "data_source": "MANUAL_INPUT", "previous_risk_score": None, "risk_change": None,
            "rapid_escalation": False, "alert_id": None,
            "note": "Raw Random Forest output. The platform's risk STATE additionally uses ground movement, susceptibility and multi-signal confirmation."}


@router.get("/model/metrics", summary="Legacy: evaluation results")
def metrics():
    if not predictor.metrics:
        raise HTTPException(status_code=503, detail="No evaluation results")
    return predictor.metrics


@router.get("/model/feature-importance", summary="Legacy: feature importance")
def importance():
    if not predictor.importance:
        raise HTTPException(status_code=503, detail="No feature importance")
    return predictor.importance


@router.get("/model/schema", summary="Legacy: model input contract")
def schema():
    return {"features": [{"name": f, **FEATURE_META[f]} for f in FEATURES],
            "risk_bands": [{"level": n, "min": lo, "max": hi} for n, lo, hi in RISK_BANDS], "model": predictor.model_name}
