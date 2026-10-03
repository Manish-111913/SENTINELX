"""
Phase 5 -- Build a real, HELD-OUT-TEST-ONLY, attack-skewed replay subsample
for the narration-dependent experiments (E3/EFM, W1 adversarial, W2
multi-agent, W4 study stimuli).

Rigor goal: these downstream experiments should draw from flows the
detector never saw during training, so this script reconstructs the EXACT
same train/val/test split train.py used (same SEED, same
train_module.load_and_clean logic, imported not reimplemented) but tracks
row INDICES through the split (via the standard sklearn "pass indices as an
extra array" trick) so it can recover the real, original, raw-column rows
belonging to the test partition specifically -- not just the cleaned numeric
feature arrays train.py itself keeps.

Only a STRATIFIED SUBSET of the (large) held-out test set is materialized,
because narration-dependent replay makes one synchronous LLM call per
resulting alert -- replaying the full ~40k non-BENIGN test rows would take
many hours. The exact sampling method/seed/counts are recorded so this is
fully reproducible, and the class-by-class counts are logged so nothing is
silently cherry-picked.

Writes a NEW parquet file; does not modify any file under DATASETS/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[3] / "BACKEND"
sys.path.insert(0, str(BACKEND_DIR))
import os

os.chdir(BACKEND_DIR)

import train as train_module  # noqa: E402
from app.services.preprocess import _normalize_label  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402
from sklearn.preprocessing import LabelEncoder  # noqa: E402

DATA_DIR = BACKEND_DIR.parent / "DATASETS" / "RAW_INSCOPE"
OUT_DIR = Path(__file__).resolve().parents[1] / "02_explanation"
REPLAY_INPUT_DIR = Path(__file__).resolve().parents[1] / "publication_experiments"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PER_CLASS_CAP = 40  # non-BENIGN classes: min(PER_CLASS_CAP, available in test split)
BENIGN_SAMPLE = 30  # for realistic false-positive-rate observation
SAMPLE_SEED = 42


def main() -> None:
    paths = sorted(DATA_DIR.glob("*.parquet"))
    raw_filtered_frames = []
    for path in paths:
        raw = pd.read_parquet(path)
        raw.columns = [str(c).strip() for c in raw.columns]
        label_col = "Label" if "Label" in raw.columns else "label"
        normalized = raw[label_col].map(_normalize_label)
        kept = raw.loc[normalized.notna()].copy()
        kept["__canonical_label"] = normalized.loc[normalized.notna()]
        kept["__source_file"] = path.name
        raw_filtered_frames.append(kept.reset_index(drop=True))
        print(f"{path.name}: {len(raw)} raw -> {len(kept)} in-scope-label rows")

    raw_concat = pd.concat(raw_filtered_frames, ignore_index=True)

    # Must match train_module.main()'s df exactly in row count/order to trust
    # that idx_test below indexes the SAME rows train.py's own X_test does.
    df_clean = train_module.load_and_clean(DATA_DIR)
    assert len(raw_concat) == len(df_clean), (
        f"Row count mismatch: raw label-filtered={len(raw_concat)} vs clean_dataframe={len(df_clean)}. "
        "This dataset has zero NaN/Inf-dropped rows per the Phase 1 audit, so these must match exactly; "
        "if they don't, do NOT trust the index-based test-set recovery below."
    )
    assert (raw_concat["__canonical_label"].to_numpy() == df_clean["label"].to_numpy()).all(), (
        "Label order mismatch between raw-filtered concat and clean_dataframe output -- refusing to proceed."
    )
    print(f"Verified row-for-row alignment: {len(raw_concat)} rows, labels match exactly.")

    classes = sorted(df_clean["label"].unique().tolist())
    label_encoder = LabelEncoder().fit(classes)
    y = label_encoder.transform(df_clean["label"].to_numpy())
    n = len(df_clean)
    idx_all = np.arange(n)

    idx_train, idx_temp, y_train, y_temp = train_test_split(
        idx_all, y, test_size=0.4, random_state=train_module.SEED, stratify=y
    )
    idx_val, idx_test, y_val, y_test = train_test_split(
        idx_temp, y_temp, test_size=0.5, random_state=train_module.SEED, stratify=y_temp
    )

    with open(BACKEND_DIR / "app" / "ml" / "artifacts" / "metrics.json", encoding="utf-8") as f:
        persisted = json.load(f)
    assert len(idx_test) == persisted["n_test"], "Recovered test-set size doesn't match the real training run's n_test"
    print(f"Recovered exact held-out test-set indices: n_test={len(idx_test)} (matches training run's metrics.json).")

    test_raw = raw_concat.iloc[idx_test].reset_index(drop=True)
    print("Held-out test-set class distribution (real, never seen by the model during training):")
    print(test_raw["__canonical_label"].value_counts())

    rng = np.random.default_rng(SAMPLE_SEED)
    sampled_parts = []
    sampling_log = {}
    for cls in classes:
        pool = test_raw[test_raw["__canonical_label"] == cls]
        if cls == "BENIGN":
            n_take = min(BENIGN_SAMPLE, len(pool))
        else:
            n_take = min(PER_CLASS_CAP, len(pool))
        chosen_idx = rng.choice(pool.index.to_numpy(), size=n_take, replace=False)
        sampled_parts.append(pool.loc[chosen_idx])
        sampling_log[cls] = {"available_in_test_split": int(len(pool)), "sampled": int(n_take)}

    subsample = pd.concat(sampled_parts, ignore_index=True)
    subsample = subsample.sample(frac=1.0, random_state=SAMPLE_SEED).reset_index(drop=True)  # shuffle row order

    # Drop the helper columns before writing -- ingestion.ReplaySource expects
    # the ORIGINAL raw schema (it strips column whitespace itself and looks
    # for "Label"/"label"); keep the original Label column as-is.
    label_col_name = "Label" if "Label" in subsample.columns else "label"
    replay_df = subsample.drop(columns=["__canonical_label", "__source_file"])

    out_parquet = REPLAY_INPUT_DIR / "replay_input_realtest_attackskewed.parquet"
    replay_df.to_parquet(out_parquet, index=False)

    summary = {
        "purpose": "Real, held-out-test-set-only, stratified, attack-skewed subsample for narration-dependent "
        "experiments (E3/EFM, W1 adversarial, W2 multiagent, W4 study). Drawn EXCLUSIVELY from rows in "
        "the exact test partition train.py evaluated on (verified by index-based reconstruction, not "
        "re-derived independently) -- guarantees zero train/test overlap between the detector's reported "
        "accuracy and the flows used for downstream explanation experiments.",
        "source_files": [p.name for p in paths],
        "sampling_method": "Reconstructed train.py's exact 60/20/20 stratified split (seed=42) with index "
        "tracking, isolated the test partition, then per class: min(cap, available_in_test) rows drawn "
        "via numpy Generator.choice without replacement (sampling seed=42), then shuffled.",
        "per_class_cap_nonbenign": PER_CLASS_CAP,
        "benign_sample": BENIGN_SAMPLE,
        "sampling_seed": SAMPLE_SEED,
        "held_out_test_set_size": int(len(idx_test)),
        "held_out_test_class_distribution": test_raw["__canonical_label"].value_counts().to_dict(),
        "sampling_log": sampling_log,
        "final_subsample_size": int(len(replay_df)),
        "final_subsample_class_distribution": subsample["__canonical_label"].value_counts().to_dict(),
        "output_file": str(out_parquet),
        "note_on_dedup": "SENTINELX's replay dedup only collapses repeat alerts with the SAME (synthetic src_ip, "
        "predicted_class) within a 5-minute wall-clock window. Since this dataset has zero duplicate "
        "feature-value rows (Phase 1 audit) and each row's synthetic IP is derived from a hash of its own "
        "feature values, essentially every row here will get a distinct synthetic IP -- so close to 1 "
        "alert is expected per row that clears its per-class detection threshold, not fewer.",
        "note_on_benign_alerts": "BENIGN predictions never raise an alert in SENTINELX (no threshold is defined "
        "for BENIGN in app/services/detection.py's DEFAULT_THRESHOLDS) -- the BENIGN rows included here can "
        "only contribute an alert if the (real, trained) model MISCLASSIFIES them as a non-BENIGN class, "
        "which is itself a genuine, informative real-world data point (a false positive), not wasted rows.",
    }
    (OUT_DIR / "replay_dataset_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    print("\nPhase 5 complete.")
    print(f"Wrote {len(replay_df)} real, held-out-test rows to: {out_parquet}")
    print(json.dumps(sampling_log, indent=2))


if __name__ == "__main__":
    main()
