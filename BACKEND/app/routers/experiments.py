import csv
import io
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.auth.deps import require_role
from app.db import get_db
from app.services import efm as efm_service
from app.services import explain, latency, xpe
from app.services.detection import ARTIFACTS_DIR
from app.services.ingestion import ReplaySource, run_replay
from app.schemas.experiments import ReplayRequest, ReplaySummary

router = APIRouter(prefix="/experiments", tags=["experiments"])

# Researcher runs experiments; admin can too (pragmatic superuser allowance —
# SRS §4 doesn't define role hierarchy explicitly).
_EXPERIMENT_ROLES = ("researcher", "admin")


@router.post("/replay", response_model=ReplaySummary)
def replay(
    payload: ReplayRequest,
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_EXPERIMENT_ROLES)),
) -> ReplaySummary:
    csv_path = Path(payload.csv_path)
    if not csv_path.is_file() or csv_path.suffix.lower() not in (".csv", ".parquet"):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "csv_path must point to an existing .csv or .parquet file"
        )

    source = ReplaySource(csv_path, rate_per_sec=payload.rate_per_sec)
    summary = run_replay(db, source, model=payload.model)
    return ReplaySummary(**summary)


def _compute_v2_dataset_metrics(exp: str, dataset: str) -> dict:
    """v2 W6 (E12a-d): real per-dataset metrics.json written by
    `train.py --dataset <dataset>` (see train.py's train_generic_v2_dataset /
    train_adfa_v2). Checked by file existence at call time, same as
    app/v2/data/registry.py's own availability checks — a training run that
    happens after this deployment started is picked up immediately, no code
    change or redeploy needed."""
    from app.v2.data import registry as dataset_registry

    if exp != "E1":
        # E2 (perturbation)/E3 (EFM)/E4 (justification) run against whichever
        # model is *currently* live-serving (app/services/detection.py's
        # single ARTIFACTS_DIR) — this deployment has no mechanism to swap
        # that per-request, so a genuine per-dataset result requires actually
        # retraining ARTIFACTS_DIR itself and re-running the (dataset-less)
        # v1 endpoint against it. Honest 501, not a silent fabrication.
        raise HTTPException(
            status.HTTP_501_NOT_IMPLEMENTED,
            f"exp={exp} is not parameterizable by dataset in this deployment: E2/E3/E4 always "
            "evaluate whichever model is currently live-serving at app/services/detection.py's "
            "ARTIFACTS_DIR. Retrain that path on the target dataset and re-run without a "
            "dataset filter to get a real per-dataset E2/E3/E4 result.",
        )

    metrics_path = ARTIFACTS_DIR / dataset / "metrics.json"
    if not metrics_path.exists():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"No {dataset_registry.DATASET_LABELS[dataset]} data/model available yet "
            f"(expected training data at {dataset_registry.expected_path(dataset)}; once present, "
            f"run `python train.py --dataset {dataset}` to populate this).",
        )
    return json.loads(metrics_path.read_text(encoding="utf-8"))


def _compute_metrics(exp: str, db: Session) -> dict:
    if exp == "E1":
        metrics_path = ARTIFACTS_DIR / "metrics.json"
        if not metrics_path.exists():
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No E1 metrics yet — run train.py first")
        return json.loads(metrics_path.read_text(encoding="utf-8"))

    if exp == "E2":
        try:
            return explain.run_perturbation_report(db)
        except explain.detection.ArtifactsNotReady as exc:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc

    if exp == "E3":
        return efm_service.compute_e3_metrics(db)

    if exp == "E4":
        return xpe.compute_e4_metrics(db)

    if exp == "E6":
        return latency.compute_e6_metrics()

    raise HTTPException(status.HTTP_404_NOT_FOUND, f"No metrics available for exp={exp}")


def _rows_for_csv(exp: str, data: dict) -> list[dict]:
    """Flattens each experiment's (differently-shaped) metrics dict into CSV
    rows (SRS AC-5: "Researcher can export E1-E4 metrics as CSV")."""
    if exp == "E1":
        rows = []
        for model_name in ("xgboost", "mlp"):
            model_data = data.get(model_name)
            if not model_data:
                continue
            for cls, per_class_metrics in model_data["per_class"].items():
                rows.append({"model": model_name, "class": cls, **per_class_metrics})
        return rows
    if exp == "E2":
        return data.get("table", [])
    if exp == "E3":
        return [{"index": i, "efm": value} for i, value in enumerate(data.get("distribution", []))]
    if exp == "E4":
        return [data]
    if exp == "E6":
        return [{"stage": stage, **stats} for stage, stats in data.get("stages", {}).items()]
    return [data]


def _to_csv_response(exp: str, data: dict) -> Response:
    rows = _rows_for_csv(exp, data)
    buffer = io.StringIO()
    if rows:
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{exp}_metrics.csv"'},
    )


@router.get("/metrics")
def get_metrics(
    exp: str = Query(...),
    # v2 W6: every existing caller omits this and gets byte-identical
    # behavior (real CICIDS2017 results, unchanged). Any other dataset value
    # honestly 503s — this deployment has never trained/ingested anything
    # else (see app/v2/data/registry.py for what's actually available).
    dataset: str = Query("cicids", pattern="^(cicids|unsw|cic_iot|adfa)$"),
    response_format: str = Query("json", alias="format", pattern="^(json|csv)$"),
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_EXPERIMENT_ROLES)),
):
    if dataset != "cicids":
        data = _compute_v2_dataset_metrics(exp, dataset)
    else:
        data = _compute_metrics(exp, db)
    if response_format == "csv":
        return _to_csv_response(exp, data)
    return data
