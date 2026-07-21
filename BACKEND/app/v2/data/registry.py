"""Dataset registry (W6_CROSS_DATASET.md §2/§4): which datasets are REAL and
locally available right now, checked by actual file existence — never a
hardcoded guess. Only CICIDS2017 ships with this repo; UNSW-NB15,
CIC-IoT-2023, and ADFA-LD become available automatically the moment their
real files are placed at the documented paths below — no code change needed.
"""
from __future__ import annotations

from pathlib import Path

from app.config import get_settings

# Settings-driven, not a Path(__file__) computation — the container's directory
# layout doesn't mirror the host repo's, so a relative parents[N] walk resolves
# to the wrong place under Docker (see config.py's DATASETS_ROOT for the full
# explanation). docker-compose.yml sets this to /data (its real bind mount);
# local (non-Docker) dev overrides it via .env to the host DATASETS/ folder.
DATASETS_ROOT = Path(get_settings().DATASETS_ROOT)

DATASET_LABELS = {
    "cicids": "CICIDS2017",
    "unsw": "UNSW-NB15",
    "cic_iot": "CIC-IoT-2023",
    "adfa": "ADFA-LD",
}


def _unsw_available() -> bool:
    root = DATASETS_ROOT / "UNSW"
    return (root / "UNSW_NB15_training-set.csv").exists() and (root / "UNSW_NB15_testing-set.csv").exists()


def _cic_iot_available() -> bool:
    root = DATASETS_ROOT / "CIC_IOT"
    return root.is_dir() and any(root.glob("*.csv"))


def _adfa_available() -> bool:
    root = DATASETS_ROOT / "ADFA"
    return (root / "Training_Data_Master").is_dir() and (root / "Attack_Data_Master").is_dir()


def is_available(dataset: str) -> bool:
    if dataset == "cicids":
        return (DATASETS_ROOT / "RAW_INSCOPE").is_dir() or (DATASETS_ROOT / "RAW").is_dir()
    if dataset == "unsw":
        return _unsw_available()
    if dataset == "cic_iot":
        return _cic_iot_available()
    if dataset == "adfa":
        return _adfa_available()
    raise ValueError(f"Unknown dataset: {dataset}")


def expected_path(dataset: str) -> str:
    return {
        "cicids": str(DATASETS_ROOT / "RAW_INSCOPE"),
        "unsw": str(DATASETS_ROOT / "UNSW" / "UNSW_NB15_{training,testing}-set.csv"),
        "cic_iot": str(DATASETS_ROOT / "CIC_IOT" / "*.csv"),
        "adfa": str(DATASETS_ROOT / "ADFA" / "{Training,Validation,Attack}_Data_Master"),
    }[dataset]


def status() -> list[dict]:
    return [
        {"dataset": key, "label": label, "available": is_available(key), "expected_path": expected_path(key)}
        for key, label in DATASET_LABELS.items()
    ]
