"""Inference layer: loads the trained artefacts once and serves predictions."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from .features import FEATURES, FEATURE_META, risk_level

log = logging.getLogger("landslide.predictor")

BACKEND_DIR = Path(__file__).resolve().parents[2]
MODEL_DIR = BACKEND_DIR / "trained_models"
MODEL_PATH = MODEL_DIR / "landslide_rf.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"
IMPORTANCE_PATH = MODEL_DIR / "feature_importance.json"

# Plain-language descriptions used for "major contributing factors".
_CONDITION_TEXT = {
    "rainfall_1h": ("Intense rainfall burst in the last hour", 25),
    "rainfall_6h": ("Heavy 6-hour rainfall accumulation", 70),
    "rainfall_24h": ("High 24-hour rainfall accumulation", 120),
    "rainfall_7d": ("Wet antecedent conditions over the past week", 350),
    "rainfall_30d": ("High 30-day accumulation — the slope is wet at depth", 900),
    "rainfall_90d": ("Wet season preconditioning over 90 days", 2200),
    "soil_moisture": ("Near-saturated soil moisture", 70),
    "slope": ("Steep slope angle", 30),
    "elevation": ("High-relief terrain", 1500),
}


class RiskPredictor:
    """Wraps the trained pipeline. Falls back to a transparent rule-based score
    only if the model artefact is missing, and says so in the response."""

    def __init__(self) -> None:
        self.bundle: dict[str, Any] | None = None
        self.metrics: dict[str, Any] | None = None
        self.importance: dict[str, Any] | None = None
        self.load()

    # ------------------------------------------------------------------ load
    def load(self) -> None:
        try:
            self.bundle = joblib.load(MODEL_PATH)
            log.info("Loaded model %s trained at %s", MODEL_PATH.name, self.bundle.get("trained_at"))
        except Exception as exc:  # noqa: BLE001
            self.bundle = None
            log.warning("Trained model unavailable (%s). Using fallback scoring.", exc)
        for attr, path in (("metrics", METRICS_PATH), ("importance", IMPORTANCE_PATH)):
            try:
                setattr(self, attr, json.loads(path.read_text()))
            except Exception:  # noqa: BLE001
                setattr(self, attr, None)

    @property
    def ready(self) -> bool:
        return self.bundle is not None

    @property
    def model_name(self) -> str:
        return self.bundle["model_name"] if self.ready else "Rule-based fallback (model not loaded)"

    # ------------------------------------------------------------- utilities
    @staticmethod
    def normalise(payload: dict[str, Any]) -> dict[str, float]:
        """Fill derived / missing rainfall windows so partial input still works."""
        f = {k: payload.get(k) for k in FEATURES}
        r1, r6, r24, r7 = f["rainfall_1h"], f["rainfall_6h"], f["rainfall_24h"], f["rainfall_7d"]
        if r6 is None:
            if r1 is not None and r24 is not None:
                # interpolate between the burst and the daily total
                f["rainfall_6h"] = round(min(max(r1 * 2.6, r24 * 0.45), r24 if r24 else r1 * 2.6), 1)
            elif r24 is not None:
                f["rainfall_6h"] = round(r24 * 0.45, 1)
            elif r1 is not None:
                f["rainfall_6h"] = round(r1 * 2.6, 1)
        if f["rainfall_7d"] is None and r24 is not None:
            f["rainfall_7d"] = round(r24 * 2.4, 1)
        # Long windows: derived from the 7-day total when a caller does not
        # supply them, using the same nesting the dataset is built with.
        r7 = f["rainfall_7d"]
        if f["rainfall_30d"] is None and r7 is not None:
            f["rainfall_30d"] = round(r7 * 3.0, 1)
        if f["rainfall_90d"] is None and f["rainfall_30d"] is not None:
            f["rainfall_90d"] = round(f["rainfall_30d"] * 2.8, 1)
        if f["previous_landslide"] is not None:
            f["previous_landslide"] = int(bool(f["previous_landslide"]))
        return f

    def _percentile(self, feature: str, value: float) -> float:
        """Where this value sits inside the training distribution (0-1)."""
        if not self.ready:
            meta = FEATURE_META[feature]
            span = max(meta["max"] - meta["min"], 1e-6)
            return float(np.clip((value - meta["min"]) / span, 0, 1))
        grid = self.bundle["quantiles"][feature]
        return float(np.clip(np.interp(value, grid, np.linspace(0, 1, len(grid))), 0, 1))

    # ------------------------------------------------------------- inference
    def predict(self, payload: dict[str, Any], probability: float | None = None) -> dict[str, Any]:
        """`probability` lets a caller supply a value already computed by
        `predict_many()` for this exact row, so a batch of zones costs one call
        to the model instead of one per zone. The result is identical."""
        f = self.normalise(payload)
        row = {k: (0.0 if f[k] is None else float(f[k])) for k in FEATURES}

        if probability is not None:
            source = "model" if self.ready else "fallback"
        elif self.ready:
            X = pd.DataFrame([[row[k] for k in FEATURES]], columns=FEATURES)
            probability = float(self.bundle["pipeline"].predict_proba(X)[0][1])
            source = "model"
        else:
            probability = self._fallback_probability(row)
            source = "fallback"

        score = int(round(probability * 100))
        level = risk_level(score)

        return {
            "risk_score": score,
            "risk_level": level,
            "probability": round(probability, 4),
            "warning": level in ("HIGH", "CRITICAL"),
            "contributors": self.contributors(row, probability),
            "triggered_conditions": self.triggered_conditions(row),
            "inputs_used": row,
            "model": self.model_name,
            "inference": source,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }

    def predict_many(self, rows: list[dict[str, Any]]) -> list[float]:
        """Batch probabilities - used when seeding location history."""
        frames = [{k: float(self.normalise(r)[k] or 0.0) for k in FEATURES} for r in rows]
        if not self.ready:
            return [self._fallback_probability(r) for r in frames]
        X = pd.DataFrame(frames, columns=FEATURES)
        return [float(p) for p in self.bundle["pipeline"].predict_proba(X)[:, 1]]

    # -------------------------------------------------------- explainability
    def contributors(self, row: dict[str, float], probability: float) -> list[dict[str, Any]]:
        """Global forest importance weighted by how extreme this location's own
        reading is, normalised to 100%.

        This is a contribution *attribution* for one prediction, not a causal
        claim. It is labelled as such everywhere it is shown.
        """
        imp = (
            self.bundle["importances"]
            if self.ready
            else {f: 1 / len(FEATURES) for f in FEATURES}
        )
        raw = {}
        for f in FEATURES:
            if f == "previous_landslide":
                weight = 1.0 if row[f] >= 1 else 0.05
            elif f == "temperature":
                # lower temperature = less drying, mild positive contribution
                weight = float(np.clip(1 - self._percentile(f, row[f]), 0.05, 1.0))
            else:
                weight = float(np.clip(self._percentile(f, row[f]), 0.02, 1.0))
            raw[f] = imp.get(f, 0.0) * weight

        total = sum(raw.values()) or 1.0
        out = [
            {
                "feature": f,
                "label": FEATURE_META[f]["label"],
                "value": row[f],
                "unit": FEATURE_META[f]["unit"],
                "percent": round(100 * raw[f] / total, 1),
                "global_importance": round(100 * imp.get(f, 0.0), 1),
            }
            for f in FEATURES
        ]
        return sorted(out, key=lambda d: -d["percent"])

    @staticmethod
    def triggered_conditions(row: dict[str, float]) -> list[str]:
        """Human-readable conditions that crossed notable thresholds."""
        out = []
        for feature, (text, threshold) in _CONDITION_TEXT.items():
            if row.get(feature, 0) >= threshold:
                out.append(text)
        if row.get("previous_landslide", 0) >= 1:
            out.append("Previous landslide recorded at this location")
        return out or ["No individual parameter above its notable threshold"]

    # ------------------------------------------------------------- fallback
    @staticmethod
    def _fallback_probability(row: dict[str, float]) -> float:
        """Transparent logistic rule used only when the model file is missing so
        the demo degrades instead of failing. Clearly reported as 'fallback'."""
        z = (
            -6.0
            + 0.026 * row["rainfall_1h"]
            + 0.0075 * row["rainfall_6h"]
            + 0.0052 * row["rainfall_24h"]
            + 0.0016 * row["rainfall_7d"]
            + 0.052 * (row["soil_moisture"] - 45)
            + 0.086 * (row["slope"] - 28)
            + 0.00022 * row["elevation"]
            + 1.15 * row["previous_landslide"]
        )
        return float(1 / (1 + np.exp(-z)))


predictor = RiskPredictor()
