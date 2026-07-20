from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.db import get_db
from app.models import Alert, Attribution, Flow
from app.schemas.alert import AlertListOut, AlertOut
from app.schemas.explain import AttributionOut, PerturbRequest, PerturbResultOut
from app.services import explain

router = APIRouter(prefix="/alerts", tags=["alerts"])


def _alert_out(alert: Alert, flow: Flow) -> dict:
    return {
        "id": alert.id,
        "flow_id": alert.flow_id,
        "ts": alert.ts,
        "predicted_class": alert.predicted_class,
        "confidence": alert.confidence,
        "model_version_id": alert.model_version_id,
        "threshold": alert.threshold,
        "status": alert.status,
        "severity": alert.severity,
        "duplicate_count": alert.duplicate_count,
        "src_ip": flow.src_ip,
        "dst_ip": flow.dst_ip,
    }


@router.get("", response_model=AlertListOut)
def list_alerts(
    from_ts: datetime | None = Query(None, alias="from"),
    to_ts: datetime | None = Query(None, alias="to"),
    predicted_class: str | None = Query(None, alias="class"),
    status_filter: str | None = Query(None, alias="status"),
    severity_min: float | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
) -> AlertListOut:
    query = db.query(Alert)
    if from_ts is not None:
        query = query.filter(Alert.ts >= from_ts)
    if to_ts is not None:
        query = query.filter(Alert.ts <= to_ts)
    if predicted_class is not None:
        query = query.filter(Alert.predicted_class == predicted_class)
    if status_filter is not None:
        query = query.filter(Alert.status == status_filter)
    if severity_min is not None:
        query = query.filter(Alert.severity >= severity_min)

    total = query.count()
    alerts = query.order_by(Alert.ts.desc()).offset(offset).limit(limit).all()

    flow_ids = {a.flow_id for a in alerts}
    flows_by_id = {
        f.id: f for f in db.query(Flow).filter(Flow.id.in_(flow_ids)).all()
    } if flow_ids else {}
    items = [_alert_out(a, flows_by_id[a.flow_id]) for a in alerts if a.flow_id in flows_by_id]
    return AlertListOut(total=total, items=items)


@router.get("/{alert_id}", response_model=AlertOut)
def get_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
) -> dict:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    flow = db.get(Flow, alert.flow_id)
    if flow is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Flow not found for alert")
    return _alert_out(alert, flow)


def _load_alert_and_flow(db: Session, alert_id: str) -> tuple[Alert, Flow]:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    flow = db.get(Flow, alert.flow_id)
    if flow is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Flow not found for alert")
    return alert, flow


@router.post("/{alert_id}/ack", response_model=AlertOut)
def ack_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
) -> dict:
    """BACKEND.md §4. Analyst acknowledgement — moves an alert out of the
    "new" bucket (and out of dedup matching, DEDUP_WINDOW in ingestion.py)
    without closing it."""
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found")
    alert.status = "ack"
    db.commit()
    db.refresh(alert)
    flow = db.get(Flow, alert.flow_id)
    return _alert_out(alert, flow)


@router.get("/{alert_id}/explanation", response_model=AttributionOut)
def get_explanation(
    alert_id: str,
    method: str = Query("shap", pattern="^(shap|lime)$"),
    k: int = Query(explain.DEFAULT_K, ge=1, le=50),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
) -> dict:
    alert, flow = _load_alert_and_flow(db, alert_id)

    if method == "shap" and k == explain.DEFAULT_K:
        persisted = (
            db.query(Attribution)
            .filter(Attribution.alert_id == alert_id, Attribution.method == "shap")
            .first()
        )
        if persisted is not None:
            return {
                "method": persisted.method,
                "base_value": persisted.base_value,
                "top_features": persisted.top_features_json,
                "predicted_class": alert.predicted_class,
                "model_version_id": alert.model_version_id,
            }

    try:
        return explain.attribute(
            flow.features_json, alert.predicted_class, alert.model_version_id, method=method, k=k
        )
    except explain.detection.ArtifactsNotReady as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc


@router.post("/{alert_id}/perturb", response_model=PerturbResultOut)
def perturb_alert(
    alert_id: str,
    payload: PerturbRequest,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
) -> dict:
    alert, flow = _load_alert_and_flow(db, alert_id)

    features = payload.features
    if not features:
        attribution = (
            db.query(Attribution)
            .filter(Attribution.alert_id == alert_id, Attribution.method == "shap")
            .first()
        )
        if attribution is None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "No features specified and no persisted SHAP attribution to default to",
            )
        features = [f["feature"] for f in attribution.top_features_json[: payload.k]]

    try:
        return explain.perturb(flow.features_json, features, mode=payload.mode)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except explain.detection.ArtifactsNotReady as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
