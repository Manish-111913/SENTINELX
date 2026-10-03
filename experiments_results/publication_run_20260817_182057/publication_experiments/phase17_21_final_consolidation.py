"""Phases 17-21 -- final summary, publication tables, reproducibility doc,
and scientific validity audit. Reads only the JSON/CSV already produced by
earlier phases; does not compute anything new or call the API/LLM."""
from __future__ import annotations

import json
from pathlib import Path

RUN_DIR = Path(__file__).resolve().parents[1]
D1, D2, D3, D4, D5, D6, D7 = (
    RUN_DIR / "01_detection", RUN_DIR / "02_explanation", RUN_DIR / "03_efm",
    RUN_DIR / "04_justification", RUN_DIR / "05_adversarial", RUN_DIR / "06_multiagent", RUN_DIR / "07_summary",
)
D7.mkdir(parents=True, exist_ok=True)


def load(path: Path, default=None):
    if not path.exists():
        return default if default is not None else {"status": "NOT AVAILABLE", "reason": f"{path.name} not found"}
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    import pandas as pd

    dataset = load(D1 / "dataset_summary.json")
    det_metrics = load(D1 / "detection_metrics.json")
    perturb = load(D2 / "perturbation_results.json")
    efm_summary = load(D3 / "efm_summary.json")
    efm_by_class = pd.read_csv(D3 / "efm_by_class.csv") if (D3 / "efm_by_class.csv").exists() else pd.DataFrame()
    just_results = load(D4 / "justification_results.json")
    latency = load(D4 / "latency_results_raw.json")
    adversarial = load(D5 / "adversarial_results.json")
    multiagent = load(D6 / "multiagent_results.json")
    w4 = load(D7 / "w4_computational_validation.json")
    rl = load(D7 / "rl_exploratory_results.json")

    # ---------- Phase 18: publication tables ----------
    if det_metrics and "aggregate_computed_here" in det_metrics:
        agg = det_metrics["aggregate_computed_here"]
        rows = []
        for model in ("xgboost", "mlp"):
            a = agg[model]
            rows.append({
                "Model": "XGBoost" if model == "xgboost" else "Keras MLP",
                "Accuracy": a["accuracy"], "Macro F1": a["macro_f1"], "Weighted F1": a["weighted_f1"],
                "Macro ROC-AUC": a["macro_roc_auc_ovr"], "Weighted ROC-AUC": a["weighted_roc_auc_ovr"],
            })
        pd.DataFrame(rows).to_csv(D7 / "table_detection.csv", index=False)

    if isinstance(perturb, dict) and "table" in perturb:
        pd.DataFrame(perturb["table"]).to_csv(D7 / "table_explanation.csv", index=False)

    if not efm_by_class.empty:
        efm_by_class.rename(columns={
            "class": "Class", "samples": "Samples", "mean_efm": "Mean EFM", "median_efm": "Median EFM",
            "std_efm": "Std", "flagged_pct": "Flagged %",
        }).to_csv(D7 / "table_efm.csv", index=False)

    if isinstance(adversarial, dict) and "e7_aggregate_metrics" in adversarial:
        e7 = adversarial["e7_aggregate_metrics"]
        if isinstance(e7, dict) and "attack_success_rate" in e7:
            pd.DataFrame([{
                "n": e7.get("n"),
                "Attack success rate": e7.get("attack_success_rate"),
                "With defense": e7.get("attack_success_rate_with_defense"),
                "Avg EFM drop": e7.get("avg_efm_drop"),
                "EFM AUC": e7.get("efm_auc"),
            }]).to_csv(D7 / "table_adversarial.csv", index=False)
        else:
            pd.DataFrame([{"status": "NOT AVAILABLE"}]).to_csv(D7 / "table_adversarial.csv", index=False)

    if isinstance(multiagent, dict) and "mean_efm_single" in multiagent:
        pd.DataFrame([{
            "Metric": "EFM", "Single Agent": multiagent["mean_efm_single"],
            "Multi-Agent": multiagent["mean_efm_multiagent"], "Difference": multiagent["mean_efm_delta"],
        }, {
            "Metric": "Hallucination rate", "Single Agent": multiagent["mean_hallucination_rate_single"],
            "Multi-Agent": multiagent["mean_hallucination_rate_multiagent"],
            "Difference": multiagent["mean_hallucination_rate_multiagent"] - multiagent["mean_hallucination_rate_single"],
        }, {
            "Metric": "Latency (s)", "Single Agent": multiagent["mean_latency_seconds_single"],
            "Multi-Agent": multiagent["mean_latency_seconds_multiagent"],
            "Difference": multiagent["mean_latency_seconds_multiagent"] - multiagent["mean_latency_seconds_single"],
        }]).to_csv(D7 / "table_multiagent.csv", index=False)

    if isinstance(latency, dict) and "stages" in latency:
        pd.DataFrame([{"stage": s, **v} for s, v in latency["stages"].items()]).to_csv(D7 / "table_latency.csv", index=False)

    # ---------- Phase 17: FINAL_RESULTS.md ----------
    def fmt(v, nd=4):
        return f"{v:.{nd}f}" if isinstance(v, (int, float)) else "NOT AVAILABLE"

    lines = ["# SENTILEX Publication Run -- Final Results\n"]
    lines.append("## Dataset\n")
    if isinstance(dataset, dict) and "total_rows_raw" in dataset:
        lines.append(f"- Dataset: {dataset['dataset']}")
        lines.append(f"- Files: {', '.join(dataset['files_used'])}")
        lines.append(f"- Raw rows: {dataset['total_rows_raw']:,}")
        lines.append(f"- Retained rows: {dataset['total_rows_retained_after_clean_dataframe']:,}")
        lines.append(f"- Dropped rows: {dataset['total_rows_dropped_after_clean_dataframe']:,} "
                      f"(out-of-scope labels: {dataset['raw_labels_dropped_out_of_scope']})")
        lines.append(f"- Classes: {dataset['target_classes_in_scope']}")
        lines.append("- Split: 60/20/20 stratified, seed=42 (train.py, unmodified)\n")
    else:
        lines.append("NOT AVAILABLE\n")

    lines.append("## Detection\n")
    lines.append("| Model | Accuracy | Macro F1 | Weighted F1 | Macro ROC-AUC | Weighted ROC-AUC |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    if det_metrics and "aggregate_computed_here" in det_metrics:
        for model, label in (("xgboost", "XGBoost"), ("mlp", "Keras MLP")):
            a = det_metrics["aggregate_computed_here"][model]
            lines.append(f"| {label} | {fmt(a['accuracy'])} | {fmt(a['macro_f1'])} | {fmt(a['weighted_f1'])} | "
                          f"{fmt(a['macro_roc_auc_ovr'])} | {fmt(a['weighted_roc_auc_ovr'])} |")
    else:
        lines.append("| NOT AVAILABLE | | | | | |")
    lines.append(f"\nTest set size: {det_metrics.get('n_test', 'NOT AVAILABLE') if isinstance(det_metrics, dict) else 'NOT AVAILABLE'}\n")

    lines.append("## Explanation (E2 perturbation)\n")
    if isinstance(perturb, dict) and "table" in perturb:
        lines.append("| Class | n | Flip rate | Avg confidence drop |")
        lines.append("|---|---:|---:|---:|")
        for row in perturb["table"]:
            lines.append(f"| {row['class']} | {row['n']} | {fmt(row['flip_rate'])} | {fmt(row['avg_confidence_drop'], 5)} |")
    else:
        lines.append("NOT AVAILABLE")
    lines.append("")

    lines.append("## EFM\n")
    if isinstance(efm_summary, dict) and "efm" in efm_summary:
        e = efm_summary["efm"]
        lines.append(f"Overall (n={e['n']}): mean={fmt(e['mean'])}, median={fmt(e['median'])}, std={fmt(e['std'])}, "
                      f"min={fmt(e['min'])}, max={fmt(e['max'])}, flagged={fmt(efm_summary['flagged_fraction']*100,1)}%\n")
        lines.append("| Class | Samples | Mean EFM | Median EFM | Std | Flagged % |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        for _, row in efm_by_class.iterrows():
            lines.append(f"| {row['class']} | {row['samples']} | {fmt(row['mean_efm'])} | {fmt(row['median_efm'])} | "
                          f"{fmt(row['std_efm'])} | {fmt(row['flagged_pct'],1)} |")
    else:
        lines.append("NOT AVAILABLE")
    lines.append("")

    lines.append("## Justification (E4)\n")
    if isinstance(just_results, dict) and "valid_justification_rate" in just_results:
        lines.append(f"- Valid justification rate: {fmt(just_results['valid_justification_rate'])} "
                      f"({just_results['valid_justification_count']}/{just_results['total_actions']} actions)")
        rr = just_results.get("rollback_success_rate")
        lines.append(f"- Rollback attempts: {just_results.get('rollback_attempts', 0)}; "
                      f"rollback success rate: {fmt(rr) if rr is not None else 'NOT AVAILABLE (0 rollbacks attempted)'}")
        lines.append("\n**Note:** this measures software correctness of the justification-gated prevention "
                      "mechanism (BR-1 invariant). Enforcement is simulated (writes a `firewall_rules` DB row) "
                      "-- this is NOT a real-world firewall effectiveness measurement.\n")
    else:
        lines.append("NOT AVAILABLE\n")

    lines.append("## Adversarial (E7, W1)\n")
    if isinstance(adversarial, dict) and isinstance(adversarial.get("e7_aggregate_metrics"), dict) and "attack_success_rate" in adversarial["e7_aggregate_metrics"]:
        e7 = adversarial["e7_aggregate_metrics"]
        lines.append("| Metric | Value |")
        lines.append("|---|---:|")
        lines.append(f"| n (attack runs aggregated) | {e7.get('n')} |")
        lines.append(f"| Attack success rate (no defense) | {fmt(e7.get('attack_success_rate'))} |")
        lines.append(f"| Attack success rate (with defense) | {fmt(e7.get('attack_success_rate_with_defense'))} |")
        lines.append(f"| Avg EFM drop | {fmt(e7.get('avg_efm_drop'))} |")
        lines.append(f"| EFM ROC-AUC (attack detectability) | {fmt(e7.get('efm_auc')) if e7.get('efm_auc') is not None else 'NOT AVAILABLE'} |")
        lines.append(f"\nSample size: {adversarial.get('sample_size_requested')} alerts "
                      f"(reduced from an initial plan of 5, after measuring real per-call LLM latency -- see EXPERIMENT_README.md)\n")
    else:
        lines.append("NOT AVAILABLE\n")

    lines.append("## Multi-agent (E8, W2)\n")
    if isinstance(multiagent, dict) and "mean_efm_single" in multiagent:
        lines.append("| Metric | Single Agent | Multi-Agent | Difference |")
        lines.append("|---|---:|---:|---:|")
        lines.append(f"| EFM | {fmt(multiagent['mean_efm_single'])} | {fmt(multiagent['mean_efm_multiagent'])} | {fmt(multiagent['mean_efm_delta'])} |")
        lines.append(f"| Hallucination rate | {fmt(multiagent['mean_hallucination_rate_single'])} | {fmt(multiagent['mean_hallucination_rate_multiagent'])} | "
                      f"{fmt(multiagent['mean_hallucination_rate_multiagent']-multiagent['mean_hallucination_rate_single'])} |")
        lines.append(f"| Latency (s) | {fmt(multiagent['mean_latency_seconds_single'],1)} | {fmt(multiagent['mean_latency_seconds_multiagent'],1)} | "
                      f"{fmt(multiagent['mean_latency_seconds_multiagent']-multiagent['mean_latency_seconds_single'],1)} |")
        lines.append(f"\nn={multiagent.get('n')} real, paired alerts (single- and multi-agent narratives generated "
                      "fresh for the same alert in the same call, per app/v2/agents/service.py::compute_e8_metrics).\n")
    else:
        lines.append("NOT AVAILABLE\n")

    lines.append("## W4 (EFM validation) -- computational parts only\n")
    if isinstance(w4, dict):
        lines.append(f"**{w4.get('human_study_status', 'HUMAN STUDY NOT CONDUCTED')}**\n")
        results_resp = w4.get("study_results_api_response", {})
        ablation = results_resp.get("ablation_auc", {})
        lines.append("Computational ablation AUC (planted vs. faithful stimuli, no human data):\n")
        lines.append(f"- ANA only: {fmt(ablation.get('ana_only'))}")
        lines.append(f"- PC only: {fmt(ablation.get('pc_only'))}")
        lines.append(f"- Full EFM: {fmt(ablation.get('efm'))}")
        lines.append(f"\nn_stimuli={results_resp.get('n_stimuli')}, n_responses={results_resp.get('n_responses')} "
                      f"(0 real human responses -- Spearman rho / Fleiss kappa are null, correctly so)\n")
    else:
        lines.append("NOT AVAILABLE\n")

    lines.append("## RL (W5) -- EXPLORATORY, not a main result\n")
    if isinstance(rl, dict) and "per_seed_stats" in rl:
        lines.append(f"Status: {rl['status']}\n")
        for seed, s in rl["per_seed_stats"].items():
            lines.append(f"- Seed {seed}: first-10-episode mean reward={fmt(s['first_10_mean'])}, "
                          f"last-10-episode mean reward={fmt(s['last_10_mean'])}, improved={s['improved_last_vs_first_10']}")
        lines.append(f"\n{rl.get('seeds_with_improved_last10_vs_first10')}/{rl.get('of_total_seeds')} seeds "
                      "showed improvement -- not a claim of convergence or optimality.\n")
    else:
        lines.append("NOT AVAILABLE\n")

    lines.append("## Latency (E6)\n")
    if isinstance(latency, dict) and "stages" in latency:
        lines.append("| Stage | Count | Mean (ms) | p50 (ms) | p95 (ms) | Max (ms) |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        for stage, s in latency["stages"].items():
            lines.append(f"| {stage} | {s['count']} | {fmt(s['avg_ms'],1)} | {fmt(s['p50_ms'],1)} | {fmt(s['p95_ms'],1)} | {fmt(s['max_ms'],1)} |")
        lines.append("\n**Note:** `narrate_efm` includes real, synchronous Ollama (CPU) LLM inference time -- "
                      "not representative of a GPU-accelerated or cloud-API deployment.\n")
    else:
        lines.append("NOT AVAILABLE\n")

    (D7 / "FINAL_RESULTS.md").write_text("\n".join(lines), encoding="utf-8")
    print("Wrote 07_summary/FINAL_RESULTS.md and table_*.csv files.")
    print("Phases 17-18 complete. Run phase19 (figures already produced per-phase) and phase20-21 templates next.")


if __name__ == "__main__":
    main()
