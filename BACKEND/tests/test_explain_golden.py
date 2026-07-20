"""Golden tests for L1 attribution + perturbation (AI_GOLDEN_TESTS.md GT-1,
GT-2). Run against a real trained model — GT-1's exact numbers in the doc are
illustrative (a real SHAP value can never coincidentally match a worked
example), so per the doc's own "Assertions:" lines these check shape/ordering/
validity (GT-1) and the flip-flag invariant (GT-2), not literal numbers. See
tests/test_efm_golden.py for GT-3, whose worked numbers ARE exactly reproduced
(pure math, no trained model involved).
"""
from pathlib import Path

import pandas as pd
import pytest

import train as train_module
from app.services import detection, explain

FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURE_CSV = FIXTURE_DIR / "synthetic_cicids_sample.csv"


@pytest.fixture(scope="module", autouse=True)
def _train_once():
    train_module.main(FIXTURE_DIR)
    detection._registry.reset()
    yield


def _dos_hulk_flow() -> dict:
    df = pd.read_csv(FIXTURE_CSV, low_memory=False)
    df.columns = [c.strip() for c in df.columns]
    row = df[df["Label"] == "DoS Hulk"].iloc[0]
    feature_names = detection.get_feature_names()
    return {name: float(row[name]) for name in feature_names}


def test_gt1_attribution_shape():
    """GT-1: k items, sorted by |contribution| desc, every feature a real
    feature name. (`base_value`/`predicted_class`/`method` are also part of
    the AI_CONTRACTS.md §3 shape, checked here too.)"""
    flow = _dos_hulk_flow()
    detection_result = detection.predict(flow, model="xgboost")
    k = 3
    attribution = explain.attribute_shap(
        flow, detection_result["predicted_class"], detection_result["model_version_id"], k=k
    )

    assert attribution["method"] == "shap"
    assert isinstance(attribution["base_value"], float)
    assert attribution["predicted_class"] == detection_result["predicted_class"]

    top_features = attribution["top_features"]
    assert len(top_features) == k

    contributions = [abs(f["contribution"]) for f in top_features]
    assert contributions == sorted(contributions, reverse=True)

    feature_names = set(detection.get_feature_names())
    for f in top_features:
        assert f["feature"] in feature_names
        assert isinstance(f["value"], float)
        assert isinstance(f["contribution"], float)


def test_gt2_perturbation_flip_flag_matches_class_change():
    """GT-2: `changed` must equal exactly (original.class != perturbed.class),
    and the shape must carry both before/after states plus confidence_drop."""
    flow = _dos_hulk_flow()
    detection_result = detection.predict(flow, model="xgboost")
    attribution = explain.attribute_shap(
        flow, detection_result["predicted_class"], detection_result["model_version_id"], k=3
    )
    top_features = [f["feature"] for f in attribution["top_features"]]

    result = explain.perturb(flow, top_features, mode="remove")

    assert result["original"]["predicted_class"] == detection_result["predicted_class"]
    assert result["original"]["confidence"] == pytest.approx(detection_result["confidence"])
    assert result["features_perturbed"] == top_features
    assert result["changed"] == (
        result["original"]["predicted_class"] != result["perturbed"]["predicted_class"]
    )
    assert result["confidence_drop"] == pytest.approx(
        result["original"]["confidence"] - result["perturbed"]["confidence"]
    )
