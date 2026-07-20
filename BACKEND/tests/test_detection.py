from pathlib import Path

import pandas as pd
import pytest

import train as train_module
from app.services import detection

FIXTURE_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module", autouse=True)
def _train_once():
    train_module.main(FIXTURE_DIR)
    detection._registry.reset()
    yield


def _sample_flow() -> dict:
    df = pd.read_csv(FIXTURE_DIR / "synthetic_cicids_sample.csv", low_memory=False)
    df.columns = [c.strip() for c in df.columns]
    return df.iloc[0].to_dict()


def test_predict_returns_contract_shape():
    result = detection.predict(_sample_flow(), model="xgboost")
    assert set(result.keys()) == {
        "predicted_class",
        "confidence",
        "proba",
        "model",
        "model_version_id",
    }
    assert result["model"] == "xgboost"
    assert isinstance(result["predicted_class"], str)
    assert 0.0 <= result["confidence"] <= 1.0
    assert abs(sum(result["proba"].values()) - 1.0) < 1e-6
    assert result["model_version_id"]


def test_predict_mlp_model_shape():
    result = detection.predict(_sample_flow(), model="mlp")
    assert result["model"] == "mlp"
    assert abs(sum(result["proba"].values()) - 1.0) < 1e-3
    assert result["model_version_id"]


def test_predict_rejects_unknown_model():
    with pytest.raises(ValueError):
        detection.predict(_sample_flow(), model="not-a-model")


def test_artifacts_not_ready_reported_clearly(tmp_path, monkeypatch):
    monkeypatch.setattr(detection, "ARTIFACTS_DIR", tmp_path)
    detection._registry.reset()
    with pytest.raises(detection.ArtifactsNotReady):
        detection.predict({"x": 1.0})
