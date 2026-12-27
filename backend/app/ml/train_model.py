"""Train and evaluate the landslide risk model.

Run from the backend directory:

    python -m app.ml.train_model

Writes into backend/trained_models/:
    landslide_rf.joblib      trained pipeline + reference quantiles
    metrics.json             evaluation results actually produced by this run
    feature_importance.json  global importances from the fitted forest

The API loads these artefacts. It never retrains at start-up.
"""

from __future__ import annotations

import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .dataset import DATASET_INFO, RANDOM_SEED, build_dataset
from .features import FEATURES

BACKEND_DIR = Path(__file__).resolve().parents[2]
MODEL_DIR = BACKEND_DIR / "trained_models"
DATA_DIR = BACKEND_DIR / "data"
MODEL_PATH = MODEL_DIR / "landslide_rf.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"
IMPORTANCE_PATH = MODEL_DIR / "feature_importance.json"
DATASET_CSV = DATA_DIR / "landslide_prototype_dataset.csv"


def _validate(df: pd.DataFrame) -> dict:
    """Range-check the raw data before it reaches the model."""
    limits = {
        "rainfall_1h": (0, 250),
        "rainfall_6h": (0, 600),
        "rainfall_24h": (0, 1000),
        "rainfall_7d": (0, 2500),
        "soil_moisture": (0, 100),
        "slope": (0, 90),
        "elevation": (0, 9000),
        "temperature": (-25, 55),
        "previous_landslide": (0, 1),
    }
    report = {"rows_in": int(len(df)), "out_of_range_dropped": 0, "missing_cells": {}}
    mask = pd.Series(True, index=df.index)
    for col, (lo, hi) in limits.items():
        col_ok = df[col].isna() | df[col].between(lo, hi)
        mask &= col_ok
        report["missing_cells"][col] = int(df[col].isna().sum())
    report["out_of_range_dropped"] = int((~mask).sum())
    report["rows_out"] = int(mask.sum())
    return report, df[mask].reset_index(drop=True)


def build_pipeline(model) -> Pipeline:
    """Impute -> scale -> classify. Scaling is a no-op for trees but keeps the
    same pipeline usable for the logistic-regression comparison."""
    return Pipeline(
        [
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
            ("clf", model),
        ]
    )


def _previous_run() -> dict | None:
    """Read the metrics of the last training run before we overwrite them, so the
    UI can compare feature sets honestly instead of asserting an improvement."""
    try:
        old = json.loads(METRICS_PATH.read_text())
    except Exception:  # noqa: BLE001
        return None
    return {
        "trained_at": old.get("trained_at"),
        "features": old.get("features", []),
        "n_features": len(old.get("features", [])),
        "accuracy": old.get("accuracy"),
        "precision": old.get("precision"),
        "recall": old.get("recall"),
        "f1": old.get("f1"),
        "roc_auc": old.get("roc_auc"),
    }


def main() -> dict:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    previous = _previous_run()

    print("1/6  building prototype dataset ...")
    df = build_dataset(n_samples=6000, seed=RANDOM_SEED)
    df.to_csv(DATASET_CSV, index=False)

    print("2/6  validating ...")
    validation, df = _validate(df)

    X = df[FEATURES]
    y = df["landslide_occurred"]

    print("3/6  train/test split (stratified, 80/20, seed=%d) ..." % RANDOM_SEED)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_SEED, stratify=y
    )

    candidates = {
        "Random Forest Classifier": RandomForestClassifier(
            n_estimators=300,
            max_depth=12,
            min_samples_leaf=4,
            class_weight="balanced_subsample",
            random_state=RANDOM_SEED,
            n_jobs=-1,
        ),
        "Logistic Regression": LogisticRegression(max_iter=2000, random_state=RANDOM_SEED),
        "Gradient Boosting": GradientBoostingClassifier(random_state=RANDOM_SEED),
    }

    print("4/6  training and comparing candidate models ...")
    comparison = []
    fitted = {}
    for name, model in candidates.items():
        pipe = build_pipeline(model)
        pipe.fit(X_train, y_train)
        pred = pipe.predict(X_test)
        proba = pipe.predict_proba(X_test)[:, 1]
        fitted[name] = pipe
        comparison.append(
            {
                "model": name,
                "accuracy": round(float(accuracy_score(y_test, pred)), 4),
                "precision": round(float(precision_score(y_test, pred, zero_division=0)), 4),
                "recall": round(float(recall_score(y_test, pred, zero_division=0)), 4),
                "f1": round(float(f1_score(y_test, pred, zero_division=0)), 4),
                "roc_auc": round(float(roc_auc_score(y_test, proba)), 4),
            }
        )
        print(f"      {name:<28} acc={comparison[-1]['accuracy']:.3f}  auc={comparison[-1]['roc_auc']:.3f}")

    # Random Forest is the deployed baseline: it handles the non-linear
    # rainfall x slope interaction and exposes feature importances.
    best_name = "Random Forest Classifier"
    pipe = fitted[best_name]
    rf = pipe.named_steps["clf"]

    print("5/6  evaluating deployed model ...")
    pred = pipe.predict(X_test)
    proba = pipe.predict_proba(X_test)[:, 1]
    cm = confusion_matrix(y_test, pred)
    fpr, tpr, _ = roc_curve(y_test, proba)
    cv = cross_val_score(build_pipeline(candidates[best_name]), X, y, cv=5, scoring="roc_auc")

    # --- controlled ablation ------------------------------------------------
    # The previous-run comparison is NOT a clean test of the two new features,
    # because the dataset generator changed at the same time. This is the clean
    # test: same rows, same split, same model, only the feature list differs.
    LONG_WINDOWS = ["rainfall_30d", "rainfall_90d"]
    short_features = [f for f in FEATURES if f not in LONG_WINDOWS]
    ablation_pipe = build_pipeline(
        RandomForestClassifier(
            n_estimators=300,
            max_depth=12,
            min_samples_leaf=4,
            class_weight="balanced_subsample",
            random_state=RANDOM_SEED,
            n_jobs=-1,
        )
    )
    ablation_pipe.fit(X_train[short_features], y_train)
    abl_pred = ablation_pipe.predict(X_test[short_features])
    abl_proba = ablation_pipe.predict_proba(X_test[short_features])[:, 1]
    without = {
        "features": short_features,
        "accuracy": round(float(accuracy_score(y_test, abl_pred)), 4),
        "precision": round(float(precision_score(y_test, abl_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, abl_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, abl_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, abl_proba)), 4),
    }

    idx = np.linspace(0, len(fpr) - 1, 40).astype(int)
    roc_points = [{"fpr": round(float(fpr[i]), 4), "tpr": round(float(tpr[i]), 4)} for i in idx]

    importances = sorted(
        [
            {"feature": f, "importance": round(float(v), 5)}
            for f, v in zip(FEATURES, rf.feature_importances_)
        ],
        key=lambda d: -d["importance"],
    )

    metrics = {
        "model": best_name,
        "model_params": {
            "n_estimators": rf.n_estimators,
            "max_depth": rf.max_depth,
            "min_samples_leaf": rf.min_samples_leaf,
            "class_weight": "balanced_subsample",
            "random_state": RANDOM_SEED,
        },
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "python_version": platform.python_version(),
        "features": FEATURES,
        "n_samples_total": int(len(df)),
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "positive_rate": round(float(y.mean()), 4),
        "accuracy": round(float(accuracy_score(y_test, pred)), 4),
        "precision": round(float(precision_score(y_test, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, proba)), 4),
        "cv_roc_auc_mean": round(float(cv.mean()), 4),
        "cv_roc_auc_std": round(float(cv.std()), 4),
        "confusion_matrix": {
            "true_negative": int(cm[0][0]),
            "false_positive": int(cm[0][1]),
            "false_negative": int(cm[1][0]),
            "true_positive": int(cm[1][1]),
        },
        "roc_curve": roc_points,
        "model_comparison": comparison,
        "validation": validation,
        "dataset": DATASET_INFO,
        "previous_run": previous,
        "previous_run_note": (
            "The previous run used a different, smaller feature set AND an earlier "
            "version of the dataset generator, so this comparison is not a clean "
            "test of the two long rainfall windows. See feature_ablation for that."
        ),
        "feature_ablation": {
            "question": "Do the 30-day and 90-day rainfall windows earn their place?",
            "method": (
                "Same rows, same stratified split, same Random Forest settings. "
                "Only the feature list differs."
            ),
            "without_long_windows": without,
            "with_long_windows": {
                "features": FEATURES,
                "accuracy": round(float(accuracy_score(y_test, pred)), 4),
                "precision": round(float(precision_score(y_test, pred, zero_division=0)), 4),
                "recall": round(float(recall_score(y_test, pred, zero_division=0)), 4),
                "f1": round(float(f1_score(y_test, pred, zero_division=0)), 4),
                "roc_auc": round(float(roc_auc_score(y_test, proba)), 4),
            },
        },
        "disclaimer": (
            "Performance metrics depend on the training dataset and should not be "
            "interpreted as field-level operational accuracy."
        ),
    }

    print("6/6  saving artefacts ...")
    quantiles = {
        f: [round(float(v), 3) for v in np.nanpercentile(X_train[f], np.arange(0, 101, 5))]
        for f in FEATURES
    }
    joblib.dump(
        {
            "pipeline": pipe,
            "features": FEATURES,
            "quantiles": quantiles,
            "importances": {d["feature"]: d["importance"] for d in importances},
            "trained_at": metrics["trained_at"],
            "model_name": best_name,
        },
        MODEL_PATH,
    )
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    IMPORTANCE_PATH.write_text(
        json.dumps(
            {
                "model": best_name,
                "note": "Global mean-decrease-in-impurity importance. Association, not causation.",
                "features": importances,
            },
            indent=2,
        )
    )

    print(f"\nSaved model      -> {MODEL_PATH}")
    print(f"Saved metrics    -> {METRICS_PATH}")
    print(f"Saved importance -> {IMPORTANCE_PATH}")
    print(f"Saved dataset    -> {DATASET_CSV}")
    print(
        "\n{model}\n  Accuracy  {accuracy:.1%}\n  Precision {precision:.1%}\n"
        "  Recall    {recall:.1%}\n  F1        {f1:.1%}\n  ROC-AUC   {roc_auc:.3f}".format(**metrics)
    )
    abl = metrics["feature_ablation"]
    print("\nAblation on the same data (9 features vs 11 features):")
    for key in ("accuracy", "precision", "recall", "f1", "roc_auc"):
        a, b = abl["without_long_windows"][key], abl["with_long_windows"][key]
        print(f"  {key:<10} {a:.3f} -> {b:.3f}  ({b - a:+.3f})")

    if previous and previous.get("roc_auc") is not None:
        print(
            "\nCompared with the previous run "
            f"({previous['n_features']} features -> {len(FEATURES)} features):"
        )
        for key in ("accuracy", "precision", "recall", "f1", "roc_auc"):
            before, after = previous.get(key), metrics[key]
            if before is None:
                continue
            delta = after - before
            arrow = "up" if delta > 0 else ("down" if delta < 0 else "unchanged")
            print(f"  {key:<10} {before:.3f} -> {after:.3f}  ({delta:+.3f}, {arrow})")
        print(
            "\nReport these numbers as they are. A larger feature set does not "
            "automatically mean a better model."
        )
    return metrics


if __name__ == "__main__":
    main()
