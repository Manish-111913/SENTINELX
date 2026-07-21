"""W1 adversarial/defense tests — real trained model, real SHAP/LIME, real
narrate+efm pipeline (only the LLM is faked, same pattern as
test_narration_worker.py), so these exercise genuine attack/defense math.
"""
import json
from pathlib import Path

import pandas as pd
import pytest

import train as train_module
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import ThreatTechnique, User
from app.services import detection, ingestion
from app.v2.adversarial import evasion, scaffolding, service
from app.v2.defense import ensemble_explainer, stability_monitor

FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURE_CSV = FIXTURE_DIR / "synthetic_cicids_sample.csv"
ATTACK_SUBSET_PATH = Path(__file__).parent.parent / "app" / "data" / "attack_subset.json"


@pytest.fixture(scope="module", autouse=True)
def _train_once():
    train_module.main(FIXTURE_DIR)
    detection._registry.reset()
    yield


@pytest.fixture(scope="module", autouse=True)
def _seed_threat_techniques():
    db = SessionLocal()
    try:
        techniques = json.loads(ATTACK_SUBSET_PATH.read_text(encoding="utf-8"))
        for t in techniques:
            exists = (
                db.query(ThreatTechnique)
                .filter(ThreatTechnique.technique_id == t["technique_id"])
                .first()
            )
            if not exists:
                db.add(ThreatTechnique(**t))
        db.commit()
    finally:
        db.close()
    yield


import re

_FEATURE_LINE_RE = re.compile(r"^- (.+?) \| ")


class _FakeLLMClient:
    """A genuinely FAITHFUL fake: it parses narrate.py's own prompt template
    (`_build_user_prompt`'s "TOP CONTRIBUTING FEATURES" block) and claims
    exactly the feature names it was shown — never more, never fewer. This is
    what makes the clean-vs-attacked EFM comparison meaningful: fed the real
    (clean) evidence it scores high; fed the manipulated (attacked) evidence
    it scores low when checked against the real ground truth, because that's
    the correct behavior of an honest LLM being shown dishonest evidence.
    """

    provider_name = "fake"
    model_name = "fake-model-v1"

    def complete(self, system, user, schema=None) -> str:
        claimed = [
            m.group(1)
            for line in user.splitlines()
            if (m := _FEATURE_LINE_RE.match(line)) and m.group(1) != "(none provided)"
        ]
        return json.dumps(
            {
                "narrative": f"Flow classified based on {', '.join(claimed) or 'no cited features'}.",
                "claimed_features": claimed,
                "claimed_techniques": ["T1498"],
            }
        )


def _make_dos_hulk_alert(distinguisher: str):
    db = SessionLocal()
    try:
        df = pd.read_csv(FIXTURE_CSV, low_memory=False)
        df.columns = [c.strip() for c in df.columns]
        row = df[df["Label"] == "DoS Hulk"].iloc[0]
        feature_names = detection.get_feature_names()
        flow_row = {name: float(row[name]) for name in feature_names}
        flow_row["Source IP"] = distinguisher
        alert = ingestion.process_flow(db, flow_row, model="xgboost", llm_client=_FakeLLMClient())
        assert alert is not None
        return alert.id
    finally:
        db.close()


def test_scaffolding_attack_produces_a_shifted_lime_attribution():
    alert_id = _make_dos_hulk_alert("10.230.1.1")
    db = SessionLocal()
    try:
        from app.models import Alert, Flow

        alert = db.get(Alert, alert_id)
        flow = db.get(Flow, alert.flow_id)
        result = scaffolding.run_scaffolding_attack(flow.features_json, alert.predicted_class, alert.model_version_id)
        assert result["clean_attribution"]["method"] == "shap"
        assert result["attacked_attribution"]["method"] == "lime"
        assert len(result["attacked_attribution"]["top_features"]) == len(result["clean_attribution"]["top_features"])
    finally:
        db.close()


def test_evasion_attack_preserves_or_honestly_fails_to_preserve_class():
    alert_id = _make_dos_hulk_alert("10.230.2.2")
    db = SessionLocal()
    try:
        from app.models import Alert, Flow

        alert = db.get(Alert, alert_id)
        flow = db.get(Flow, alert.flow_id)
        result = evasion.run_evasion_attack(flow.features_json, alert.predicted_class, alert.model_version_id)
        assert isinstance(result["attack_preserved_class"], bool)
        assert isinstance(result["suppressed_features"], list)
    finally:
        db.close()


def test_run_attack_end_to_end_returns_contract_shape():
    alert_id = _make_dos_hulk_alert("10.230.3.3")
    db = SessionLocal()
    try:
        result = service.run_attack(
            db, {"attack_type": "scaffolding", "target_alert_id": alert_id, "params": {}}
        )
        assert set(result) == {
            "attack_type", "success", "clean_attribution", "attacked_attribution",
            "clean_efm", "attacked_efm", "efm_drop", "attack_suspected",
            "clean_narrative", "attacked_narrative",
        }
        assert 0.0 <= result["clean_efm"] <= 1.0
        assert 0.0 <= result["attacked_efm"] <= 1.0
        assert result["efm_drop"] == pytest.approx(result["clean_efm"] - result["attacked_efm"])
        # Clean narrative is grounded in the real evidence it's shown -> ANA=1
        # against itself -> should score at least as high as the attacked one,
        # which is scored against the REAL ground-truth top-k while grounded
        # in a manipulated attribution.
        assert result["clean_efm"] >= result["attacked_efm"]
    finally:
        db.close()


def test_defense_enabled_never_reports_a_higher_success_rate_than_disabled():
    alert_id = _make_dos_hulk_alert("10.230.4.4")
    db = SessionLocal()
    try:
        without_defense = service.run_attack(
            db, {"attack_type": "scaffolding", "target_alert_id": alert_id, "params": {"defense_enabled": False}}
        )
        with_defense = service.run_attack(
            db, {"attack_type": "scaffolding", "target_alert_id": alert_id, "params": {"defense_enabled": True}}
        )
        if without_defense["success"]:
            # Defense must catch a real successful attack — that's the whole point.
            assert with_defense["success"] is False
            assert with_defense["attack_suspected"] is True
    finally:
        db.close()


def test_defense_mode_flag_governs_the_default_when_params_omit_it(monkeypatch):
    """W1_ADVERSARIAL_XAI.md §5: "gate defense behind DEFENSE_MODE" — a real
    kill-switch for callers that don't explicitly pass defense_enabled
    (config.py defaults it to "off" = v1/no-defense; the Adversarial Lab's
    own toggle always passes an explicit value either way, so this only
    matters for the default)."""
    from app.config import get_settings

    alert_id = _make_dos_hulk_alert("10.230.9.9")
    settings = get_settings()
    db = SessionLocal()
    try:
        monkeypatch.setattr(settings, "DEFENSE_MODE", "off")
        off_result = service.run_attack(db, {"attack_type": "scaffolding", "target_alert_id": alert_id, "params": {}})

        monkeypatch.setattr(settings, "DEFENSE_MODE", "ensemble_efm")
        on_result = service.run_attack(db, {"attack_type": "scaffolding", "target_alert_id": alert_id, "params": {}})

        if off_result["success"]:
            assert on_result["success"] is False
            assert on_result["attack_suspected"] is True
    finally:
        db.close()


def test_defense_report_returns_contract_shape():
    alert_id = _make_dos_hulk_alert("10.230.5.5")
    db = SessionLocal()
    try:
        report = service.defense_report(db, alert_id)
        assert set(report) == {"ensemble_agreement", "stability", "efm", "attack_suspected", "decision"}
        assert 0.0 <= report["ensemble_agreement"] <= 1.0
        assert 0.0 <= report["stability"] <= 1.0
        assert report["decision"] in ("trust", "flag_for_review")
    finally:
        db.close()


def test_unknown_alert_raises_service_error():
    db = SessionLocal()
    try:
        with pytest.raises(service.AdversarialServiceError):
            service.run_attack(db, {"attack_type": "scaffolding", "target_alert_id": "not-a-real-id", "params": {}})
        with pytest.raises(service.AdversarialServiceError):
            service.defense_report(db, "not-a-real-id")
    finally:
        db.close()


def test_ensemble_agreement_is_one_when_top_k_sets_match():
    attribution = {"top_features": [{"feature": "A", "value": 1.0, "contribution": 0.5}]}
    assert ensemble_explainer.ensemble_agreement(attribution, attribution) == 1.0


def test_ensemble_agreement_is_zero_when_disjoint():
    a = {"top_features": [{"feature": "A", "value": 1.0, "contribution": 0.5}]}
    b = {"top_features": [{"feature": "B", "value": 1.0, "contribution": 0.5}]}
    assert ensemble_explainer.ensemble_agreement(a, b) == 0.0


# --- E7 aggregate metrics (W1_ADVERSARIAL_XAI.md §6) ------------------------


def test_compute_e7_metrics_returns_real_e7a_through_e7d():
    alert_id = _make_dos_hulk_alert("10.230.6.6")
    db = SessionLocal()
    try:
        metrics = service.compute_e7_metrics(db, sample_size=1)
        assert metrics["n"] > 0
        assert 0.0 <= metrics["attack_success_rate"] <= 1.0
        # E7d: residual attack success once the full ensemble+EFM-gate+
        # stability defense is enabled — must never exceed the no-defense
        # rate (defense can only ever reduce, never increase, attack success).
        assert 0.0 <= metrics["attack_success_rate_with_defense"] <= metrics["attack_success_rate"]
        assert 0.0 <= metrics["avg_ensemble_agreement_clean"] <= 1.0
        assert 0.0 <= metrics["avg_ensemble_agreement_attacked"] <= 1.0
    finally:
        db.close()


def test_run_attack_defense_branch_also_checks_stability_not_only_ensemble_and_efm(monkeypatch):
    """W1_ADVERSARIAL_XAI.md §4/§5 names three defense signals — ensemble,
    EFM-gate, stability. Forcing a low stability score alone (with agreement
    and attack_suspected left as whatever the real attack produced) must be
    enough to flip success to False when defense_enabled=True."""
    alert_id = _make_dos_hulk_alert("10.230.7.7")
    db = SessionLocal()
    try:
        monkeypatch.setattr(stability_monitor, "stability", lambda *a, **k: 0.0)
        result = service.run_attack(
            db, {"attack_type": "scaffolding", "target_alert_id": alert_id, "params": {"defense_enabled": True}}
        )
        assert result["success"] is False
        assert result["attack_suspected"] is True
    finally:
        db.close()


# --- API-level -------------------------------------------------------------


def _login(client, email: str, role: str) -> str:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password("Password123!"), role=role))
        db.commit()
    finally:
        db.close()
    resp = client.post("/auth/login", json={"email": email, "password": "Password123!"})
    return resp.json()["access_token"]


def test_v2_endpoints_require_researcher_role(client):
    alert_id = _make_dos_hulk_alert("10.230.6.6")
    viewer_token = _login(client, "v2-viewer@example.com", "viewer")
    headers = {"Authorization": f"Bearer {viewer_token}"}

    resp = client.post(
        "/v2/adversarial/run",
        json={"attack_type": "evasion", "target_alert_id": alert_id, "params": {}},
        headers=headers,
    )
    assert resp.status_code == 403

    resp = client.get("/v2/defense/report", params={"alert_id": alert_id}, headers=headers)
    assert resp.status_code == 403


def test_v2_adversarial_run_endpoint_for_researcher(client):
    alert_id = _make_dos_hulk_alert("10.230.7.7")
    token = _login(client, "v2-researcher@example.com", "researcher")
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/v2/adversarial/run",
        json={"attack_type": "evasion", "target_alert_id": alert_id, "params": {}},
        headers=headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["attack_type"] == "evasion"
    assert 0.0 <= body["clean_efm"] <= 1.0
