"""Regional intelligence, AI / model intelligence, system health."""
from fastapi import APIRouter, HTTPException, Query

from ..comms import communication_service
from ..core.platform import platform
from ..core.sensors import simulator
from ..database.mongo import mongo
from ..ml.features import FEATURE_META, FEATURES
from ..ml.predictor import predictor
from ..ops import analytics

router = APIRouter(prefix="/api", tags=["intelligence"])


@router.get("/summary", summary="Command-centre counters")
def summary():
    return platform.summary()


@router.get("/regional-intelligence", summary="Regional analytics over 7, 30 or 90 days")
def regional(window: int = Query(30)):
    if window not in (7, 30, 90):
        raise HTTPException(status_code=422, detail="window must be 7, 30 or 90")
    return analytics.regional(platform, window)


@router.get("/ai-intelligence", summary="Model, metrics, ablation and limitations")
def ai():
    if not predictor.metrics:
        raise HTTPException(status_code=503, detail="No evaluation results. Run: python -m app.ml.train_model")
    m = predictor.metrics
    imp = predictor.importance or {"features": []}
    ab = m.get("feature_ablation")
    if ab:
        a0, a1 = ab["without_long_windows"], ab["with_long_windows"]
        d_acc, d_rec, d_auc = a1["accuracy"] - a0["accuracy"], a1["recall"] - a0["recall"], a1["roc_auc"] - a0["roc_auc"]
        verdict = "no measurable improvement" if max(abs(d_acc), abs(d_rec), abs(d_auc)) < 0.01 else (
            "an improvement" if d_auc > 0 and d_acc > 0 else "mixed results")
        ab = {**ab, "conclusion": (f"Adding the 30- and 90-day windows gives {verdict} on this synthetic data: "
                                   f"accuracy {d_acc:+.3f}, recall {d_rec:+.3f}, ROC-AUC {d_auc:+.3f}. "
                                   "They are kept for their physical meaning (antecedent wetness), not for a measured gain.")}
    return {
        "model": m["model"], "metrics": {k: m[k] for k in ("accuracy", "precision", "recall", "f1", "roc_auc", "cv_roc_auc_mean", "cv_roc_auc_std")},
        "confusion_matrix": m["confusion_matrix"], "roc_curve": m["roc_curve"], "model_comparison": m["model_comparison"],
        "feature_ablation": ab, "previous_run": m.get("previous_run"), "previous_run_note": m.get("previous_run_note"),
        "n_train": m["n_train"], "n_test": m["n_test"], "n_samples_total": m["n_samples_total"], "positive_rate": m["positive_rate"],
        "trained_at": m["trained_at"], "sklearn_version": m["sklearn_version"], "dataset": m["dataset"], "model_params": m["model_params"],
        "features": [{"name": f, **FEATURE_META[f]} for f in FEATURES],
        "feature_importance": [{**f, "label": FEATURE_META[f["feature"]]["label"]} for f in imp["features"]],
        "role": ("The Random Forest is Engine B's hydro-meteorological component. Ground movement, susceptibility, "
                 "thresholds and confirmation are transparent prototype rules with no accuracy claimed."),
        "selection": ("Random Forest was selected for the deployed prototype because it handles nonlinear interactions "
                      "and provides interpretable feature importance. It is not claimed to be the best possible model."),
        "limitations": [
            "Trained on a synthetic prototype dataset.", "Sensor streams, including deformation, are simulated.",
            "No spatial validation (hold-out by region).", "No temporal validation (hold-out by season).",
            "No uncertainty calibration — confidence is a prototype heuristic, not a calibrated probability.",
            "Coarse terrain representation; no full geology or land-cover raster integration.",
            "Feature importance shows association, not causation.",
            "Thresholds and the confirmation rule are prototype rules, not official warning thresholds.",
            "The 30-day and 90-day windows did not measurably improve held-out performance in the ablation.",
        ],
        "disclaimer": m["disclaimer"],
    }


@router.get("/system-health", summary="Component health and degraded modes")
def system_health():
    s = platform.summary()
    running = sum(1 for st in simulator.stations.values() if st.running)
    return {"components": [
        {"name": "Backend", "status": "ONLINE", "detail": "FastAPI responding"},
        {"name": "ML model", "status": "READY" if predictor.ready else "FALLBACK",
         "detail": predictor.model_name if predictor.ready else "Transparent fallback rule in use — retrain the model"},
        {"name": "Database", "status": "CONNECTED" if mongo.connected else "FALLBACK", "detail": mongo.detail},
        {"name": "Sensor simulation", "status": "RUNNING" if running else "IDLE", "detail": f"{running} simulated stream(s)"},
        {"name": "Map service", "status": "EXTERNAL", "detail": "OpenStreetMap tiles load in the browser; zone data does not depend on them"},
        {"name": "Data pipeline", "status": "HEALTHY" if s["system_health"] >= 95 else "DEGRADED", "detail": f"{s['system_health']}% of simulated instruments online"},
        {"name": "Alert engine", "status": "READY", "detail": f"{s['active_alerts']} active alerts"},
        {"name": "SOS engine", "status": "READY", "detail": f"{s['active_sos']} open SOS"},
        {"name": "Communication", "status": "SIMULATED", "detail": communication_service.status()["notice"]},
    ], "summary": s}


@router.get("/health", summary="Liveness and model status")
def health():
    return {"status": "online" if platform.ready else "starting",
            "ready": platform.ready, "rebuilding": platform.rebuilding, "generation": platform.state.generation,
            "service": "Adaptive Landslide Intelligence & Early Response System",
            "version": "2.0.0-prototype", "model_loaded": predictor.ready, "model": predictor.model_name,
            "database": mongo.status, "database_detail": mongo.detail, "zones_loaded": len(platform.zones),
            "seeded_at": platform.seeded_at}
