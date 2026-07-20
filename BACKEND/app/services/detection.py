"""Model loading + inference (AI_MODELS.md §1.4, IDS.md §3). Artifacts are
loaded lazily on first use and cached as module-level singletons, so importing
this module never fails before `train.py` has produced artifacts."""
from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import ModelVersion, SystemSetting
from app.services.preprocess import ATTACK_CLASSES, load_feature_names, vector_from_flow

ARTIFACTS_DIR = Path(__file__).resolve().parent.parent / "ml" / "artifacts"

# Per-class confidence threshold to raise an Alert (IDS.md §4). Admin-tunable
# via GET/POST /admin/thresholds (BACKEND.md §4), persisted in SystemSetting;
# this is the hard fallback default. BENIGN never alerts.
DEFAULT_THRESHOLDS: dict[str, float] = {cls: 0.5 for cls in ATTACK_CLASSES}
_THRESHOLDS_SETTING_KEY = "alert_thresholds"


class ArtifactsNotReady(RuntimeError):
    """Raised when inference is requested before train.py has produced artifacts."""


def artifacts_ready() -> bool:
    return (ARTIFACTS_DIR / "xgboost.pkl").exists() and (
        ARTIFACTS_DIR / "feature_names.json"
    ).exists()


def _latest_model_version_ids() -> dict[str, str]:
    db = SessionLocal()
    try:
        ids: dict[str, str] = {}
        for kind in ("xgboost", "mlp", "scaler", "shap"):
            row = (
                db.query(ModelVersion)
                .filter(ModelVersion.kind == kind)
                .order_by(desc(ModelVersion.trained_at))
                .first()
            )
            if row is not None:
                ids[kind] = row.id
        return ids
    finally:
        db.close()


class _Registry:
    def __init__(self) -> None:
        self._loaded = False
        self.feature_names: list[str] = []
        self.scaler = None
        self.label_encoder = None
        self.xgb_model = None
        self.mlp_model = None
        self.shap_explainer = None
        self.lime_background: np.ndarray | None = None
        self.model_version_ids: dict[str, str] = {}

    def ensure_loaded(self) -> None:
        if self._loaded:
            return
        if not artifacts_ready():
            raise ArtifactsNotReady(
                "Detection artifacts not found in app/ml/artifacts/. Run train.py first."
            )
        self.feature_names = load_feature_names()
        with open(ARTIFACTS_DIR / "scaler.pkl", "rb") as f:
            self.scaler = pickle.load(f)
        with open(ARTIFACTS_DIR / "label_encoder.pkl", "rb") as f:
            self.label_encoder = pickle.load(f)
        with open(ARTIFACTS_DIR / "xgboost.pkl", "rb") as f:
            self.xgb_model = pickle.load(f)

        shap_path = ARTIFACTS_DIR / "shap_explainer.pkl"
        if shap_path.exists():
            with open(shap_path, "rb") as f:
                self.shap_explainer = pickle.load(f)

        lime_bg_path = ARTIFACTS_DIR / "lime_background.pkl"
        if lime_bg_path.exists():
            with open(lime_bg_path, "rb") as f:
                self.lime_background = pickle.load(f)

        # Deferred: heavy import, only needed once artifacts exist. `from
        # tensorflow import keras` (not the `tf.keras` attribute) — matches
        # train.py's own import exactly. `tf_keras` (installed for
        # sentence-transformers' benefit, see rag.py) redirects the `tf.keras`
        # attribute to itself once transformers imports it, which cannot load
        # a model saved by real Keras 3.
        from tensorflow import keras

        self.mlp_model = keras.models.load_model(ARTIFACTS_DIR / "mlp.keras")
        self.model_version_ids = _latest_model_version_ids()
        self._loaded = True

    def reset(self) -> None:
        """Test/dev hook: force artifacts to be reloaded from disk on next use."""
        self._loaded = False


_registry = _Registry()


def get_feature_names() -> list[str]:
    _registry.ensure_loaded()
    return _registry.feature_names


def get_classes() -> list[str]:
    _registry.ensure_loaded()
    return [str(c) for c in _registry.label_encoder.classes_]


def get_scaler():
    _registry.ensure_loaded()
    return _registry.scaler


def get_xgb_model():
    _registry.ensure_loaded()
    return _registry.xgb_model


def get_shap_explainer():
    _registry.ensure_loaded()
    if _registry.shap_explainer is None:
        raise ArtifactsNotReady("SHAP explainer artifact not found. Run train.py first.")
    return _registry.shap_explainer


def get_lime_background() -> np.ndarray:
    _registry.ensure_loaded()
    if _registry.lime_background is None:
        raise ArtifactsNotReady("LIME background artifact not found. Run train.py first.")
    return _registry.lime_background


def predict(flow: dict, model: str = "xgboost") -> dict:
    """AI_CONTRACTS.md §2 DetectionResult shape."""
    if model not in ("xgboost", "mlp"):
        raise ValueError(f"Unknown model: {model}")

    _registry.ensure_loaded()
    vector = vector_from_flow(flow, _registry.feature_names)
    scaled = _registry.scaler.transform(vector.reshape(1, -1))

    if model == "xgboost":
        proba = _registry.xgb_model.predict_proba(scaled)[0]
    else:
        proba = _registry.mlp_model.predict(scaled, verbose=0)[0]

    classes = _registry.label_encoder.classes_
    proba_dict = {str(cls): float(p) for cls, p in zip(classes, proba)}
    idx = int(np.argmax(proba))
    predicted_class = str(classes[idx])
    confidence = float(proba[idx])

    return {
        "predicted_class": predicted_class,
        "confidence": confidence,
        "proba": proba_dict,
        "model": model,
        "model_version_id": _registry.model_version_ids.get(model, ""),
    }


def get_thresholds(db: Session) -> dict[str, float]:
    """Admin-tunable per-class alert thresholds (IDS.md §4: "control FP/FN
    trade-off explicitly"). Falls back to DEFAULT_THRESHOLDS for any class an
    admin hasn't overridden, and for the whole table before any /admin/
    thresholds POST has ever happened."""
    row = db.query(SystemSetting).filter(SystemSetting.key == _THRESHOLDS_SETTING_KEY).first()
    if row is None:
        return dict(DEFAULT_THRESHOLDS)
    return {**DEFAULT_THRESHOLDS, **row.value_json}


def set_thresholds(
    db: Session, thresholds: dict[str, float], actor_id: str | None = None
) -> dict[str, float]:
    unknown = set(thresholds) - set(DEFAULT_THRESHOLDS)
    if unknown:
        raise ValueError(f"Unknown class(es) for thresholds: {sorted(unknown)}")
    out_of_range = {cls: v for cls, v in thresholds.items() if not 0.0 <= v <= 1.0}
    if out_of_range:
        raise ValueError(f"Thresholds must be in [0,1]: {out_of_range}")

    merged = {**get_thresholds(db), **thresholds}
    row = db.query(SystemSetting).filter(SystemSetting.key == _THRESHOLDS_SETTING_KEY).first()
    if row is None:
        db.add(SystemSetting(key=_THRESHOLDS_SETTING_KEY, value_json=merged))
    else:
        row.value_json = merged

    # Local import: avoid a service/service import cycle at module load time
    # (audit.py is leaf-level, but detection.py is imported very early).
    from app.services import audit

    audit.log_event(
        db,
        actor_id=actor_id,
        event_type="thresholds_changed",
        entity_type="system_setting",
        entity_id=_THRESHOLDS_SETTING_KEY,
        detail={"changed": thresholds},
    )
    db.commit()
    return merged
