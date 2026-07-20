"""Golden test for the Justification Object (AI_GOLDEN_TESTS.md GT-4). See
tests/test_xpe.py::test_autonomous_policy_without_efm_still_requires_approval
for GT-4's second assertion (an autonomous policy with efm not yet computed
must not execute — BR-2).
"""
import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.models import Flow
from app.services import xpe
from tests.test_xpe import make_alert, make_policy


def test_gt4_justification_object_completeness_for_a_high_risk_dos_alert():
    db = SessionLocal()
    try:
        # confidence=0.9, severity=0.8 -> risk = 0.5*0.9 + 0.4*0.8 = 0.77,
        # GT-4's own worked "High" band example (0.7 <= risk < 0.85).
        make_policy(
            db, "DoS-GoldenEye", min_risk=0.05, action_type="block_ip", autonomy="approval_required"
        )
        alert = make_alert(db, "DoS-GoldenEye", confidence=0.9, technique_id="T1498", severity=0.8)
        src_ip = db.get(Flow, alert.flow_id).src_ip

        action = xpe.create_action(db, alert)
        justification = action.justification_json

        settings = get_settings()
        expected_risk = settings.RISK_WEIGHT_CONFIDENCE * 0.9 + settings.RISK_WEIGHT_SEVERITY * 0.8
        assert justification["risk_score"] == pytest.approx(expected_risk)
        assert 0.7 <= justification["risk_score"] < 0.85
        assert justification["risk_band"] == "High"

        assert justification["action_type"] == "BLOCK_IP"
        assert justification["target"] == src_ip
        assert justification["policy"]["autonomy"] == "approval_required"
        assert justification["rollback"]["reversible"] is True
        assert justification["rollback"]["restore_action"] == "UNBLOCK_IP"
        assert justification["human"]["required"] is True
        assert justification["narrative"] is None
        assert justification["faithfulness"] == {"efm": None, "flagged": False}
    finally:
        db.close()
