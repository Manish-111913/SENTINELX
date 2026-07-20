import numpy as np
import pandas as pd

from app.services import preprocess


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Flow ID": ["a", "b", "c"],
            "Source IP": ["10.0.0.1", "10.0.0.2", "10.0.0.3"],
            " Flow Duration": [100.0, 200.0, np.inf],
            "Flow Bytes/s": [10.0, np.nan, 30.0],
            " Label": ["BENIGN", "DoS Hulk", "SSH-Patator"],
        }
    )


def test_clean_dataframe_strips_column_whitespace():
    cleaned = preprocess.clean_dataframe(_sample_df())
    assert "Flow Duration" in cleaned.columns
    assert " Flow Duration" not in cleaned.columns


def test_clean_dataframe_drops_identifier_columns():
    cleaned = preprocess.clean_dataframe(_sample_df())
    assert "Flow ID" not in cleaned.columns
    assert "Source IP" not in cleaned.columns


def test_clean_dataframe_drops_inf_and_nan_rows():
    cleaned = preprocess.clean_dataframe(_sample_df())
    # row b has NaN Flow Bytes/s, row c has inf Flow Duration -> both dropped
    assert len(cleaned) == 1
    assert cleaned.iloc[0]["label"] == "BENIGN"


def test_clean_dataframe_normalizes_labels():
    df = pd.DataFrame(
        {
            " Flow Duration": [1.0, 2.0],
            "Flow Bytes/s": [1.0, 2.0],
            " Label": ["DoS  Hulk", "ssh-patator"],
        }
    )
    cleaned = preprocess.clean_dataframe(df)
    assert set(cleaned["label"]) == {"DoS-Hulk", "SSH-Patator"}


def test_clean_dataframe_drops_out_of_scope_labels():
    df = pd.DataFrame(
        {
            " Flow Duration": [1.0, 2.0],
            "Flow Bytes/s": [1.0, 2.0],
            " Label": ["BENIGN", "Heartbleed"],
        }
    )
    cleaned = preprocess.clean_dataframe(df)
    assert len(cleaned) == 1
    assert cleaned.iloc[0]["label"] == "BENIGN"


def test_clean_dataframe_is_deterministic():
    df = _sample_df()
    first = preprocess.clean_dataframe(df)
    second = preprocess.clean_dataframe(df)
    pd.testing.assert_frame_equal(first, second)


def test_vector_from_flow_orders_by_feature_names_and_handles_missing():
    flow = {"b": 2.0, "a": 1.0}
    vector = preprocess.vector_from_flow(flow, ["a", "b", "c"])
    assert vector.tolist() == [1.0, 2.0, 0.0]


def test_vector_from_flow_sanitizes_non_finite_values():
    flow = {"a": float("inf"), "b": float("nan"), "c": "not-a-number"}
    vector = preprocess.vector_from_flow(flow, ["a", "b", "c"])
    assert vector.tolist() == [0.0, 0.0, 0.0]
