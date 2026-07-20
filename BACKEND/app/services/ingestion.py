"""Flow ingestion + the detection→alert pipeline step (IDS.md §1-2).

Keeps ingestion behind a FlowSource interface so the pipeline doesn't care
whether flows come from a CSV replay, a generator, or (future) a live
exporter — they all produce the same flow dict shape.
"""
from __future__ import annotations

import hashlib
import time
from datetime import timedelta
from pathlib import Path
from typing import Iterator, Protocol

import pandas as pd
from sqlalchemy.orm import Session

from app.models import Alert, Attribution, Flow, ModelVersion, ThreatTechnique
from app.services import correlation, events, explain, latency, xpe
from app.services.detection import get_feature_names, get_thresholds, predict
from app.services.preprocess import vector_from_flow
from app.services.threat_map import CLASS_TECHNIQUE_MAP
from app.workers import narration_worker

# IDS.md §4: "identical (src, class) within a short window increments a
# counter instead of spamming." Reuses correlation.py's 5-minute notion of
# "short window" so the two burst-suppression mechanisms agree.
DEDUP_WINDOW = timedelta(minutes=5)


class FlowSource(Protocol):
    def stream(self) -> Iterator[dict]: ...


class ReplaySource:
    """Streams flow rows from a CICIDS2017-shaped CSV or parquet file at a
    configurable rate (IDS.md §2 — replay mode, the default/demo/experiment
    ingestion mode)."""

    def __init__(self, csv_path: str | Path, rate_per_sec: float = 0.0) -> None:
        self.csv_path = Path(csv_path)
        self.rate_per_sec = rate_per_sec

    def stream(self) -> Iterator[dict]:
        raw = (
            pd.read_parquet(self.csv_path)
            if self.csv_path.suffix == ".parquet"
            else pd.read_csv(self.csv_path, low_memory=False)
        )
        raw.columns = [str(c).strip() for c in raw.columns]
        delay = 1.0 / self.rate_per_sec if self.rate_per_sec > 0 else 0.0
        for _, row in raw.iterrows():
            yield row.to_dict()
            if delay:
                time.sleep(delay)


def _pick(row: dict, *names: str, default: object) -> object:
    for name in names:
        value = row.get(name)
        if value is not None and value == value:  # excludes NaN
            return value
    return default


def _synthetic_ip(row: dict) -> str:
    """Some real CICIDS2017 distributions ship with IP/port metadata already
    stripped (privacy/hygiene). Rather than every such flow colliding on one
    fallback target, derive a stable-per-row pseudo-IP from its feature
    values — clearly non-routable (10.x), just enough to keep a replay demo's
    alerts/actions visually distinct. Never used when a real IP column exists.
    """
    digest = hashlib.md5(repr(sorted(row.items())).encode(), usedforsecurity=False).hexdigest()
    return f"10.{int(digest[0:2], 16)}.{int(digest[2:4], 16)}.{int(digest[4:6], 16)}"


def _flow_meta(row: dict) -> dict:
    synthetic = _synthetic_ip(row)
    return {
        "src_ip": str(_pick(row, "Source IP", "Src IP", default=synthetic)),
        "dst_ip": str(_pick(row, "Destination IP", "Dst IP", default="0.0.0.0")),
        "src_port": int(_pick(row, "Source Port", "Src Port", default=0)),
        "dst_port": int(_pick(row, "Destination Port", "Dst Port", default=0)),
        "protocol": str(_pick(row, "Protocol", default="TCP")),
    }


def process_flow(
    db: Session,
    row: dict,
    model: str = "xgboost",
    source: str = "replay",
    llm_client=None,
) -> Alert | None:
    """Full analysis pipeline (SYSTEM_ARCHITECTURE.md §3): preprocess -> detect
    -> explain -> alert -> correlate -> risk -> xpe -> (act|queue|suggest) ->
    narrate+EFM. Returns the created Alert, or None if no alert fired.
    """
    with latency.timed_stage("detect"):
        result = predict(row, model=model)

    # Raw (unscaled) feature vector, keyed by feature_names — persisted so
    # explanations stay reproducible later without the original CSV
    # (DATABASE.md §2 flows.features_json).
    feature_names = get_feature_names()
    raw_vector = vector_from_flow(row, feature_names)
    features_json = dict(zip(feature_names, raw_vector.tolist()))

    meta = _flow_meta(row)
    flow = Flow(
        src_ip=meta["src_ip"],
        dst_ip=meta["dst_ip"],
        src_port=meta["src_port"],
        dst_port=meta["dst_port"],
        protocol=meta["protocol"],
        features_json=features_json,
        source=source,
    )
    db.add(flow)
    db.flush()

    predicted_class = result["predicted_class"]
    confidence = result["confidence"]
    threshold = get_thresholds(db).get(predicted_class)
    if threshold is None or confidence < threshold:
        db.commit()
        return None

    # Deduplication (IDS.md §4): a repeat of the same (src_ip, class) within
    # DEDUP_WINDOW bumps the existing alert's counter instead of re-running
    # the full explain/correlate/risk/xpe/narrate pipeline for noise.
    dedup_window_start = flow.ts - DEDUP_WINDOW
    existing = (
        db.query(Alert)
        .join(Flow, Flow.id == Alert.flow_id)
        .filter(
            Flow.src_ip == meta["src_ip"],
            Alert.predicted_class == predicted_class,
            Alert.status == "new",
            Alert.ts >= dedup_window_start,
        )
        .order_by(Alert.ts.desc())
        .first()
    )
    if existing is not None:
        existing.duplicate_count += 1
        db.commit()
        db.refresh(existing)
        return existing

    technique_id = CLASS_TECHNIQUE_MAP.get(predicted_class)
    technique = (
        db.query(ThreatTechnique).filter(ThreatTechnique.technique_id == technique_id).first()
        if technique_id
        else None
    )
    severity = technique.severity if technique is not None else 0.5

    model_version_id = result["model_version_id"] or None
    if model_version_id is None:
        # Detection ran (artifacts loaded) but no DB row was found for this model
        # kind — shouldn't happen once train.py has run, but never persist an
        # Alert with a dangling FK.
        latest = db.query(ModelVersion).filter(ModelVersion.kind == model).first()
        model_version_id = latest.id if latest is not None else None
    if model_version_id is None:
        db.commit()
        raise RuntimeError("No model_versions row found; run train.py before ingesting flows")

    alert = Alert(
        flow_id=flow.id,
        predicted_class=predicted_class,
        confidence=confidence,
        model_version_id=model_version_id,
        threshold=threshold,
        status="new",
        severity=severity,
    )
    db.add(alert)
    db.flush()

    # SHAP.explain -> attribution -> persist (IDS.md §1 pipeline). LIME stays
    # on-demand only (EXPLAINABLE_AI.md §2).
    with latency.timed_stage("explain"):
        attribution_result = explain.attribute_shap(
            features_json, predicted_class, model_version_id, k=explain.DEFAULT_K
        )
    db.add(
        Attribution(
            alert_id=alert.id,
            method="shap",
            top_features_json=attribution_result["top_features"],
            base_value=attribution_result["base_value"],
        )
    )

    db.commit()
    db.refresh(alert)
    events.emit(
        "new_alert",
        {
            "id": alert.id,
            "predicted_class": alert.predicted_class,
            "confidence": alert.confidence,
            "severity": alert.severity,
            "status": alert.status,
        },
    )

    # ...alert -> correlate -> risk -> xpe (SYSTEM_ARCHITECTURE.md §3 stages 6-8).
    with latency.timed_stage("correlate"):
        incident = correlation.correlate(db, alert, meta["src_ip"])

    with latency.timed_stage("risk_xpe"):
        action = xpe.create_action(db, alert, incident=incident)

    # ...xpe -> narrate -> EFM (Roadmap Sprint 4). Called synchronously today —
    # QUEUE_BACKEND=inprocess is the only backend implemented so far — but
    # narration_worker.process_alert's own logic doesn't change once a real
    # background queue exists (see narration_worker.py docstring).
    with latency.timed_stage("narrate_efm"):
        narration_worker.process_alert(db, alert, action=action, llm_client=llm_client)

    return alert


def run_replay(
    db: Session, source: FlowSource, model: str = "xgboost", llm_client=None
) -> dict:
    """Runs a FlowSource end to end through the pipeline. Returns a summary used
    by POST /experiments/replay."""
    flows_processed = 0
    alerts_raised = 0
    for row in source.stream():
        alert = process_flow(db, row, model=model, llm_client=llm_client)
        flows_processed += 1
        if alert is not None:
            alerts_raised += 1
    return {"flows_processed": flows_processed, "alerts_raised": alerts_raised}
