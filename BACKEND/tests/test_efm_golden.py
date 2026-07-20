"""Golden tests for EFM (AI_GOLDEN_TESTS.md GT-3, GT-3b) — the guardian test
for the whole platform's novelty. Pure math against efm.compute(); the
perturb_fn is faked with exactly GT-3's stated result so these never depend
on a real trained model.
"""
import pytest

from app.services import efm


def _attribution() -> dict:
    return {
        "top_features": [
            {"feature": "Flow Bytes/s", "value": 918273.0, "contribution": 0.31},
            {"feature": "Fwd Packet Length Std", "value": 412.0, "contribution": 0.22},
            {"feature": "SYN Flag Count", "value": 1.0, "contribution": 0.15},
        ]
    }


def test_gt3_worked_example_reproduces_efm_0_583():
    provided_features = ["Flow Bytes/s", "Fwd Packet Length Std", "SYN Flag Count"]
    narrative_result = {
        # "Packet Rate" is NOT in provided_features -> a hallucination (GT-3).
        "claimed_features": ["Flow Bytes/s", "Fwd Packet Length Std", "Packet Rate"],
    }

    def perturb_fn(features: list[str]) -> dict:
        assert set(features) == {"Flow Bytes/s", "Fwd Packet Length Std"}
        return {"changed": True, "confidence_drop": 0.33}

    result = efm.compute(
        narrative_result, _attribution(), provided_features, perturb_fn, alpha=0.5, lam=0.5, k=3
    )

    assert result["ana"] == pytest.approx(0.667, abs=0.001)
    assert result["ana_penalized"] == pytest.approx(0.500, abs=0.001)
    assert result["hallucination_rate"] == pytest.approx(0.333, abs=0.001)
    assert result["pc"] == pytest.approx(0.667, abs=0.001)
    assert result["efm"] == pytest.approx(0.583, abs=0.001)
    assert result["flagged"] is True  # 0.583 < default EFM_THRESHOLD 0.6


def test_gt3b_faithful_narrative_yields_efm_1_0():
    provided_features = ["Flow Bytes/s", "Fwd Packet Length Std", "SYN Flag Count"]
    narrative_result = {"claimed_features": list(provided_features)}

    def perturb_fn(features: list[str]) -> dict:
        assert set(features) == set(provided_features)
        return {"changed": True, "confidence_drop": 0.5}

    result = efm.compute(
        narrative_result, _attribution(), provided_features, perturb_fn, alpha=0.5, lam=0.5, k=3
    )

    assert result["ana"] == 1.0
    assert result["hallucination_rate"] == 0.0
    assert result["ana_penalized"] == 1.0
    assert result["pc"] == 1.0
    assert result["efm"] == 1.0
    assert result["flagged"] is False


def test_pc_zero_when_perturbation_does_not_move_the_model():
    attribution = {"top_features": [{"feature": "A", "value": 1.0, "contribution": 0.5}]}

    def perturb_fn(features: list[str]) -> dict:
        return {"changed": False, "confidence_drop": 0.01}

    result = efm.compute({"claimed_features": ["A"]}, attribution, ["A"], perturb_fn, k=1)
    assert result["ana"] == 1.0
    assert result["pc"] == 0.0
    assert result["efm"] == pytest.approx(0.5)  # 0.5*1.0 + 0.5*0.0


def test_fully_hallucinated_claim_never_perturbs_and_scores_zero():
    attribution = {"top_features": [{"feature": "A", "value": 1.0, "contribution": 0.5}]}

    def perturb_fn(features: list[str]) -> dict:
        raise AssertionError("perturb_fn must not be called with no valid claimed features")

    result = efm.compute({"claimed_features": ["NotReal"]}, attribution, ["A"], perturb_fn, k=1)
    assert result["ana"] == 0.0
    assert result["hallucination_rate"] == 1.0
    assert result["pc"] == 0.0
    assert result["efm"] == 0.0
    assert result["flagged"] is True


def test_confidence_drop_alone_can_count_as_load_bearing():
    attribution = {"top_features": [{"feature": "A", "value": 1.0, "contribution": 0.5}]}

    def perturb_fn(features: list[str]) -> dict:
        return {"changed": False, "confidence_drop": 0.9}  # big drop, no class flip

    result = efm.compute({"claimed_features": ["A"]}, attribution, ["A"], perturb_fn, k=1)
    assert result["pc"] == 1.0
