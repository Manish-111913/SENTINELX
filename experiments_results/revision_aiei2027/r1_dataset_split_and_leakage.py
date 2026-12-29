"""R1 -- dataset composition, cross-partition duplicates, and sample rows.

Answers: Reviewer 2 (train/test ratio, sample data, number of classes) and
Reviewer 3 (source files, 77-feature schema, duplicate handling across
partitions, Fig. 1 showing all data instead of the training split).

Rebuilds train.py's exact split: same file order (sorted *.csv then sorted
*.parquet), the real app.services.preprocess.clean_dataframe, and the same two
train_test_split calls (test_size=0.4 then 0.5, random_state=42, stratified).
"""
import json
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from _common import BACKEND, DATA_DIR, OUT, SEED

sys.path.insert(0, str(BACKEND))
from app.services.preprocess import clean_dataframe  # noqa: E402

paths = sorted(DATA_DIR.glob("*.csv")) + sorted(DATA_DIR.glob("*.parquet"))
frames, per_file = [], []
for p in paths:
    raw = pd.read_parquet(p)
    cleaned = clean_dataframe(raw)
    per_file.append({"file": p.name, "rows_raw": len(raw), "rows_retained": len(cleaned),
                     "labels": cleaned["label"].value_counts().to_dict()})
    frames.append(cleaned)
df = pd.concat(frames, ignore_index=True)
feature_names = [c for c in df.columns if c != "label"]
y = df["label"].to_numpy()
classes = sorted(df["label"].unique().tolist())

idx = np.arange(len(df))
i_train, i_temp, _, y_temp = train_test_split(idx, y, test_size=0.4, random_state=SEED, stratify=y)
i_val, i_test, _, _ = train_test_split(i_temp, y_temp, test_size=0.5, random_state=SEED, stratify=y_temp)
assert (len(i_train), len(i_val), len(i_test)) == (928691, 309564, 309564), "split does not match train.py"

# --- composition table (replaces the old Fig. 1)
comp = pd.DataFrame({
    "train": pd.Series(y[i_train]).value_counts(),
    "val": pd.Series(y[i_val]).value_counts(),
    "test": pd.Series(y[i_test]).value_counts(),
}).loc[classes]
comp["total"] = comp.sum(axis=1)
comp.loc["Total"] = comp.sum()
comp.to_csv(OUT / "dataset_split_counts.csv")

# --- duplicates
feat_hash = pd.util.hash_pandas_object(df[feature_names], index=False).to_numpy()
full_hash = pd.util.hash_pandas_object(df[feature_names + ["label"]], index=False).to_numpy()
hashes = pd.DataFrame({"h": feat_hash, "y": y})
n_conflict = int((hashes.groupby("h")["y"].nunique() > 1).sum())
train_set = set(feat_hash[i_train])
test_in_train = np.fromiter((h in train_set for h in feat_hash[i_test]), bool, len(i_test))
leak_by_class = (pd.DataFrame({"y": y[i_test], "dup": test_in_train})
                 .groupby("y")["dup"].agg(["sum", "count"]).rename(columns={"sum": "test_rows_seen_in_train",
                                                                          "count": "test_rows"}))
leak_by_class.to_csv(OUT / "test_train_overlap_by_class.csv")

leak = {
    "source_files": [f["file"] for f in per_file],
    "per_file": per_file,
    "n_retained": int(len(df)),
    "n_features": len(feature_names),
    "feature_names": feature_names,
    "n_classes": len(classes),
    "classes": classes,
    "split": {"train": len(i_train), "val": len(i_val), "test": len(i_test), "seed": SEED, "stratified": True},
    "duplicate_rows_features_and_label": int(pd.Series(full_hash).duplicated().sum()),
    "duplicate_feature_vectors": int(pd.Series(feat_hash).duplicated().sum()),
    "feature_vectors_with_conflicting_labels": n_conflict,
    "test_rows_with_identical_feature_vector_in_train": int(test_in_train.sum()),
    "test_rows_with_identical_feature_vector_in_train_pct": float(test_in_train.mean() * 100),
    "overlap_by_class": leak_by_class.to_dict(orient="index"),
    "note": "Within-file duplicates are zero (upstream no-metadata release); duplicates arise across day files. "
            "train.py performs no de-duplication; numbers here quantify the resulting overlap.",
}
(OUT / "dataset_and_leakage.json").write_text(json.dumps(leak, indent=2, default=int), encoding="utf-8")

# --- sample rows: one real test-partition row per class (seed 42)
SHOW = ["Protocol", "Flow Duration", "Total Fwd Packets", "Total Backward Packets",
        "Fwd Packets Length Total", "Init Fwd Win Bytes", "Flow IAT Mean"]
rng = np.random.default_rng(SEED)
test_df = df.iloc[i_test]
rows = []
for c in classes:
    cand = test_df.index[test_df["label"] == c].to_numpy()
    rows.append(df.loc[rng.choice(cand)])
sample = pd.DataFrame(rows)[SHOW + ["label"]]
sample.to_csv(OUT / "sample_rows_compact.csv", index=False)
pd.DataFrame(rows).to_csv(OUT / "sample_rows_all_77_features.csv", index=False)

print(comp.to_string())
print(json.dumps({k: v for k, v in leak.items() if k not in ("per_file", "feature_names", "overlap_by_class")},
                 indent=1, default=int))
print(leak_by_class.to_string())
print(sample.to_string())
