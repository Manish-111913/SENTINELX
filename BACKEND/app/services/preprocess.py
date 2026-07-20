"""Versioned feature transform (v1). Train and inference MUST both go through
this module so SHAP/LIME/perturbation see the exact same feature space
(AI_CONTRACTS.md §1, AI_MODELS.md §2)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

FEATURE_TRANSFORM_VERSION = "v1"

ARTIFACTS_DIR = Path(__file__).resolve().parent.parent / "ml" / "artifacts"
FEATURE_NAMES_PATH = ARTIFACTS_DIR / "feature_names.json"

# Columns that identify/leak rather than describe traffic behaviour — never fed to the
# model as a feature (AI_ENV_SETUP.md §6, AI_MODELS.md §2). Destination Port is kept,
# matching common CICIDS2017 practice (incl. the base paper).
IDENTIFIER_COLUMNS = {
    "Flow ID",
    "Source IP",
    "Src IP",
    "Destination IP",
    "Dst IP",
    "Timestamp",
    "Source Port",
    "Src Port",
}

LABEL_COLUMN_CANDIDATES = ("Label", "label")

# Scope frozen to the 7 classes AI_MODELS.md §1.1 names explicitly (roadmap risk register:
# avoid the 26-module/attack-type wishlist). Keys are the raw CICIDS2017 label, lowercased
# and whitespace-collapsed; values are the canonical class name used everywhere else in the
# app (THREAT_INTEL.md §2 mapping, seeded policies).
RAW_LABEL_MAP = {
    "benign": "BENIGN",
    "dos hulk": "DoS-Hulk",
    "dos goldeneye": "DoS-GoldenEye",
    "dos slowloris": "DoS-slowloris",
    "ftp-patator": "FTP-Patator",
    "ssh-patator": "SSH-Patator",
    "portscan": "PortScan",
}
TARGET_CLASSES = sorted(set(RAW_LABEL_MAP.values()))
ATTACK_CLASSES = sorted(c for c in TARGET_CLASSES if c != "BENIGN")


def _normalize_label(raw: object) -> str | None:
    key = " ".join(str(raw).strip().split()).lower()
    return RAW_LABEL_MAP.get(key)


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    return df


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Column-name whitespace fix, inf/NaN handling, label normalization + scope
    filter (AI_ENV_SETUP.md §6). Returns a frame with feature columns (in a fixed
    order) plus a canonical `label` column. Rows with NaN/inf in any feature, or
    a label outside the frozen 7-class scope, are dropped — never imputed, so
    training data stays a faithful (if smaller) subset of the source CSV.
    """
    df = normalize_columns(df)

    label_col = next((c for c in LABEL_COLUMN_CANDIDATES if c in df.columns), None)
    if label_col is None:
        raise ValueError("No label column found in input CSV")

    normalized = df[label_col].map(_normalize_label)
    df = df.loc[normalized.notna()].copy()
    df["label"] = normalized.loc[normalized.notna()]

    feature_cols = sorted(
        c for c in df.columns if c not in IDENTIFIER_COLUMNS and c not in (label_col, "label")
    )
    for col in feature_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df[feature_cols] = df[feature_cols].replace([np.inf, -np.inf], np.nan)
    df = df.dropna(subset=feature_cols)

    return df[feature_cols + ["label"]].reset_index(drop=True)


def load_feature_names() -> list[str]:
    return json.loads(FEATURE_NAMES_PATH.read_text(encoding="utf-8"))


def vector_from_flow(flow: dict, feature_names: list[str]) -> np.ndarray:
    """Build a raw (unscaled) feature vector in feature_names order from a flow
    dict. Missing/non-numeric/non-finite values default to 0.0 so partial or
    noisy live/replay flow dicts never crash inference."""
    values = []
    for name in feature_names:
        raw_value = flow.get(name, 0.0)
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            value = 0.0
        if not np.isfinite(value):
            value = 0.0
        values.append(value)
    return np.array(values, dtype=float)
