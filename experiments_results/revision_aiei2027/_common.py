"""Shared paths for the AIEI 2027 camera-ready revision checks.

Everything here reads the ORIGINAL publication run (database + backed-up real
CICIDS2017 artifacts) and writes only into this revision_aiei2027/ folder.
Nothing in experiments_results/publication_run_20260817_182057/ or
BACKEND/app/ml/artifacts/ is modified.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "BACKEND"
DATA_DIR = ROOT / "DATASETS" / "RAW_INSCOPE"
RUN = ROOT / "experiments_results" / "publication_run_20260817_182057"
RUN_DB = RUN / "logs" / "publication_run.db"
REAL_ARTIFACTS = RUN / "artifacts_backup" / "real_cicids2017_trained_artifacts"

OUT = Path(__file__).resolve().parent / "outputs"
FIG = Path(__file__).resolve().parent / "figures"
OUT.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)

SEED = 42


def ro_connect():
    import sqlite3

    return sqlite3.connect(f"file:{RUN_DB.as_posix()}?mode=ro", uri=True)
