"""R2 -- perturbation of attributed features vs. matched random baselines.

Answers Reviewer 3, point 2 ("how were the top-10 features replaced, how was
confidence change computed, and is a class flip evidence of ranking quality or
just of sensitivity to altered inputs?").

Uses the 53 narrated alerts of the publication run (their persisted flow
features, persisted SHAP top-10, and the narrative's cited features) and the
real backed-up CICIDS2017 XGBoost/scaler. The replacement rule is the one in
app/services/explain.perturb: mode="remove" sets the raw feature value to 0.0
(the original E2 setting); mode="replace" sets it to the mean of the 200-row
training background sample (explain._background_mean).

Reports, per alert and per class:
  * flip rate when the SHAP top-10 are perturbed (reproduces E2),
  * flip rate for R=200 random 10-feature sets (any feature / non-zero features
    only / features outside the top-10),
  * flip rate when only the narrative's cited features are perturbed
    (this is EFM's P term) vs. random sets of the same size,
  * the drop in the probability of the ORIGINAL class, and the quantity the
    paper originally reported (max-probability before minus max-probability
    after, which compares two different classes once the class flips).
"""
import json
import pickle

import numpy as np
import pandas as pd

from _common import OUT, REAL_ARTIFACTS, SEED, ro_connect

R = 200
K = 10

with open(REAL_ARTIFACTS / "xgboost.pkl", "rb") as f:
    xgb = pickle.load(f)
with open(REAL_ARTIFACTS / "scaler.pkl", "rb") as f:
    scaler = pickle.load(f)
with open(REAL_ARTIFACTS / "label_encoder.pkl", "rb") as f:
    le = pickle.load(f)
with open(REAL_ARTIFACTS / "lime_background.pkl", "rb") as f:
    background = pickle.load(f)
fn = json.loads((REAL_ARTIFACTS / "feature_names.json").read_text())
cls_names = [str(c) for c in le.classes_]
bg_mean = background.mean(axis=0)

con = ro_connect()
rows = con.execute(
    "select a.id, a.predicted_class, f.features_json, at.top_features_json, n.claimed_features_json, "
    "n.efm_ana, n.efm_pc, n.efm "
    "from alerts a join flows f on f.id=a.flow_id "
    "join attributions at on at.alert_id=a.id and at.method='shap' "
    "join narratives n on n.alert_id=a.id where n.efm is not null order by a.ts"
).fetchall()
assert len(rows) == 53


def vec(d):
    return np.array([float(d.get(n, 0.0)) for n in fn], dtype=float)


def proba(batch):
    return xgb.predict_proba(scaler.transform(np.atleast_2d(batch)))


rng = np.random.default_rng(SEED)
per_alert = []
for alert_id, pred_class, fjson, tjson, cjson, ana, pc, efm in rows:
    x = vec(json.loads(fjson))
    p0 = proba(x)[0]
    c0 = int(np.argmax(p0))
    assert cls_names[c0] == pred_class
    top = [t["feature"] for t in json.loads(tjson)][:K]
    top_idx = [fn.index(t) for t in top]
    cited = [c for c in json.loads(cjson) if c in fn]
    cited_idx = [fn.index(c) for c in cited]
    others = [i for i in range(len(fn)) if i not in top_idx]
    nonzero = [i for i in range(len(fn)) if x[i] != 0.0]

    def perturbed(index_sets, mode="remove"):
        batch = np.repeat(x[None, :], len(index_sets), axis=0)
        for r, ids in enumerate(index_sets):
            batch[r, ids] = 0.0 if mode == "remove" else bg_mean[ids]
        p = proba(batch)
        return np.argmax(p, axis=1) != c0, p

    flip_top, p_top = perturbed([top_idx])
    new_c = int(np.argmax(p_top[0]))
    flip_top_rep, _ = perturbed([top_idx], mode="replace")
    rand_any = [list(rng.choice(len(fn), K, replace=False)) for _ in range(R)]
    rand_nz = [list(rng.choice(nonzero, min(K, len(nonzero)), replace=False)) for _ in range(R)]
    rand_out = [list(rng.choice(others, K, replace=False)) for _ in range(R)]
    rand_same = [list(rng.choice(len(fn), len(cited_idx), replace=False)) for _ in range(R)]
    flip_cited, _ = perturbed([cited_idx])

    per_alert.append({
        "alert_id": alert_id,
        "predicted_class": pred_class,
        "nonzero_features_in_top10": sum(1 for i in top_idx if x[i] != 0.0),
        "flip_top10_zero": bool(flip_top[0]),
        "flip_top10_bgmean": bool(flip_top_rep[0]),
        "class_after_top10_zero": cls_names[new_c],
        "p_original_class_before": float(p0[c0]),
        "p_original_class_after_top10_zero": float(p_top[0][c0]),
        "drop_p_original_class": float(p0[c0] - p_top[0][c0]),
        "paper_reported_conf_change": float(p0[c0] - p_top[0][new_c]),
        "flip_rand10_any": float(perturbed(rand_any)[0].mean()),
        "flip_rand10_nonzero": float(perturbed(rand_nz)[0].mean()),
        "flip_rand10_outside_top10": float(perturbed(rand_out)[0].mean()),
        "flip_rand10_nonzero_bgmean": float(perturbed(rand_nz, mode="replace")[0].mean()),
        "n_cited": len(cited_idx),
        "cited_shap_ranks": [top.index(c) + 1 if c in top else None for c in cited],
        "flip_cited_zero": bool(flip_cited[0]),
        "flip_rand_same_size": float(perturbed(rand_same)[0].mean()),
        "efm_A": ana, "efm_P": pc, "efm": efm,
    })

pa = pd.DataFrame(per_alert)
pa.to_csv(OUT / "perturbation_baseline_per_alert.csv", index=False)

agg = dict(
    n=("predicted_class", "size"),
    flip_top10_zero=("flip_top10_zero", "mean"),
    flip_top10_bgmean=("flip_top10_bgmean", "mean"),
    flip_rand10_nonzero=("flip_rand10_nonzero", "mean"),
    flip_rand10_any=("flip_rand10_any", "mean"),
    flip_rand10_outside_top10=("flip_rand10_outside_top10", "mean"),
    flip_rand10_nonzero_bgmean=("flip_rand10_nonzero_bgmean", "mean"),
    flip_cited_zero=("flip_cited_zero", "mean"),
    flip_rand_same_size=("flip_rand_same_size", "mean"),
    mean_n_cited=("n_cited", "mean"),
    drop_p_original_class=("drop_p_original_class", "mean"),
    paper_reported_conf_change=("paper_reported_conf_change", "mean"),
)
by_class = pa.groupby("predicted_class").agg(**agg)
by_class.loc["All (n=53)"] = [len(pa)] + [pa[v[0]].mean() for k, v in agg.items() if k != "n"]
by_class.to_csv(OUT / "perturbation_baseline_by_class.csv")

summary = {
    "n_alerts": len(pa),
    "random_draws_per_alert": R,
    "k": K,
    "replacement": {"remove": "raw value set to 0.0 (explain.perturb mode='remove', used by E2 and EFM's P)",
                    "bgmean": "raw value set to the mean of the 200-row training background sample"},
    "class_after_top10_zero": pa["class_after_top10_zero"].value_counts().to_dict(),
    "overall": {c: float(by_class.loc["All (n=53)", c]) for c in by_class.columns},
    "cited_flip_equals_efm_P": bool((pa["flip_cited_zero"].astype(float) == pa["efm_P"]).all()),
    "reproduces_paper_E2_conf_change_by_class": by_class["paper_reported_conf_change"].round(6).to_dict(),
}
(OUT / "perturbation_baseline_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
pd.set_option("display.width", 250)
print(by_class.round(4).to_string())
print(json.dumps(summary, indent=1))
