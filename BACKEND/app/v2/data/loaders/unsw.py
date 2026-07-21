"""UNSW-NB15 loader (W6_CROSS_DATASET.md §4). Expects the official
train/test split at DATASETS/UNSW/UNSW_NB15_{training,testing}-set.csv (the
standard release most published work uses). Encodes the 3 categorical
columns (proto, service, state) and drops identifier/leaky columns, matching
v1's own CICIDS convention (AI_ENV_SETUP.md §6 / app/services/preprocess.py)
of never feeding raw identifiers to the model as features.
"""
from __future__ import annotations

import pandas as pd

from app.v2.data.registry import DATASETS_ROOT, is_available

CATEGORICAL_COLUMNS = ["proto", "service", "state"]
IDENTIFIER_COLUMNS = ["id"]
LABEL_COLUMN = "label"  # binary: 0=normal, 1=attack
ATTACK_CAT_COLUMN = "attack_cat"  # multi-class label


class DatasetNotAvailableError(FileNotFoundError):
    pass


def _paths() -> tuple:
    root = DATASETS_ROOT / "UNSW"
    return root / "UNSW_NB15_training-set.csv", root / "UNSW_NB15_testing-set.csv"


def load_and_clean() -> pd.DataFrame:
    """Real loader — raises DatasetNotAvailableError (never fabricates a
    substitute) when the real files aren't present at the documented path."""
    if not is_available("unsw"):
        train_path, test_path = _paths()
        raise DatasetNotAvailableError(
            f"UNSW-NB15 not found. Place the official train/test split at {train_path} and {test_path} to enable this dataset."
        )
    train_path, test_path = _paths()
    df = pd.concat([pd.read_csv(train_path), pd.read_csv(test_path)], ignore_index=True)
    df.columns = [str(c).strip().lower() for c in df.columns]

    feature_cols = [c for c in df.columns if c not in IDENTIFIER_COLUMNS + [LABEL_COLUMN, ATTACK_CAT_COLUMN]]
    df = df.dropna(subset=feature_cols)

    encoded = pd.get_dummies(df[feature_cols], columns=[c for c in CATEGORICAL_COLUMNS if c in feature_cols])
    encoded[LABEL_COLUMN] = df[LABEL_COLUMN].values
    if ATTACK_CAT_COLUMN in df.columns:
        encoded[ATTACK_CAT_COLUMN] = df[ATTACK_CAT_COLUMN].values
    return encoded.reset_index(drop=True)


def feature_count() -> int:
    df = load_and_clean()
    exclude = {LABEL_COLUMN, ATTACK_CAT_COLUMN}
    return len([c for c in df.columns if c not in exclude])
