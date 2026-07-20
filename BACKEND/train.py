"""SENTINELX detection training (Sprint 1 / E1, AI_MODELS.md §1.3).

Loads CICIDS2017-shaped CSVs or parquet files, cleans them via
app.services.preprocess, trains XGBoost (primary) + a Keras MLP (base-paper
baseline), fits a SHAP TreeExplainer on XGBoost, and persists everything to
app/ml/artifacts/ plus model_versions rows.

Usage:
    python train.py --data-dir /path/to/cicids/csvs                    # real CICIDS2017 (CSV or parquet)
    python train.py --data-dir tests/fixtures                           # synthetic dev fixture
    python train.py --data-dir /path --benign-train-cap 150000          # undersample BENIGN in TRAIN only
"""
from __future__ import annotations

import os

# Must be set before the FIRST `import tensorflow` anywhere in the process.
# `tf_keras` (installed for sentence-transformers/rag.py's benefit) silently
# redirects tf.keras / `from tensorflow import keras` to itself (Keras 2) the
# moment it's imported, and a model saved under one Keras implementation
# can't be loaded under the other (see app/services/detection.py). Pinning
# this keeps train.py and the server (app/main.py) consistent.
os.environ.setdefault("TF_USE_LEGACY_KERAS", "0")

import argparse
import json
import pickle
import random
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import shap
import tensorflow as tf
import xgboost as xgb
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from tensorflow import keras

from app.services.preprocess import FEATURE_TRANSFORM_VERSION, clean_dataframe

SEED = 42
ARTIFACTS_DIR = Path(__file__).resolve().parent / "app" / "ml" / "artifacts"


def set_seeds(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    tf.random.set_seed(seed)


def load_and_clean(data_dir: Path) -> pd.DataFrame:
    paths = sorted(data_dir.glob("*.csv")) + sorted(data_dir.glob("*.parquet"))
    if not paths:
        raise FileNotFoundError(f"No CSV or parquet files found in {data_dir}")
    frames = []
    for path in paths:
        raw = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path, low_memory=False)
        frames.append(clean_dataframe(raw))
    df = pd.concat(frames, ignore_index=True)
    if df.empty:
        raise ValueError("No rows survived cleaning — check input files")
    return df


def undersample_majority_class(
    X: np.ndarray, y: np.ndarray, majority_label: int, cap: int, seed: int = SEED
) -> tuple[np.ndarray, np.ndarray]:
    """Train-only class-imbalance handling (AI_ENV_SETUP.md §6: "Use class
    weights or SMOTE on TRAIN ONLY — never on test"). Undersamples the
    majority class down to `cap` rows in TRAIN; every other class, and
    val/test, are left at their natural distribution."""
    rng = np.random.default_rng(seed)
    majority_idx = np.where(y == majority_label)[0]
    minority_idx = np.where(y != majority_label)[0]
    if len(majority_idx) > cap:
        majority_idx = rng.choice(majority_idx, size=cap, replace=False)
    keep_idx = np.concatenate([majority_idx, minority_idx])
    rng.shuffle(keep_idx)
    return X[keep_idx], y[keep_idx]


def per_class_metrics(y_true: np.ndarray, y_pred: np.ndarray, classes: list[str]) -> dict:
    """Accuracy/Precision/Recall(Sensitivity)/Specificity/F1 per class + confusion
    matrix — same metric set as the base paper (IDS.md §6) for a direct comparison."""
    cm = confusion_matrix(y_true, y_pred, labels=classes)
    total = cm.sum()
    per_class: dict[str, dict] = {}
    for i, cls in enumerate(classes):
        tp = int(cm[i, i])
        fn = int(cm[i, :].sum() - tp)
        fp = int(cm[:, i].sum() - tp)
        tn = int(total - tp - fn - fp)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        specificity = tn / (tn + fp) if (tn + fp) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        accuracy = (tp + tn) / total if total else 0.0
        per_class[cls] = {
            "accuracy": accuracy,
            "precision": precision,
            "recall": recall,
            "specificity": specificity,
            "f1": f1,
            "support": int(cm[i, :].sum()),
        }
    return {"per_class": per_class, "confusion_matrix": cm.tolist(), "classes": classes}


def build_mlp(input_dim: int, num_classes: int) -> keras.Model:
    """Mirrors the base paper: input -> dense(relu) -> dense(relu) -> dense(softmax)
    (AI_MODELS.md §1.2)."""
    model = keras.Sequential(
        [
            keras.layers.Input(shape=(input_dim,)),
            keras.layers.Dense(64, activation="relu"),
            keras.layers.Dense(32, activation="relu"),
            keras.layers.Dense(num_classes, activation="softmax"),
        ]
    )
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return model


def _register_model_versions(metrics_payload: dict) -> None:
    from app.db import Base, SessionLocal, engine
    from app.models import ModelVersion

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        db.add(
            ModelVersion(
                name="xgboost_v1",
                kind="xgboost",
                path=str(ARTIFACTS_DIR / "xgboost.pkl"),
                metrics_json=metrics_payload["xgboost"],
            )
        )
        db.add(
            ModelVersion(
                name="mlp_v1",
                kind="mlp",
                path=str(ARTIFACTS_DIR / "mlp.keras"),
                metrics_json=metrics_payload["mlp"],
            )
        )
        db.add(
            ModelVersion(
                name="scaler_v1",
                kind="scaler",
                path=str(ARTIFACTS_DIR / "scaler.pkl"),
                metrics_json=None,
            )
        )
        db.add(
            ModelVersion(
                name="shap_v1",
                kind="shap",
                path=str(ARTIFACTS_DIR / "shap_explainer.pkl"),
                metrics_json=None,
            )
        )
        db.commit()
    finally:
        db.close()


def main(data_dir: Path, benign_train_cap: int | None = None) -> None:
    set_seeds()
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    df = load_and_clean(data_dir)
    feature_names = [c for c in df.columns if c != "label"]
    classes = sorted(df["label"].unique().tolist())

    X = df[feature_names].to_numpy(dtype=float)
    label_encoder = LabelEncoder().fit(classes)
    y = label_encoder.transform(df["label"].to_numpy())

    # Split on the FULL natural distribution first, so val/test stay
    # representative of real-world class balance — undersampling (if any)
    # only ever touches the resulting TRAIN split (AI_ENV_SETUP.md §6).
    X_train, X_temp, y_train, y_temp = train_test_split(
        X, y, test_size=0.4, random_state=SEED, stratify=y
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp, test_size=0.5, random_state=SEED, stratify=y_temp
    )

    if benign_train_cap is not None and "BENIGN" in classes:
        benign_label = int(label_encoder.transform(["BENIGN"])[0])
        n_before = len(X_train)
        X_train, y_train = undersample_majority_class(X_train, y_train, benign_label, benign_train_cap)
        print(f"Undersampled BENIGN in TRAIN only: {n_before:,} -> {len(X_train):,} rows (val/test untouched).")

    scaler = StandardScaler().fit(X_train)
    X_train_s = scaler.transform(X_train)
    X_val_s = scaler.transform(X_val)
    X_test_s = scaler.transform(X_test)

    # XGBoost (primary) — AI_MODELS.md §1.1
    xgb_model = xgb.XGBClassifier(
        n_estimators=300,
        max_depth=8,
        learning_rate=0.1,
        objective="multi:softprob",
        num_class=len(classes),
        random_state=SEED,
        eval_metric="mlogloss",
    )
    xgb_model.fit(X_train_s, y_train)
    xgb_pred = xgb_model.predict(X_test_s)
    xgb_metrics = per_class_metrics(
        label_encoder.inverse_transform(y_test),
        label_encoder.inverse_transform(xgb_pred),
        classes,
    )

    # MLP baseline (mirrors the base paper) — AI_MODELS.md §1.2. batch_size
    # scales with train size — 32 is fine for a small dev fixture but makes a
    # real CICIDS2017-scale run (hundreds of thousands of rows) needlessly slow.
    mlp_batch_size = min(256, max(32, len(X_train) // 200))
    mlp_model = build_mlp(X_train_s.shape[1], len(classes))
    mlp_model.fit(
        X_train_s,
        y_train,
        validation_data=(X_val_s, y_val),
        epochs=15,
        batch_size=mlp_batch_size,
        verbose=0,
    )
    mlp_pred = np.argmax(mlp_model.predict(X_test_s, verbose=0), axis=1)
    mlp_metrics = per_class_metrics(
        label_encoder.inverse_transform(y_test),
        label_encoder.inverse_transform(mlp_pred),
        classes,
    )

    # SHAP TreeExplainer on XGBoost — exact, millisecond-fast (AI_MODELS.md §1.1,
    # AI_ENV_SETUP.md §2).
    explainer = shap.TreeExplainer(xgb_model)

    # Small RAW (unscaled) background sample for LIME's local surrogate model
    # (AI_ENV_SETUP.md §3 — keep it small so per-alert LIME stays fast/on-demand).
    bg_size = min(200, X_train.shape[0])
    bg_idx = np.random.default_rng(SEED).choice(X_train.shape[0], size=bg_size, replace=False)
    lime_background = X_train[bg_idx]

    trained_at = datetime.now(timezone.utc).isoformat()

    with open(ARTIFACTS_DIR / "xgboost.pkl", "wb") as f:
        pickle.dump(xgb_model, f)
    mlp_model.save(ARTIFACTS_DIR / "mlp.keras")
    with open(ARTIFACTS_DIR / "scaler.pkl", "wb") as f:
        pickle.dump(scaler, f)
    with open(ARTIFACTS_DIR / "label_encoder.pkl", "wb") as f:
        pickle.dump(label_encoder, f)
    with open(ARTIFACTS_DIR / "shap_explainer.pkl", "wb") as f:
        pickle.dump(explainer, f)
    with open(ARTIFACTS_DIR / "lime_background.pkl", "wb") as f:
        pickle.dump(lime_background, f)
    (ARTIFACTS_DIR / "feature_names.json").write_text(
        json.dumps(feature_names, indent=2), encoding="utf-8"
    )

    metrics_payload = {
        "feature_transform_version": FEATURE_TRANSFORM_VERSION,
        "trained_at": trained_at,
        "n_train": len(X_train),
        "n_val": len(X_val),
        "n_test": len(X_test),
        "classes": classes,
        "xgboost": xgb_metrics,
        "mlp": mlp_metrics,
    }
    (ARTIFACTS_DIR / "metrics.json").write_text(
        json.dumps(metrics_payload, indent=2), encoding="utf-8"
    )

    _register_model_versions(metrics_payload)

    print(
        f"Trained on {len(df)} rows ({len(feature_names)} features, {len(classes)} classes): "
        f"{X_train.shape[0]} train / {X_val.shape[0]} val / {X_test.shape[0]} test."
    )
    print(f"Artifacts written to {ARTIFACTS_DIR}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir", type=Path, required=True, help="Directory of CICIDS2017-shaped CSV/parquet files"
    )
    parser.add_argument(
        "--benign-train-cap",
        type=int,
        default=None,
        help="Undersample BENIGN to this many rows in TRAIN only (val/test stay natural); omit to use all",
    )
    args = parser.parse_args()
    main(args.data_dir, benign_train_cap=args.benign_train_cap)
