"""Phase 8 -- E3 EFM experiment. Aggregate via the real
efm.compute_e3_metrics (through the API, no new LLM calls), PLUS a per-alert
breakdown pulled directly from the `narratives`/`attributions` tables
(read-only SQLAlchemy query against this run's own DB) since the API's E3
export only returns a flat EFM-value list -- not per-alert ANA/PC/provider.

hallucination_rate is NOT a persisted column on Narrative (verified by
reading app/models/narrative.py and narration_worker.py during the prior
audit), so it is recomputed here directly from the persisted
claimed_features_json vs. the corresponding Attribution.top_features_json,
using the exact same set-difference formula app/services/efm.py itself uses
(hallucinated = claimed - provided; rate = |hallucinated| / |claimed|) --
arithmetic on already-real, already-persisted fields, not a new experiment.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

RUN_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = RUN_DIR.parents[1] / "BACKEND"
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

os.environ["DATABASE_URL"] = f"sqlite:///{(RUN_DIR / 'logs' / 'publication_run.db').as_posix()}"

from common_api import get  # noqa: E402

OUT_DIR = RUN_DIR / "03_efm"
FIG_DIR = RUN_DIR / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def main() -> None:
    resp = get("/experiments/metrics", exp="E3")
    agg = resp.json() if resp.status_code == 200 else {"status": "NOT AVAILABLE", "reason": resp.text}
    (OUT_DIR / "efm_summary_api.json").write_text(json.dumps(agg, indent=2), encoding="utf-8")

    from app.db import SessionLocal
    from app.models import Alert, Attribution, Narrative

    db = SessionLocal()
    try:
        rows = (
            db.query(Narrative, Alert, Attribution)
            .join(Alert, Alert.id == Narrative.alert_id)
            .join(Attribution, (Attribution.alert_id == Alert.id) & (Attribution.method == "shap"))
            .filter(Narrative.efm.isnot(None))
            .all()
        )
        records = []
        for narrative, alert, attribution in rows:
            claimed = set(narrative.claimed_features_json or [])
            provided = {f["feature"] for f in (attribution.top_features_json or [])}
            hallucinated = claimed - provided
            hallucination_rate = (len(hallucinated) / len(claimed)) if claimed else 0.0
            records.append(
                {
                    "alert_id": alert.id,
                    "predicted_class": alert.predicted_class,
                    "confidence": alert.confidence,
                    "narrative_id": narrative.id,
                    "audience": narrative.audience,
                    "explainer_mode": narrative.explainer_mode or "single",
                    "efm_ana": narrative.efm_ana,
                    "efm_pc": narrative.efm_pc,
                    "efm": narrative.efm,
                    "hallucination_rate_recomputed": hallucination_rate,
                    "flagged": narrative.flagged,
                    "llm_provider": narrative.llm_provider,
                    "model_name": narrative.model_name,
                }
            )
    finally:
        db.close()

    import numpy as np
    import pandas as pd

    df = pd.DataFrame(records)
    df.to_csv(OUT_DIR / "efm_per_alert.csv", index=False)

    if df.empty:
        summary = {"status": "NOT AVAILABLE", "reason": "No narratives with a computed EFM found in the DB yet."}
        (OUT_DIR / "efm_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print("Phase 8: NOT AVAILABLE -- no narratives found.")
        return

    single_df = df[df["explainer_mode"] == "single"]

    def describe(series: "pd.Series") -> dict:
        return {
            "n": int(series.count()),
            "mean": float(series.mean()),
            "median": float(series.median()),
            "std": float(series.std()) if series.count() > 1 else 0.0,
            "min": float(series.min()),
            "max": float(series.max()),
            "q1": float(series.quantile(0.25)),
            "q3": float(series.quantile(0.75)),
        }

    summary = {
        "note": "Real, per-alert EFM computed by the actual efm.py pipeline during replay (single-agent "
        "narration path). alpha=0.5, lambda=0.5, k=10 are the implementation's real defaults (see "
        "app/services/efm.py) -- not overridden here.",
        "n_narratives_with_efm": int(len(single_df)),
        "efm": describe(single_df["efm"]),
        "ana": describe(single_df["efm_ana"]),
        "pc": describe(single_df["efm_pc"]),
        "hallucination_rate": describe(single_df["hallucination_rate_recomputed"]),
        "flagged_fraction": float(single_df["flagged"].mean()),
        "llm_provider_distribution": single_df["llm_provider"].value_counts().to_dict(),
        "api_aggregate_cross_check": agg,
    }
    (OUT_DIR / "efm_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    by_class_rows = []
    for cls, grp in single_df.groupby("predicted_class"):
        by_class_rows.append(
            {
                "class": cls,
                "samples": len(grp),
                "mean_efm": grp["efm"].mean(),
                "median_efm": grp["efm"].median(),
                "std_efm": grp["efm"].std() if len(grp) > 1 else 0.0,
                "flagged_pct": 100.0 * grp["flagged"].mean(),
            }
        )
    by_class_df = pd.DataFrame(by_class_rows).sort_values("class")
    by_class_df.to_csv(OUT_DIR / "efm_by_class.csv", index=False)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(single_df["efm"], bins=min(20, max(5, len(single_df) // 3)), color="#2b6cb0", edgecolor="white")
    ax.axvline(single_df["efm"].mean(), color="#c05621", linestyle="--", label=f"mean={single_df['efm'].mean():.3f}")
    ax.set_xlabel("EFM score")
    ax.set_ylabel("Count")
    ax.set_title(f"EFM distribution over real alerts (n={len(single_df)}, single-agent narration)")
    ax.legend()
    plt.tight_layout()
    plt.savefig(FIG_DIR / "efm_distribution.png", dpi=200)
    plt.savefig(FIG_DIR / "efm_distribution.pdf")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    order = by_class_df.sort_values("mean_efm")
    ax.barh(order["class"], order["mean_efm"], xerr=order["std_efm"], color="#2b6cb0", capsize=3)
    ax.set_xlabel("Mean EFM (± std)")
    ax.set_title("EFM by predicted class (real alerts)")
    for i, (v, n) in enumerate(zip(order["mean_efm"], order["samples"])):
        ax.text(v, i, f"  n={n}", va="center", fontsize=8)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "efm_by_class.png", dpi=200)
    plt.savefig(FIG_DIR / "efm_by_class.pdf")
    plt.close(fig)

    print("Phase 8 complete.")
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
