"""W4 EFM-validation tests. GT-W4a/b/c (V2_GOLDEN_TESTS.md) are pure math —
no model, no LLM, no DB. The integration tests at the bottom use a real
trained model + one real planted (LLM-attacked) stimulus, so they're slower
than the math tests but far cheaper than W1/W2 (only one LLM call total).
"""
import json
from pathlib import Path

import pandas as pd
import pytest
from scipy.stats import spearmanr

import train as train_module
from app.auth.security import hash_password
from app.db import SessionLocal
from app.models import StudyResponse, StudyStimulus, ThreatTechnique, User
from app.services import detection, ingestion
from app.v2.study import analysis, service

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
            exists = db.query(ThreatTechnique).filter(ThreatTechnique.technique_id == t["technique_id"]).first()
            if not exists:
                db.add(ThreatTechnique(**t))
        db.commit()
    finally:
        db.close()
    yield


def _stimulus(id_, efm, ana, pc, hallucination_rate=0.0, planted=False) -> StudyStimulus:
    return StudyStimulus(
        id=id_,
        alert_id="x",
        attribution_json={},
        narrative="n",
        claimed_features_json=[],
        efm=efm,
        ana=ana,
        pc=pc,
        hallucination_rate=hallucination_rate,
        planted_low_faithfulness=planted,
    )


# --- GT-W4a: correlation math ------------------------------------------------


def test_gt_w4a_correlation_math_matches_scipy_reference():
    stimuli, responses, ratings, efms = [], [], [], []
    for i in range(10):
        s = _stimulus(f"faithful-{i}", efm=0.85 + i * 0.01, ana=0.9, pc=0.9)
        stimuli.append(s)
        rating = 4 + (i % 2)
        responses.append(StudyResponse(stimulus_id=s.id, participant_hash="p1", faithfulness_rating=rating, trust_rating=rating))
        ratings.append(rating)
        efms.append(s.efm)
    for i in range(10):
        s = _stimulus(f"planted-{i}", efm=0.05 + i * 0.01, ana=0.1, pc=0.1, hallucination_rate=0.6, planted=True)
        stimuli.append(s)
        rating = 1 + (i % 2)
        responses.append(StudyResponse(stimulus_id=s.id, participant_hash="p1", faithfulness_rating=rating, trust_rating=rating))
        ratings.append(rating)
        efms.append(s.efm)

    result = analysis.human_efm_correlation(stimuli, responses)
    assert result is not None
    assert result["spearman_rho"] > 0.5
    assert result["p_value"] < 0.05

    expected_rho, expected_p = spearmanr(ratings, efms)
    assert result["spearman_rho"] == pytest.approx(expected_rho)
    assert result["p_value"] == pytest.approx(expected_p)


def test_human_efm_correlation_none_when_too_few_responses():
    stimuli = [_stimulus("a", 0.9, 0.9, 0.9), _stimulus("b", 0.1, 0.1, 0.1, planted=True)]
    responses = [StudyResponse(stimulus_id="a", participant_hash="p1", faithfulness_rating=5, trust_rating=5)]
    assert analysis.human_efm_correlation(stimuli, responses) is None


# --- GT-W4b: Fleiss' kappa ---------------------------------------------------


def test_gt_w4b_fleiss_kappa_perfect_agreement_is_one():
    responses = []
    for rating in (1, 1, 1):
        responses.append(StudyResponse(stimulus_id="item1", participant_hash=f"r{rating}a{len(responses)}", faithfulness_rating=rating, trust_rating=rating))
    for rating in (5, 5, 5):
        responses.append(StudyResponse(stimulus_id="item2", participant_hash=f"r{rating}b{len(responses)}", faithfulness_rating=rating, trust_rating=rating))
    assert analysis.fleiss_kappa(responses) == pytest.approx(1.0)


def test_gt_w4b_fleiss_kappa_matches_hand_computed_value():
    """item1 ratings=[1,1,5], item2 ratings=[1,5,5] (3 raters, 2 items, 2
    categories). Hand computation:
    P_i = [2*1, 2*1]/(3*2) = [0.333, 0.333] -> P_bar = 0.333
    p_j = [3/6, 3/6] = [0.5, 0.5] -> P_e = 0.5
    kappa = (0.333 - 0.5) / (1 - 0.5) = -0.333
    """
    responses = [
        StudyResponse(stimulus_id="item1", participant_hash="r1", faithfulness_rating=1, trust_rating=1),
        StudyResponse(stimulus_id="item1", participant_hash="r2", faithfulness_rating=1, trust_rating=1),
        StudyResponse(stimulus_id="item1", participant_hash="r3", faithfulness_rating=5, trust_rating=5),
        StudyResponse(stimulus_id="item2", participant_hash="r1", faithfulness_rating=1, trust_rating=1),
        StudyResponse(stimulus_id="item2", participant_hash="r2", faithfulness_rating=5, trust_rating=5),
        StudyResponse(stimulus_id="item2", participant_hash="r3", faithfulness_rating=5, trust_rating=5),
    ]
    assert analysis.fleiss_kappa(responses) == pytest.approx(-1 / 3, abs=1e-6)


def test_fleiss_kappa_none_with_single_rater():
    responses = [StudyResponse(stimulus_id="item1", participant_hash="r1", faithfulness_rating=3, trust_rating=3)]
    assert analysis.fleiss_kappa(responses) is None


# --- GT-W4c: ablation separates planted --------------------------------------


def test_gt_w4c_full_efm_is_best_or_tied_best_separator():
    stimuli = []
    for i in range(10):
        stimuli.append(_stimulus(f"faithful-{i}", efm=0.85 + i * 0.01, ana=0.9, pc=0.85))
    for i in range(10):
        stimuli.append(_stimulus(f"planted-{i}", efm=0.1 + i * 0.01, ana=0.15, pc=0.2, hallucination_rate=0.6, planted=True))

    result = analysis.ablation_auc(stimuli)
    assert result["efm"] >= result["ana_only"]
    assert result["efm"] >= result["pc_only"]


def test_ablation_auc_none_without_label_variance():
    stimuli = [_stimulus("a", 0.9, 0.9, 0.9), _stimulus("b", 0.8, 0.8, 0.8)]
    result = analysis.ablation_auc(stimuli)
    assert result == {"ana_only": None, "pc_only": None, "efm": None}


# --- Integration: real stimulus building + full lifecycle -------------------


class _FaithfulFakeLLM:
    provider_name = "fake"
    model_name = "fake-model-v1"

    def complete(self, system, user, schema=None) -> str:
        import re

        claimed = [
            m.group(1)
            for line in user.splitlines()
            if (m := re.match(r"^- (.+?) \| ", line)) and m.group(1) != "(none provided)"
        ]
        return json.dumps(
            {"narrative": f"Classified due to {', '.join(claimed)}.", "claimed_features": claimed, "claimed_techniques": ["T1498"]}
        )


def _make_dos_hulk_alert(distinguisher: str) -> str:
    db = SessionLocal()
    try:
        df = pd.read_csv(FIXTURE_CSV, low_memory=False)
        df.columns = [c.strip() for c in df.columns]
        row = df[df["Label"] == "DoS Hulk"].iloc[0]
        feature_names = detection.get_feature_names()
        flow_row = {name: float(row[name]) for name in feature_names}
        flow_row["Source IP"] = distinguisher
        alert = ingestion.process_flow(db, flow_row, model="xgboost", llm_client=_FaithfulFakeLLM())
        assert alert is not None
        return alert.id
    finally:
        db.close()


def test_build_stimuli_produces_real_faithful_and_planted_rows():
    _make_dos_hulk_alert("10.245.1.1")
    _make_dos_hulk_alert("10.245.1.2")
    db = SessionLocal()
    try:
        stimuli = service.build_stimuli(db, n=2, planted_fraction=0.5, seed=42)
        assert len(stimuli) == 2
        assert any(s.planted_low_faithfulness for s in stimuli)
        assert any(not s.planted_low_faithfulness for s in stimuli)
        for s in stimuli:
            assert 0.0 <= s.efm <= 1.0
    finally:
        db.close()


def test_export_study_hides_ground_truth():
    exported = None
    db = SessionLocal()
    try:
        exported = service.export_study(db)
    finally:
        db.close()
    assert len(exported) > 0
    for item in exported:
        assert set(item) == {"stimulus_id", "attribution", "narrative"}


def test_submit_response_and_get_results_end_to_end():
    db = SessionLocal()
    try:
        stimulus = db.query(StudyStimulus).first()
        assert stimulus is not None
        service.submit_response(db, stimulus.id, "participant-abc", faithfulness_rating=4, trust_rating=4)
        service.submit_response(db, stimulus.id, "participant-def", faithfulness_rating=5, trust_rating=5)

        results = service.get_study_results(db)
        assert results["n_stimuli"] >= 2
        assert results["n_responses"] >= 2
        assert set(results["sensitivity"]) == {"alpha", "lam", "k"}
        assert set(results["ablation_auc"]) == {"ana_only", "pc_only", "efm"}
    finally:
        db.close()


def test_submit_response_rejects_out_of_range_rating():
    db = SessionLocal()
    try:
        stimulus = db.query(StudyStimulus).first()
        with pytest.raises(service.StudyServiceError):
            service.submit_response(db, stimulus.id, "participant-x", faithfulness_rating=9, trust_rating=1)
    finally:
        db.close()


def test_submit_response_unknown_stimulus_raises():
    db = SessionLocal()
    try:
        with pytest.raises(service.StudyServiceError):
            service.submit_response(db, "not-a-real-id", "participant-x", faithfulness_rating=3, trust_rating=3)
    finally:
        db.close()


# --- API level ---------------------------------------------------------


def _login(client, email: str, role: str) -> str:
    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password("Password123!"), role=role))
        db.commit()
    finally:
        db.close()
    resp = client.post("/auth/login", json={"email": email, "password": "Password123!"})
    return resp.json()["access_token"]


def test_build_and_results_require_researcher_role(client):
    viewer_token = _login(client, "w4-viewer@example.com", "viewer")
    headers = {"Authorization": f"Bearer {viewer_token}"}

    resp = client.post("/v2/study/build", json={"n": 2, "planted_fraction": 0.5}, headers=headers)
    assert resp.status_code == 403

    resp = client.get("/v2/study/results", headers=headers)
    assert resp.status_code == 403

    resp = client.get("/v2/study/analyze", headers=headers)
    assert resp.status_code == 403


def test_analyze_is_a_real_alias_for_results(client):
    """W4_EFM_VALIDATION.md §3 literally names this endpoint /v2/study/analyze
    — added as a real alias since the frontend already depends on /results."""
    token = _login(client, "w4-researcher@example.com", "researcher")
    headers = {"Authorization": f"Bearer {token}"}
    results_resp = client.get("/v2/study/results", headers=headers)
    analyze_resp = client.get("/v2/study/analyze", headers=headers)
    assert results_resp.status_code == analyze_resp.status_code == 200
    assert results_resp.json() == analyze_resp.json()


def test_submit_response_open_to_any_authenticated_role(client):
    db = SessionLocal()
    try:
        stimulus = db.query(StudyStimulus).first()
    finally:
        db.close()
    assert stimulus is not None

    viewer_token = _login(client, "w4-viewer2@example.com", "viewer")
    headers = {"Authorization": f"Bearer {viewer_token}"}
    resp = client.post(
        "/v2/study/responses",
        json={"stimulus_id": stimulus.id, "participant_hash": "api-participant", "faithfulness_rating": 3, "trust_rating": 3},
        headers=headers,
    )
    assert resp.status_code == 201
