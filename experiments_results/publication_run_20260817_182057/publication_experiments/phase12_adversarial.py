"""Phase 12 -- E7 adversarial experiment (W1). Uses the real, unmodified
POST /v2/adversarial/run and GET /v2/adversarial/metrics endpoints -- i.e.
the actual compute_e7_metrics() implementation, via the API (sample_size
kept within the router's own ge=1,le=20 cap; no need to bypass it given the
measured real per-call LLM latency budget for this session -- see
EXPERIMENT_README.md). Real Ollama narration, real scaffolding/evasion
attacks, real defense signals -- nothing simulated beyond what
SimulatedEnforcer already is by design.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_api import get, post  # noqa: E402

RUN_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = RUN_DIR / "05_adversarial"
FIG_DIR = RUN_DIR / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SAMPLE_SIZE = 2  # real, measured-latency-constrained sample size (cut from 5->2 after E8 measured
# 111-304s/LLM-call on this CPU-only host; E7 makes 8 real LLM calls/alert -- see EXPERIMENT_README.md


def get_candidate_alerts() -> list[dict]:
    resp = get("/alerts", limit=200)
    if resp.status_code != 200:
        return []
    alerts = resp.json().get("items", [])
    return [a for a in alerts if a.get("predicted_class") != "BENIGN"]


def main() -> None:
    candidates = get_candidate_alerts()
    print(f"Non-BENIGN alerts available for W1: {len(candidates)}")

    per_alert_rows = []
    for alert in candidates[:SAMPLE_SIZE]:
        alert_id = alert["id"]
        for attack_type in ("scaffolding", "evasion"):
            for defense_enabled in (False, True):
                resp = post(
                    "/v2/adversarial/run",
                    {"attack_type": attack_type, "target_alert_id": alert_id, "params": {"defense_enabled": defense_enabled}},
                )
                if resp.status_code != 200:
                    per_alert_rows.append(
                        {
                            "alert_id": alert_id,
                            "attack_type": attack_type,
                            "defense_enabled": defense_enabled,
                            "status": "NOT AVAILABLE",
                            "reason": f"HTTP {resp.status_code}: {resp.text[:300]}",
                        }
                    )
                    continue
                r = resp.json()
                per_alert_rows.append(
                    {
                        "alert_id": alert_id,
                        "predicted_class": alert.get("predicted_class"),
                        "attack_type": attack_type,
                        "defense_enabled": defense_enabled,
                        "success": r.get("success"),
                        "clean_efm": r.get("clean_efm"),
                        "attacked_efm": r.get("attacked_efm"),
                        "efm_drop": r.get("efm_drop"),
                        "attack_suspected": r.get("attack_suspected"),
                    }
                )
                print(f"  alert={alert_id} attack={attack_type} defense={defense_enabled} -> "
                      f"success={r.get('success')} efm_drop={r.get('efm_drop')}")

    import pandas as pd

    per_alert_df = pd.DataFrame(per_alert_rows)
    per_alert_df.to_csv(OUT_DIR / "adversarial_per_alert.csv", index=False)

    # Real E7 aggregate metrics (compute_e7_metrics, via the API, real sample_size)
    resp = get("/v2/adversarial/metrics", sample_size=min(SAMPLE_SIZE, 20))
    e7_aggregate = resp.json() if resp.status_code == 200 else {"status": "NOT AVAILABLE", "reason": resp.text}

    result = {
        "sample_size_requested": SAMPLE_SIZE,
        "non_benign_alerts_available": len(candidates),
        "e7_aggregate_metrics": e7_aggregate,
        "per_alert_runs": per_alert_rows,
    }
    (OUT_DIR / "adversarial_results.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")

    if not per_alert_df.empty and "efm_drop" in per_alert_df.columns:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        clean_df = per_alert_df.dropna(subset=["efm_drop"])
        if not clean_df.empty:
            fig, ax = plt.subplots(figsize=(9, 5))
            for i, attack_type in enumerate(clean_df["attack_type"].unique()):
                sub = clean_df[clean_df["attack_type"] == attack_type]
                for defense in (False, True):
                    d = sub[sub["defense_enabled"] == defense]
                    if d.empty:
                        continue
                    ax.scatter(
                        [f"{attack_type}\n(defense={defense})"] * len(d),
                        d["efm_drop"],
                        alpha=0.7,
                        label=None,
                        color="#2b6cb0" if not defense else "#38a169",
                    )
            ax.axhline(0, color="gray", linewidth=0.8)
            ax.set_ylabel("EFM drop (clean_efm - attacked_efm)")
            ax.set_title(f"W1 adversarial: EFM degradation per real alert (n={len(candidates[:SAMPLE_SIZE])} alerts)")
            plt.xticks(rotation=20, ha="right")
            plt.tight_layout()
            plt.savefig(FIG_DIR / "adversarial_efm_drop.png", dpi=200)
            plt.savefig(FIG_DIR / "adversarial_efm_drop.pdf")
            plt.close(fig)

            success_by_defense = clean_df.groupby("defense_enabled")["success"].mean()
            fig, ax = plt.subplots(figsize=(6, 5))
            ax.bar(["No defense", "With defense"], [success_by_defense.get(False, 0), success_by_defense.get(True, 0)],
                   color=["#c05621", "#38a169"])
            ax.set_ylabel("Attack success rate")
            ax.set_ylim(0, 1.05)
            ax.set_title("W1: attack success rate with/without defense (real alerts)")
            plt.tight_layout()
            plt.savefig(FIG_DIR / "adversarial_defense_comparison.png", dpi=200)
            plt.savefig(FIG_DIR / "adversarial_defense_comparison.pdf")
            plt.close(fig)

    print("Phase 12 complete.")
    print(json.dumps(e7_aggregate, indent=2))


if __name__ == "__main__":
    main()
