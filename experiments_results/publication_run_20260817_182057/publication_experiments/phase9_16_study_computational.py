"""Phase 9 (EFM sensitivity sweep) + Phase 16 (W4 computational-only parts:
planted vs faithful stimulus generation, ablation AUC). Uses the real,
unmodified POST /v2/study/build and GET /v2/study/results endpoints.

Per Rule/Phase 16 instructions: this does NOT collect any human-subject data
and does NOT claim human validation. spearman_rho/fleiss_kappa will come
back None (0 real participant responses exist) -- reported explicitly as
"HUMAN STUDY NOT CONDUCTED", not fabricated or silently omitted.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_api import get, post  # noqa: E402

RUN_DIR = Path(__file__).resolve().parents[1]
EFM_DIR = RUN_DIR / "03_efm"
FIG_DIR = RUN_DIR / "figures"
EFM_DIR.mkdir(parents=True, exist_ok=True)

N_STIMULI = 10
PLANTED_FRACTION = 0.5
BUILD_SEED = 42


def main() -> None:
    build_resp = post("/v2/study/build", {"n": N_STIMULI, "planted_fraction": PLANTED_FRACTION, "seed": BUILD_SEED})
    if build_resp.status_code != 200:
        result = {"status": "NOT AVAILABLE", "reason": f"HTTP {build_resp.status_code}: {build_resp.text}"}
        (EFM_DIR / "efm_sensitivity.csv").write_text("status\nNOT AVAILABLE\n", encoding="utf-8")
        (RUN_DIR / "07_summary" / "w4_computational_validation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print("Phase 9/16 NOT AVAILABLE:", build_resp.text)
        return

    stimuli = build_resp.json()
    print(f"Built {len(stimuli)} real stimuli (target n={N_STIMULI}, planted_fraction={PLANTED_FRACTION}).")

    results_resp = get("/v2/study/results")
    results = results_resp.json() if results_resp.status_code == 200 else {"status": "NOT AVAILABLE", "reason": results_resp.text}

    (RUN_DIR / "07_summary").mkdir(parents=True, exist_ok=True)
    output = {
        "human_study_status": "HUMAN STUDY NOT CONDUCTED -- no participants recruited, no ethics/IRB approval "
        "sought as part of this automated run, per explicit instruction. spearman_rho/fleiss_kappa below "
        "are null because zero real study_responses exist -- this is the honest, correct value, not a bug.",
        "computational_validation_only": {
            "n_stimuli_built": len(stimuli),
            "planted_fraction_requested": PLANTED_FRACTION,
            "stimuli": stimuli,
        },
        "study_results_api_response": results,
    }
    (RUN_DIR / "07_summary" / "w4_computational_validation.json").write_text(
        json.dumps(output, indent=2, default=str), encoding="utf-8"
    )

    # --- Phase 9: sensitivity sweep CSV ---
    import pandas as pd

    sens = results.get("sensitivity", {})
    rows = []
    for param_name in ("alpha", "lam", "k"):
        block = sens.get(param_name, {})
        for value, tau in zip(block.get("values", []), block.get("tau", [])):
            rows.append({"parameter": param_name, "value": value, "kendall_tau_vs_baseline": tau})
    sens_df = pd.DataFrame(rows)
    sens_df.to_csv(EFM_DIR / "efm_sensitivity.csv", index=False)

    ablation = results.get("ablation_auc", {})
    (EFM_DIR / "efm_ablation_auc.json").write_text(json.dumps(ablation, indent=2), encoding="utf-8")

    if not sens_df.empty:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
        for ax, param_name, default_val in zip(axes, ("alpha", "lam", "k"), (0.5, 0.5, 10)):
            sub = sens_df[sens_df["parameter"] == param_name]
            ax.plot(sub["value"], sub["kendall_tau_vs_baseline"], marker="o", color="#2b6cb0")
            ax.axvline(default_val, color="#c05621", linestyle="--", label=f"implementation default ({default_val})")
            ax.set_xlabel(param_name)
            ax.set_ylabel("Kendall's tau vs. default-parameter ranking")
            ax.set_ylim(-1.05, 1.05)
            ax.set_title(f"EFM ranking stability vs. {param_name}")
            ax.legend(fontsize=8)
        fig.suptitle(
            f"EFM sensitivity sweep (n={len(stimuli)} real stimuli). "
            "tau=1.0 means the ranking is unchanged from the default parameters.",
            fontsize=10,
        )
        plt.tight_layout()
        plt.savefig(FIG_DIR / "efm_sensitivity.png", dpi=200)
        plt.savefig(FIG_DIR / "efm_sensitivity.pdf")
        plt.close(fig)

    print("Phase 9/16 complete.")
    print("Ablation AUC (real, planted-vs-faithful, no human data needed):", json.dumps(ablation, indent=2))
    print("Human correlation/kappa (requires real human responses, none collected):",
          results.get("spearman_rho"), results.get("fleiss_kappa"))


if __name__ == "__main__":
    main()
