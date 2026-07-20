"""Tests for correlation.py (IDS.md §5): window-based incident grouping."""
from app.db import SessionLocal
from app.models import IncidentAlert
from app.services import correlation
from tests.test_xpe import make_alert


def test_alerts_from_same_src_and_technique_group_into_one_incident():
    db = SessionLocal()
    try:
        alert1 = make_alert(
            db, "DoS-slowloris", confidence=0.9, technique_id="T1498", severity=0.8, src_ip="10.1.1.1"
        )
        alert2 = make_alert(
            db, "DoS-slowloris", confidence=0.95, technique_id="T1498", severity=0.8, src_ip="10.1.1.1"
        )

        incident1 = correlation.correlate(db, alert1, "10.1.1.1")
        incident2 = correlation.correlate(db, alert2, "10.1.1.1")

        assert incident1.id == incident2.id
        member_ids = {
            row.alert_id
            for row in db.query(IncidentAlert).filter(IncidentAlert.incident_id == incident1.id).all()
        }
        assert member_ids == {alert1.id, alert2.id}
    finally:
        db.close()


def test_alerts_from_different_src_ip_get_separate_incidents():
    db = SessionLocal()
    try:
        alert1 = make_alert(
            db, "DoS-GoldenEye", confidence=0.9, technique_id="T1498", severity=0.8, src_ip="10.2.2.1"
        )
        alert2 = make_alert(
            db, "DoS-GoldenEye", confidence=0.9, technique_id="T1498", severity=0.8, src_ip="10.2.2.2"
        )

        incident1 = correlation.correlate(db, alert1, "10.2.2.1")
        incident2 = correlation.correlate(db, alert2, "10.2.2.2")

        assert incident1.id != incident2.id
    finally:
        db.close()


def test_alerts_same_src_different_technique_get_separate_incidents():
    db = SessionLocal()
    try:
        alert1 = make_alert(
            db, "PortScan", confidence=0.9, technique_id="T1046", severity=0.5, src_ip="10.3.3.1"
        )
        alert2 = make_alert(
            db, "SSH-Patator", confidence=0.9, technique_id="T1110", severity=0.7, src_ip="10.3.3.1"
        )

        incident1 = correlation.correlate(db, alert1, "10.3.3.1")
        incident2 = correlation.correlate(db, alert2, "10.3.3.1")

        assert incident1.id != incident2.id
        assert incident1.technique != incident2.technique
    finally:
        db.close()


def test_correlation_weight_scales_with_burst_size_and_caps_at_one():
    db = SessionLocal()
    try:
        src_ip = "10.4.4.1"
        incident = None
        for _ in range(6):
            alert = make_alert(
                db, "DoS-Hulk", confidence=0.9, technique_id="T1498", severity=0.8, src_ip=src_ip
            )
            incident = correlation.correlate(db, alert, src_ip)

        assert correlation.correlation_weight(db, incident) == 1.0  # 6 alerts >= 5 -> capped
    finally:
        db.close()


def test_correlation_weight_zero_for_a_single_alert():
    db = SessionLocal()
    try:
        alert = make_alert(
            db, "FTP-Patator", confidence=0.9, technique_id="T1110", severity=0.7, src_ip="10.5.5.1"
        )
        incident = correlation.correlate(db, alert, "10.5.5.1")
        assert correlation.correlation_weight(db, incident) == 0.0
    finally:
        db.close()
