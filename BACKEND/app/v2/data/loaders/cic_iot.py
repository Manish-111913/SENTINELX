"""CIC-IoT-2023 loader (optional per W6_CROSS_DATASET.md §2). Expects one
CSV per attack scenario under DATASETS/CIC_IOT/ (the dataset's own release
layout) — concatenates them all, applying the same identifier-column-drop
convention as v1's CICIDS preprocessing (AI_ENV_SETUP.md §6).
"""
from __future__ import annotations

import pandas as pd

from app.v2.data.registry import DATASETS_ROOT, is_available

IDENTIFIER_COLUMNS = ["Flow ID", "Src IP", "Dst IP", "Timestamp"]
LABEL_COLUMN_CANDIDATES = ("label", "Label")


class DatasetNotAvailableError(FileNotFoundError):
    pass


def load_and_clean() -> pd.DataFrame:
    if not is_available("cic_iot"):
        raise DatasetNotAvailableError(
            f"CIC-IoT-2023 not found. Place its per-scenario CSV files under {DATASETS_ROOT / 'CIC_IOT'} to enable this dataset."
        )
    root = DATASETS_ROOT / "CIC_IOT"
    frames = [pd.read_csv(f, low_memory=False) for f in sorted(root.glob("*.csv"))]
    df = pd.concat(frames, ignore_index=True)
    df.columns = [str(c).strip() for c in df.columns]

    label_col = next((c for c in LABEL_COLUMN_CANDIDATES if c in df.columns), None)
    if label_col is None:
        raise ValueError("CIC-IoT-2023 CSVs must contain a label column")

    feature_cols = [c for c in df.columns if c not in IDENTIFIER_COLUMNS and c != label_col]
    for col in feature_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=feature_cols)
    return df[feature_cols + [label_col]].reset_index(drop=True)


def feature_count() -> int:
    df = load_and_clean()
    return len(df.columns) - 1
