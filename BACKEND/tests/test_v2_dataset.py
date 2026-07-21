"""W6 cross-dataset tests, following V2_GOLDEN_TESTS.md GT-W6a-c.

Only CICIDS2017 is real data in this environment (UNSW-NB15, CIC-IoT-2023,
ADFA-LD were never provided — see the W6 conversation: the user explicitly
chose "build the infra, mark unavailable" rather than have anything
fabricated). These tests therefore verify: (1) the registry's file-existence
checks are honest and correct, (2) each loader's error path is real, and
(3) the ADFA feature-building LOGIC itself (a pure function, no file I/O)
with a small synthetic corpus — testing code, not fabricating a benchmark
result. GT-W6b (full pipeline on a real UNSW alert) is skipped with a clear
reason since it requires data this environment doesn't have.
"""
import pytest

from app.v2.data import registry, service
from app.v2.data.loaders import adfa, cic_iot, unsw

# --- GT-W6a: registry + loader honesty ---------------------------------


def test_cicids_is_available_for_real():
    assert registry.is_available("cicids") is True


def test_unsw_cic_iot_adfa_are_honestly_unavailable():
    assert registry.is_available("unsw") is False
    assert registry.is_available("cic_iot") is False
    assert registry.is_available("adfa") is False


def test_status_lists_all_four_datasets_with_real_flags():
    rows = registry.status()
    by_key = {r["dataset"]: r for r in rows}
    assert set(by_key) == {"cicids", "unsw", "cic_iot", "adfa"}
    assert by_key["cicids"]["available"] is True
    assert by_key["unsw"]["available"] is False
    assert by_key["cic_iot"]["available"] is False
    assert by_key["adfa"]["available"] is False
    for row in rows:
        assert row["expected_path"]  # every row documents where to put real data


def test_unsw_loader_raises_when_files_absent():
    with pytest.raises(unsw.DatasetNotAvailableError):
        unsw.load_and_clean()


def test_cic_iot_loader_raises_when_files_absent():
    with pytest.raises(cic_iot.DatasetNotAvailableError):
        cic_iot.load_and_clean()


def test_adfa_loader_raises_when_files_absent():
    with pytest.raises(adfa.DatasetNotAvailableError):
        adfa.load_raw_traces()


def test_unknown_dataset_key_raises():
    with pytest.raises(ValueError):
        registry.is_available("not-a-real-dataset")


# --- ADFA feature-building logic: pure function, synthetic corpus for code
# correctness only (never presented as a real ADFA-LD result) -------------


def test_adfa_build_features_reproduces_tfidf_bigram_chi2_pipeline():
    # Small synthetic system-call-id sequences — enough vocabulary variance
    # for chi2 to have something real to select between, not a claim about
    # real ADFA-LD content.
    sequences = [
        "6 6 63 168 6 78 6",
        "6 6 63 168 6 78 6",
        "1 2 3 4 5 6 7 8 9",
        "1 2 3 4 5 6 7 8 9",
        "42 17 99 3 3 3 3 3",
        "42 17 99 3 3 3 3 3",
    ]
    labels = [0, 0, 0, 0, 1, 1]

    x, y, feature_names = adfa.build_features(sequences, labels, k=5)
    assert x.shape[0] == len(sequences)
    assert x.shape[1] == len(feature_names)
    assert len(feature_names) <= 5
    assert y == labels


def test_adfa_build_features_caps_at_150_by_default():
    sequences = [f"{i} {i+1} {i+2}" for i in range(20)]
    labels = [i % 2 for i in range(20)]
    _, _, feature_names = adfa.build_features(sequences, labels)
    assert len(feature_names) <= adfa.N_CHI2_FEATURES


# --- GT-W6b: full pipeline on a real UNSW alert — requires real data ------


def test_gt_w6b_pipeline_dataset_agnostic_on_unsw():
    if not registry.is_available("unsw"):
        pytest.skip("UNSW-NB15 not available locally — see W6 conversation: build real infra, "
                    "mark unavailable, rather than fabricate a substitute dataset.")
    # If real UNSW data is ever provided, this is where a real trained model +
    # a real ingested alert would be run through detection->explain->xpe->
    # narrate->EFM and checked against GT-1..GT-3's shapes (unchanged).
    raise NotImplementedError("Implement once real UNSW-NB15 data is available.")


# --- GT-W6c: baseline comparison honestly reports what's missing ---------


def test_gt_w6c_baseline_comparison_reports_missing_data_honestly():
    result = service.baseline_comparison()
    assert result["dataset"] == "adfa"
    assert result["available"] is False
    assert result["sentinelx"] is None
    assert result["gaspar_2024"] is None
    assert len(result["sentinelx_adds"]) == 3
    assert "not loaded locally" in result["note"] or "not loaded" in result["note"]
    assert "Gaspar 2024" in result["note"]


def test_gaspar_reference_file_does_not_exist_in_this_repo():
    """Documents the actual current state: no citation/reference numbers for
    Gaspar 2024 exist anywhere in this repo — the baseline column must stay
    None until a real reference file is supplied."""
    assert not service.GASPAR_REFERENCE_PATH.exists()


# --- API level ---------------------------------------------------------


def _login(client, email: str, role: str) -> str:
    from app.auth.security import hash_password
    from app.db import SessionLocal
    from app.models import User

    db = SessionLocal()
    try:
        db.add(User(email=email, password_hash=hash_password("Password123!"), role=role))
        db.commit()
    finally:
        db.close()
    resp = client.post("/auth/login", json={"email": email, "password": "Password123!"})
    return resp.json()["access_token"]


def test_dataset_status_endpoint(client):
    token = _login(client, "w6-viewer@example.com", "viewer")
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.get("/v2/datasets/status", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 4
    assert any(row["dataset"] == "cicids" and row["available"] for row in body)


def test_baseline_comparison_endpoint(client):
    token = _login(client, "w6-viewer2@example.com", "viewer")
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.get("/v2/datasets/baseline-comparison", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is False
    assert body["sentinelx"] is None
    assert body["gaspar_2024"] is None


def test_experiments_metrics_dataset_param_503s_for_unavailable_dataset(client):
    token = _login(client, "w6-researcher@example.com", "researcher")
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.get("/experiments/metrics", params={"exp": "E1", "dataset": "unsw"}, headers=headers)
    assert resp.status_code == 503


def test_experiments_metrics_default_dataset_is_unchanged_cicids_behavior(client):
    token = _login(client, "w6-researcher2@example.com", "researcher")
    headers = {"Authorization": f"Bearer {token}"}
    # Omitting `dataset` entirely must behave exactly as it always has.
    resp_default = client.get("/experiments/metrics", params={"exp": "E4"}, headers=headers)
    resp_explicit = client.get("/experiments/metrics", params={"exp": "E4", "dataset": "cicids"}, headers=headers)
    assert resp_default.status_code == resp_explicit.status_code == 200
    assert resp_default.json() == resp_explicit.json()


# --- E12a: real per-dataset training (train.py --dataset) ------------------
# These prove the harness is genuinely real code, using a small synthetic
# UNSW-shaped fixture — never a claim about real UNSW-NB15 benchmark numbers,
# same honesty stance as the ADFA feature-building tests above.


def _write_synthetic_unsw_fixture(root) -> None:
    import pandas as pd

    unsw_dir = root / "UNSW"
    unsw_dir.mkdir(parents=True)
    rng_rows = []
    for i in range(60):
        label = i % 2  # balanced NORMAL(0)/ATTACK(1)
        rng_rows.append(
            {
                "id": i,
                "dur": 0.1 + (i % 5) * 0.2 + label * 0.5,
                "proto": ["tcp", "udp", "icmp"][i % 3],
                "service": ["http", "dns", "-"][i % 3],
                "state": ["FIN", "CON", "INT"][i % 3],
                "sbytes": 100 + i * 10 + label * 500,
                "dbytes": 50 + i * 5,
                "label": label,
                "attack_cat": "Normal" if label == 0 else "Exploits",
            }
        )
    df = pd.DataFrame(rng_rows)
    # Real UNSW-NB15 release ships a train/test split; split our synthetic
    # rows the same way rather than duplicating one file into both.
    df.iloc[:40].to_csv(unsw_dir / "UNSW_NB15_training-set.csv", index=False)
    df.iloc[40:].to_csv(unsw_dir / "UNSW_NB15_testing-set.csv", index=False)


def test_train_generic_v2_dataset_produces_real_metrics_and_model_version_row(tmp_path, monkeypatch):
    import train
    from app.db import SessionLocal
    from app.models import ModelVersion

    _write_synthetic_unsw_fixture(tmp_path)
    monkeypatch.setattr(unsw, "DATASETS_ROOT", tmp_path)
    monkeypatch.setattr(unsw, "is_available", lambda name: True)
    monkeypatch.setattr(train, "ARTIFACTS_DIR", tmp_path / "artifacts")

    metrics_payload = train.train_generic_v2_dataset("unsw")

    assert metrics_payload["dataset"] == "unsw"
    assert set(metrics_payload["classes"]) == {"NORMAL", "ATTACK"}
    assert "per_class" in metrics_payload["xgboost"]

    metrics_file = tmp_path / "artifacts" / "unsw" / "metrics.json"
    assert metrics_file.exists()

    db = SessionLocal()
    try:
        row = db.query(ModelVersion).filter(ModelVersion.dataset == "unsw").order_by(ModelVersion.trained_at.desc()).first()
        assert row is not None
        assert row.kind == "xgboost"
        assert row.metrics_json is not None
    finally:
        db.close()


def test_experiments_metrics_serves_real_metrics_once_a_dataset_is_trained(tmp_path, monkeypatch, client):
    import train
    from app.routers import experiments as experiments_router

    _write_synthetic_unsw_fixture(tmp_path)
    monkeypatch.setattr(unsw, "DATASETS_ROOT", tmp_path)
    monkeypatch.setattr(unsw, "is_available", lambda name: True)
    monkeypatch.setattr(train, "ARTIFACTS_DIR", tmp_path / "artifacts")
    monkeypatch.setattr(experiments_router, "ARTIFACTS_DIR", tmp_path / "artifacts")

    train.train_generic_v2_dataset("unsw")

    token = _login(client, "w6-researcher3@example.com", "researcher")
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.get("/experiments/metrics", params={"exp": "E1", "dataset": "unsw"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["dataset"] == "unsw"


def test_experiments_metrics_e2_is_honestly_not_dataset_parameterizable(client):
    token = _login(client, "w6-researcher4@example.com", "researcher")
    headers = {"Authorization": f"Bearer {token}"}
    resp = client.get("/experiments/metrics", params={"exp": "E2", "dataset": "unsw"}, headers=headers)
    assert resp.status_code == 501
