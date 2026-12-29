"""R5 -- does train/test duplication inflate the detection results?

(a) Scores the ORIGINAL real CICIDS2017 XGBoost (publication artifacts) on the
    full test partition (must reproduce the paper) and on the test rows whose
    feature vector does NOT occur in the training partition.
(b) Duplicate-aware split: removes exact duplicate rows and every feature
    vector that carries more than one label, then repeats train.py's exact
    procedure (stratified 60/20/20, seed 42, StandardScaler fit on train,
    XGBoost 300 trees / depth 8 / lr 0.1 / multi:softprob) and evaluates on a
    test partition that shares no feature vector with training.

Writes outputs/duplicate_aware_detection.json. Does not touch BACKEND
artifacts.
"""
import json
import pickle
import sys
import time

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from _common import BACKEND, DATA_DIR, OUT, REAL_ARTIFACTS, SEED

sys.path.insert(0, str(BACKEND))
from app.services.preprocess import clean_dataframe  # noqa: E402

paths = sorted(DATA_DIR.glob("*.csv")) + sorted(DATA_DIR.glob("*.parquet"))
df = pd.concat([clean_dataframe(pd.read_parquet(p)) for p in paths], ignore_index=True)
feature_names = [c for c in df.columns if c != "label"]
classes = sorted(df["label"].unique().tolist())
X = df[feature_names].to_numpy(dtype=float)
y_lab = df["label"].to_numpy()
fhash = pd.util.hash_pandas_object(df[feature_names], index=False).to_numpy()


def metrics(y_true, y_pred):
    return {
        "n": int(len(y_true)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", labels=classes, zero_division=0)),
        "weighted_f1": float(f1_score(y_true, y_pred, average="weighted", labels=classes, zero_division=0)),
        "per_class_f1": dict(zip(classes, map(float, f1_score(y_true, y_pred, average=None, labels=classes,
                                                                zero_division=0)))),
    }


out = {}

# ---------------------------------------------------------------- (a)
with open(REAL_ARTIFACTS / "xgboost.pkl", "rb") as f:
    model = pickle.load(f)
with open(REAL_ARTIFACTS / "scaler.pkl", "rb") as f:
    scaler = pickle.load(f)
with open(REAL_ARTIFACTS / "label_encoder.pkl", "rb") as f:
    le = pickle.load(f)
assert json.loads((REAL_ARTIFACTS / "feature_names.json").read_text()) == feature_names

idx = np.arange(len(df))
i_tr, i_tmp, _, y_tmp = train_test_split(idx, y_lab, test_size=0.4, random_state=SEED, stratify=y_lab)
i_va, i_te, _, _ = train_test_split(i_tmp, y_tmp, test_size=0.5, random_state=SEED, stratify=y_tmp)
pred = le.inverse_transform(model.predict(scaler.transform(X[i_te])))
seen = np.isin(fhash[i_te], np.unique(fhash[i_tr]))
out["original_model_full_test"] = metrics(y_lab[i_te], pred)
out["original_model_unseen_test_rows"] = metrics(y_lab[i_te][~seen], pred[~seen])
out["original_model_unseen_test_rows"]["excluded_rows"] = int(seen.sum())
print("original, full test:", {k: v for k, v in out["original_model_full_test"].items() if k != "per_class_f1"})
print("original, unseen test rows:", {k: v for k, v in out["original_model_unseen_test_rows"].items()
                                      if k != "per_class_f1"})

# ---------------------------------------------------------------- (b)
lab_per_hash = pd.Series(y_lab).groupby(fhash).nunique()
conflicting = set(lab_per_hash[lab_per_hash > 1].index)
keep = ~pd.Series(fhash).duplicated(keep="first").to_numpy() & ~np.isin(fhash, list(conflicting))
Xd, yd, hd = X[keep], y_lab[keep], fhash[keep]
out["dedup_dataset"] = {
    "rows_before": int(len(df)),
    "rows_after": int(keep.sum()),
    "removed_duplicates_and_conflicts": int((~keep).sum()),
    "class_counts": pd.Series(yd).value_counts().to_dict(),
}
enc = {c: i for i, c in enumerate(classes)}
yd_int = np.array([enc[c] for c in yd])
j = np.arange(len(yd))
j_tr, j_tmp, _, yj_tmp = train_test_split(j, yd_int, test_size=0.4, random_state=SEED, stratify=yd_int)
j_va, j_te, _, _ = train_test_split(j_tmp, yj_tmp, test_size=0.5, random_state=SEED, stratify=yj_tmp)
overlap = int(np.isin(hd[j_te], np.unique(hd[j_tr])).sum())
assert overlap == 0
sc = StandardScaler().fit(Xd[j_tr])
clf = xgb.XGBClassifier(n_estimators=300, max_depth=8, learning_rate=0.1, objective="multi:softprob",
                        num_class=len(classes), random_state=SEED, eval_metric="mlogloss")
t0 = time.time()
clf.fit(sc.transform(Xd[j_tr]), yd_int[j_tr])
train_s = time.time() - t0
pd_te = np.array(classes)[clf.predict(sc.transform(Xd[j_te]))]
out["dedup_split_xgboost"] = metrics(yd[j_te], pd_te)
out["dedup_split_xgboost"].update({"n_train": int(len(j_tr)), "n_val": int(len(j_va)),
                                   "test_rows_seen_in_train": overlap, "train_seconds": round(train_s, 1)})
print("dedup split:", {k: v for k, v in out["dedup_split_xgboost"].items() if k != "per_class_f1"})
print("dedup per-class F1:", {k: round(v, 4) for k, v in out["dedup_split_xgboost"]["per_class_f1"].items()})

(OUT / "duplicate_aware_detection.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
