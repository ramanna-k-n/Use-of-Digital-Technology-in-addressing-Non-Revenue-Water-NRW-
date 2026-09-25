"""
Inference wrapper around the trained Isolation Forest artifact.

Deliberately separate from training code: this module never re-trains,
never touches the dataset, only loads a fixed artifact and scores new
inputs. Keeps the boundary between "how the model was built" (ml/training/)
and "how the running system uses it" (this file) explicit and auditable.
"""
from pathlib import Path
from typing import Optional

import joblib
import numpy as np

from app.core.config import settings

_MODEL_PATH = Path(settings.MODEL_PATH)

_cached = None


class ModelNotAvailableError(Exception):
    """Raised when the trained model artifact hasn't been built yet
    (ml/training/train_model.py has not been run). Distinct from any other
    failure so the API can return a clear, honest error instead of a
    confusing stack trace or, worse, a fabricated prediction."""
    pass


def _load_model():
    global _cached
    if _cached is None:
        if not _MODEL_PATH.exists():
            raise ModelNotAvailableError(
                f"No trained model found at {_MODEL_PATH}. "
                "Run ml/training/generate_dataset.py then ml/training/train_model.py first."
            )
        _cached = joblib.load(_MODEL_PATH)
    return _cached


def score(
    nrw_percentage: float,
    night_flow_ratio: float,
    pressure_bar: float,
    nrw_deviation_from_rolling: float,
) -> dict:
    """
    Returns {anomaly: bool, risk_score: float (0-100), model_version: str,
    reasons: dict} for a single feature snapshot. Feature order/names must
    exactly match FEATURE_COLUMNS in ml/training/train_model.py — that
    coupling is real and intentional; if you change one, you must change
    both, or scores become meaningless silently.
    """
    artifact = _load_model()
    model = artifact["model"]
    feature_columns = artifact["feature_columns"]
    version = artifact["version"]
    # .get() with a fallback: an artifact trained before this field existed
    # (i.e. produced by an older version of train_model.py) won't have it —
    # surface that honestly as "unknown" rather than crashing or guessing.
    contamination_mode = artifact.get("contamination_mode", "unknown (artifact predates this field)")

    values = {
        "nrw_percentage": nrw_percentage,
        "night_flow_ratio": night_flow_ratio,
        "pressure_bar": pressure_bar,
        "nrw_deviation_from_rolling": nrw_deviation_from_rolling,
    }
    X = np.array([[values[col] for col in feature_columns]])

    raw_pred = model.predict(X)[0]  # -1 anomaly, 1 normal
    is_anomaly = bool(raw_pred == -1)

    raw_score = model.decision_function(X)[0]  # higher = more normal
    risk_score = float(np.clip((0.5 - raw_score) * 100, 0, 100))

    if risk_score >= 75:
        severity = "critical"
    elif risk_score >= 55:
        severity = "high"
    elif risk_score >= 35:
        severity = "medium"
    else:
        severity = "low"

    reasons = {
        "night_flow_ratio": round(night_flow_ratio, 4),
        "pressure_bar": round(pressure_bar, 2),
        "nrw_percentage": round(nrw_percentage, 2),
        "nrw_deviation_from_rolling": round(nrw_deviation_from_rolling, 2),
        "contamination_mode": contamination_mode,
    }

    return {
        "anomaly": is_anomaly,
        "risk_score": round(risk_score, 2),
        "severity": severity,
        "model_version": version,
        "reasons": reasons,
    }
