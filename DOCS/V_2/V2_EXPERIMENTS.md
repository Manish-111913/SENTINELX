# SENTINELX v2 — Experiment Matrix (E7–E12)

> Extends v1's E1–E6. Every v2 experiment is a **paired comparison vs the v1 baseline** on identical inputs (enabled by the config-flag design in V2_INTEGRATION §7).

---

| Exp | WS | Question | Setup | Key metric(s) | Baseline |
|---|---|---|---|---|---|
| **E7** | W1 | Can the explanation be fooled, and does EFM catch it? | scaffolding + evasion attacks on CICIDS pipeline; DEFENSE_MODE off→on | attack success %; EFM-as-detector AUC; ensemble vs single robustness; residual success with defense | clean (unattacked) explanations |
| **E8** | W2 | Does multi-agent raise faithfulness? | same alerts, EXPLAINER_MODE single vs multiagent | paired ΔEFM (ANA, PC); hallucination rate; latency; #LLM calls | v1 single-LLM narrative |
| **E9** | W3 | Are counterfactuals valid & actionable? | generate recourse for flagged flows | flip-validity %; sparsity; feasibility %; analyst actionability rating | SHAP-only explanation |
| **E10** | W4 | Is EFM valid? | human study + sensitivity/ablation | Spearman ρ(human, EFM); Fleiss' κ; ranking stability (Kendall τ); ANA/PC/EFM separation AUC | — (validates C3 itself) |
| **E11** | W5 | Does explainable RL beat static prevention? | RL vs static over attack scenarios | containment; collateral disruption; false-block; time-to-contain; deferral rate; convergence variance | v1 static policies (POLICY_SOURCE=static) |
| **E12** | W6 | Does it generalize? | rerun E1–E4 + EFM per dataset; ADFA head-to-head | per-dataset P/R/F1; EFM consistency; justification validity; SENTINELX vs Gaspar 2024 table | v1 CICIDS results + base paper |

---

## Minimum sets per goal (from V2 README §3)
- **Strengthen v1 paper:** E9 + E10 + E12. (Actionable recourse, validated EFM, generalization + ADFA head-to-head.)
- **Second paper — adversarial (B1):** E7 (core) + E12 (generalization of the attack/defense) + optionally E10 (EFM as detector needs EFM validated).
- **Second paper — RL (B2):** E11 (core) + E12 + optionally E9.
- **Flagship:** E7 + E8 + E10.

## Reporting rules (carry from v1)
- Fixed seeds; report variance across N runs (LLM temp=0; RL multiple seeds).
- Always show baseline vs variant on the *same* alerts.
- Latency/cost reported for anything that adds compute (W1 ensemble, W2 agents, W5 RL) — ties to v1 E6.
- Honest negatives are fine and expected (e.g., if multi-agent doesn't beat single-LLM, report it — that's still a finding).

## What each experiment produces for the paper
- E7 → attack-success + ROC figures; the "EFM doubles as a defense" figure (the memorable one).
- E8 → paired ΔEFM plot; cost-benefit table.
- E9 → recourse validity/sparsity table; example counterfactual figure.
- E10 → human-vs-EFM correlation scatter + κ; sensitivity heatmap. **The figure that legitimizes C3.**
- E11 → containment-vs-disruption Pareto; reward-decomposition example; convergence curves.
- E12 → per-dataset results table; **the SENTINELX vs Gaspar 2024 head-to-head** (your cleanest "we extended, not copied" evidence).
