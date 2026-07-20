"""Generates tests/fixtures/synthetic_cicids_sample.csv.

THIS IS NOT CICIDS2017. It is a small, synthetic, CICIDS2017-SHAPED csv used
only to exercise the detection pipeline's MECHANICS (train.py, preprocess.py,
detection.py, ingestion replay, /alerts, /experiments) before the real,
registration-gated CICIDS2017 dataset (AI_ENV_SETUP.md §6) is downloaded.

Any metrics produced by training on this file are meaningless as research
results and must never be reported as real E1 numbers — only the real
CICIDS2017 dataset produces those. Re-run train.py against the real dataset
once it's downloaded; nothing else about the pipeline changes.

Run: python tests/fixtures/generate_synthetic_fixture.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 123
OUT_PATH = Path(__file__).parent / "synthetic_cicids_sample.csv"


def _rows(label: str, n: int, rng: np.random.Generator) -> pd.DataFrame:
    if label == "BENIGN":
        dst_port = rng.integers(1, 65535, n)
        duration = rng.uniform(1000, 50000, n)
        fwd_pkts = rng.integers(5, 30, n)
        bwd_pkts = rng.integers(5, 30, n)
        flow_bytes = rng.uniform(500, 5000, n)
        flow_pkts = rng.uniform(5, 50, n)
        syn = np.zeros(n)
        ack = rng.integers(1, 5, n)
        psh = rng.integers(0, 3, n)
        init_win_fwd = rng.uniform(2000, 8000, n)
        init_win_bwd = rng.uniform(2000, 8000, n)
    elif label == "DoS Hulk":
        dst_port = np.full(n, 80)
        duration = rng.uniform(10, 500, n)
        fwd_pkts = rng.integers(200, 2000, n)
        bwd_pkts = rng.integers(0, 5, n)
        flow_bytes = rng.uniform(500000, 2000000, n)
        flow_pkts = rng.uniform(2000, 10000, n)
        syn = rng.integers(50, 200, n)
        ack = rng.integers(0, 2, n)
        psh = rng.integers(50, 200, n)
        init_win_fwd = rng.uniform(0, 500, n)
        init_win_bwd = rng.uniform(0, 500, n)
    elif label == "SSH-Patator":
        dst_port = np.full(n, 22)
        duration = rng.uniform(50, 2000, n)
        fwd_pkts = rng.integers(3, 15, n)
        bwd_pkts = rng.integers(3, 15, n)
        flow_bytes = rng.uniform(1000, 8000, n)
        flow_pkts = rng.uniform(10, 100, n)
        syn = rng.integers(0, 2, n)
        ack = rng.integers(5, 20, n)
        psh = rng.integers(5, 20, n)
        init_win_fwd = rng.uniform(1000, 4000, n)
        init_win_bwd = rng.uniform(1000, 4000, n)
    elif label == "PortScan":
        dst_port = rng.integers(1, 65535, n)
        duration = rng.uniform(0.1, 20, n)
        fwd_pkts = rng.integers(1, 3, n)
        bwd_pkts = np.zeros(n)
        flow_bytes = rng.uniform(0, 100, n)
        flow_pkts = rng.uniform(50, 500, n)
        syn = np.ones(n)
        ack = np.zeros(n)
        psh = np.zeros(n)
        init_win_fwd = rng.uniform(0, 100, n)
        init_win_bwd = np.zeros(n)
    else:
        raise ValueError(label)

    total_fwd_bytes = flow_bytes * duration / 1000.0
    total_bwd_bytes = total_fwd_bytes * 0.4

    return pd.DataFrame(
        {
            "Flow ID": [f"{label}-{i}" for i in range(n)],
            "Source IP": [f"10.0.0.{rng.integers(1, 254)}" for _ in range(n)],
            "Source Port": rng.integers(1024, 65535, n),
            "Destination IP": [f"192.168.1.{rng.integers(1, 254)}" for _ in range(n)],
            "Destination Port": dst_port,
            "Protocol": np.full(n, 6),
            "Timestamp": pd.date_range("2024-01-01", periods=n, freq="s").astype(str),
            " Flow Duration": duration,
            "Total Fwd Packets": fwd_pkts,
            " Total Backward Packets": bwd_pkts,
            "Total Length of Fwd Packets": total_fwd_bytes,
            " Total Length of Bwd Packets": total_bwd_bytes,
            " Fwd Packet Length Mean": flow_bytes / np.maximum(fwd_pkts, 1),
            " Bwd Packet Length Mean": (flow_bytes * 0.6) / np.maximum(bwd_pkts, 1),
            "Flow Bytes/s": flow_bytes,
            " Flow Packets/s": flow_pkts,
            " Flow IAT Mean": duration / np.maximum(fwd_pkts + bwd_pkts, 1),
            "Fwd IAT Mean": duration / np.maximum(fwd_pkts, 1),
            " Bwd IAT Mean": duration / np.maximum(bwd_pkts, 1),
            " SYN Flag Count": syn,
            " ACK Flag Count": ack,
            " PSH Flag Count": psh,
            " Average Packet Size": flow_bytes / np.maximum(flow_pkts, 1),
            "Init_Win_bytes_forward": init_win_fwd,
            " Init_Win_bytes_backward": init_win_bwd,
            "Active Mean": duration * 0.5,
            "Idle Mean": duration * 0.1,
            " Label": label,
        }
    )


def main() -> None:
    rng = np.random.default_rng(SEED)
    frames = [
        _rows("BENIGN", 40, rng),
        _rows("DoS Hulk", 30, rng),
        _rows("SSH-Patator", 25, rng),
        _rows("PortScan", 25, rng),
    ]
    df = pd.concat(frames, ignore_index=True)
    df = df.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {len(df)} synthetic rows to {OUT_PATH}")


if __name__ == "__main__":
    main()
