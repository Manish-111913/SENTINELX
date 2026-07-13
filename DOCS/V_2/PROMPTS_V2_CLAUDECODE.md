# SENTINELX v2 — Build Prompts (Claude Code / Copilot)

> Paste per workstream, in the order that matches the workstreams you picked (v2 README §3). Each prompt names the docs to attach. **Prerequisite: v1 is built, runs, and its experiments pass.** v2 imports v1 services — do not start v2 until v1's pipeline works end-to-end.

**Global instruction to prepend to every v2 prompt:**
> *"You are extending SENTINELX (v1 is built and working). Add v2 features under backend/app/v2/ WITHOUT rewriting v1. Every feature must be behind a config flag that defaults to v1 behavior (see V2_INTEGRATION.md §2). Import and reuse v1 services (detection, explain, xpe, enforcer, efm, llm). Nothing faked — every metric from real computation. Write the experiment/tests each doc specifies. Ask before inventing anything."*

Keep `00_README_V2.md` and `08_integration/V2_INTEGRATION.md` attached to every prompt.

---

## Order-independent setup
> Attach: `08_integration/V2_INTEGRATION.md`
```
Add the v2 config flags from V2_INTEGRATION §2 to config.py (all defaulting to
v1 behavior): EXPLAINER_MODE, POLICY_SOURCE, DEFENSE_MODE, ENABLE_COUNTERFACTUALS,
DATASET. Create the backend/app/v2/ package skeleton with the subfolders listed
in §1. Add the additive DB fields/tables from §4 as a new Alembic migration
(narratives.explainer_mode/agent_trace_json/attack_suspected; study_responses;
rl_checkpoints; model_versions.dataset). Do not change any v1 logic.
```

---

## W4 — EFM validation (do this first if strengthening the v1 paper)
> Attach: `05_efm_validation/W4_EFM_VALIDATION.md`, v1 `08_xai/EXPLAINABLE_AI.md`
```
Implement W4. Build v2/study/stimulus_builder.py that samples stored alerts and
produces a mix of high- and low-faithfulness narratives (low ones via relaxed
grounding), exporting an anonymized survey pack. Build v2/study/analysis.py
computing Spearman ρ between human faithfulness ratings and EFM, Fleiss' κ, an
α/λ/k sensitivity sweep, and an ANA-only vs PC-only vs EFM ablation (separation
AUC on planted narratives). Add /v2/study/export and /v2/study/analyze. Add
study_responses persistence. Provide E10 metrics output. Test analysis on a
synthetic labeled stimulus set.
```

## W6 — Cross-dataset (cheap, high value)
> Attach: `07_cross_dataset/W6_CROSS_DATASET.md`, v1 `07_ai/AI_MODELS.md`
```
Implement W6. Add v2/data/loaders/ with unsw.py, cic_iot.py, adfa.py (each:
download notes, clean, produce the dataset-specific feature transform). Add
per-dataset training configs producing separate model_versions rows tagged with
DATASET. Parameterize the experiment endpoints with a dataset filter
(/experiments/metrics?exp=E1&dataset=unsw). For ADFA, reproduce the base paper
pipeline (TF-IDF bigrams + chi²→~150 features, binary MLP) and add an endpoint
producing the SENTINELX-vs-Gaspar-2024 head-to-head table. Run E12 per dataset.
```

## W3 — Counterfactual recourse
> Attach: `04_counterfactual/W3_COUNTERFACTUAL.md`, v1 `08_xai/EXPLAINABLE_AI.md`, v1 `10_ips/IPS.md`
```
Implement W3. Build v2/explain/counterfactual.py (sparse feasible boundary
search reusing the v1 perturbation engine; optionally DiCE) and
v2/explain/contrastive.py (pertinent negatives). Gate behind
ENABLE_COUNTERFACTUALS. Extend xpe.py to attach a `recourse` block to the
Justification Object (schema in W3 doc §4). Add the "what would change this"
data to the alert/action detail response. Run E9 (flip-validity, sparsity,
feasibility). Test: a generated counterfactual, when applied, flips the
prediction.
```

## W1 — Adversarial XAI + defense (second-paper spine, option B1)
> Attach: `02_adversarial_xai/W1_ADVERSARIAL_XAI.md`, v1 `08_xai/EXPLAINABLE_AI.md`
```
Implement W1. Build v2/adversarial/scaffolding.py (OOD detector distinguishing
real flows from LIME/SHAP perturbation samples + a scaffolded model wrapper
reproducing the Slack et al. attack on the CICIDS pipeline) and
v2/adversarial/evasion.py (explanation-guided perturbation search that shifts
SHAP mass to benign features while preserving attack semantics). Build the
defense: v2/defense/ensemble_explainer.py (LIME+SHAP rank-agreement +
disagreement score) and v2/defense/stability_monitor.py (repeat-probe
stability). Wire EFM to raise attack_suspected when PC collapses while detection
confidence stays high. Gate defense behind DEFENSE_MODE. Add /v2/adversarial/run
and /v2/defense/report. Run E7 (attack success; EFM-as-detector AUC; ensemble
vs single; residual with defense). Tests: attack lowers EFM; defense lowers
attack success.
```

## W2 — Multi-agent explanation
> Attach: `03_multiagent/W2_MULTIAGENT.md`, v1 `07_ai/AI_MODELS.md`
```
Implement W2. Build v2/agents/ with evidence_agent.py, reasoning_agent.py,
coordinator_agent.py (all via the v1 LLMClient, grounded exactly as v1 narrate),
and orchestrator.py recording each agent's I/O. When EXPLAINER_MODE=multiagent,
route narration through the orchestrator instead of v1 narrate; store
agent_trace_json. Add /v2/narratives/{id}/trace. Run E8 as a paired comparison
single vs multiagent on the same alerts (ΔEFM, hallucination rate, latency,
#LLM calls). Test: multiagent narrative parses and trace has the 3 agent steps.
```

## W5 — Explainable RL prevention (second-paper spine, option B2)
> Attach: `06_rl_prevention/W5_RL_PREVENTION.md`, v1 `10_ips/IPS.md`
```
Implement W5. Build v2/rl/env.py (Gymnasium env wrapping v1
ingestion→detection→state; step applies an action via the v1 simulated enforcer
and returns the DECOMPOSED reward r = w_c·containment − w_d·disruption −
w_f·false_block − w_l·latency, logging each term). Build v2/rl/train.py (PPO or
DQN via stable-baselines3, fixed seeds, checkpoints to rl_checkpoints) and
v2/rl/policy_service.py (returns action + reward-component attribution +
uncertainty). When POLICY_SOURCE=rl, xpe uses the RL policy but STILL builds the
Justification Object (add rl_reason + uncertainty), and still honors safe mode /
approval / rollback; uncertain actions defer to approval. Run E11 (containment
vs disruption, false-block, deferral, convergence variance) as RL vs static.
Tests: env step returns decomposed reward; safe mode still forces suggest.
```

---

## Driving tips (same as v1)
- One workstream at a time; run its experiment before the next.
- If Claude Code tries to modify v1 files, stop it — v2 is additive + flag-gated.
- Commit + tag per workstream (`v2-w1`, `v2-w4`, …) for reproducibility.
- After each workstream, regenerate the relevant E7–E12 numbers and drop them into `V2_PAPER_BLUEPRINT.md`.
