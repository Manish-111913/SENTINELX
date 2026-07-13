# SENTINELX v2 — BUILD ORDER (follow this top to bottom)

> v2 counterpart to `BUILD_ORDER_MASTER.md`. Start here only AFTER v1 Phases 0–10 are done and v1 experiments pass. v2 is a MENU — you do NOT build all of it. Pick your path in Phase A, then follow only those workstreams.

Legend: 📄 = attach to the AI prompt · ▶ = paste this prompt · ✅ = done when

---

## PHASE A — Decide your path (no code)
- [ ] Read `V2/00_overview/00_README_V2.md`.
- [ ] Pick ONE path (README §3):
  - **Path 1 — strengthen the v1 paper:** do W4 → W6 → W3.
  - **Path 2 — second paper (adversarial):** do W1 (+ W6 for generalization; W4 helps since EFM-as-detector wants validated EFM).
  - **Path 3 — second paper (RL):** do W5 (+ W6).
- ✅ You can name which workstreams you're building and why.

## PHASE B — v2 setup (all paths)
- [ ] ▶ v2 setup prompt · 📄 `V2/08_integration/V2_INTEGRATION.md`, `V2/11_detail/V2_AI_CONTRACTS.md`, `V2/11_detail/V2_ENV_SETUP.md`
- [ ] Confirm all v2 config flags default to v1 behavior (v1 still runs unchanged).
- [ ] Run the additive migration; `pip install` v2 deps for your path; `pip freeze > requirements.lock`.
- ✅ v1 still works with all v2 flags off; v2 package skeleton + DB fields exist.

---

## Then follow ONLY your path's workstreams.

### W4 — EFM validation  (Path 1; helps Path 2)
- [ ] ▶ W4 prompt · 📄 `V2/05_efm_validation/W4_EFM_VALIDATION.md`, v1 `08_xai/EXPLAINABLE_AI.md`, `V2/11_detail/V2_AI_CONTRACTS.md`, `V2/11_detail/V2_GOLDEN_TESTS.md`, `V2/11_detail/V2_ENV_SETUP.md`
- [ ] Verify **GT-W4a, GT-W4b, GT-W4c**.
- [ ] Build study console screen · ▶ V2-S4 · 📄 `V2/10_prompts/PROMPTS_V2_FRONTEND.md`
- [ ] Run **E10** (human study + sensitivity + ablation).
- ✅ Spearman ρ + κ computed; EFM shown to track human judgment. (This validates C3 — highest-value v2 result.)

### W6 — Cross-dataset  (all paths)
- [ ] ▶ W6 prompt · 📄 `V2/07_cross_dataset/W6_CROSS_DATASET.md`, v1 `07_ai/AI_MODELS.md`, `V2/11_detail/V2_AI_CONTRACTS.md`, `V2/11_detail/V2_ENV_SETUP.md`, `V2/11_detail/V2_GOLDEN_TESTS.md`
- [ ] Verify **GT-W6a, GT-W6b, GT-W6c**.
- [ ] Build dataset switcher screen · ▶ V2-S6.
- [ ] Run **E12** per dataset + the ADFA head-to-head vs Gaspar 2024.
- ✅ C1/C2/C3 reproduced on ≥1 extra dataset; baseline comparison table populated.

### W3 — Counterfactual recourse  (Path 1)
- [ ] ▶ W3 prompt · 📄 `V2/04_counterfactual/W3_COUNTERFACTUAL.md`, v1 `08_xai/EXPLAINABLE_AI.md`, v1 `10_ips/IPS.md`, `V2/11_detail/V2_AI_CONTRACTS.md`, `V2/11_detail/V2_GOLDEN_TESTS.md`
- [ ] Verify **GT-W3a, GT-W3b**.
- [ ] Build recourse panel · ▶ V2-S3.
- [ ] Run **E9**.
- ✅ Counterfactuals flip the prediction when applied; recourse attached to the Justification Object.

### W1 — Adversarial XAI + defense  (Path 2 spine)
- [ ] ▶ W1 prompt · 📄 `V2/02_adversarial_xai/W1_ADVERSARIAL_XAI.md`, v1 `08_xai/EXPLAINABLE_AI.md`, `V2/11_detail/V2_AI_CONTRACTS.md`, `V2/11_detail/V2_GOLDEN_TESTS.md`, `V2/11_detail/V2_ENV_SETUP.md`
- [ ] Verify **GT-W1a (attack lowers EFM — the core result), GT-W1b, GT-W1c**.
- [ ] Build Adversarial Lab · ▶ V2-S1.
- [ ] Run **E7** (attack success; EFM-as-detector AUC; ensemble vs single; residual with defense).
- ✅ Attack fools clean explanations; EFM detects it; ensemble+gate defense reduces success.

### W2 — Multi-agent  (Flagship option)
- [ ] ▶ W2 prompt · 📄 `V2/03_multiagent/W2_MULTIAGENT.md`, v1 `07_ai/AI_MODELS.md`, v1 `07_ai/detail/LLM_PROMPTS.md` (multi-agent prompts already there), `V2/11_detail/V2_AI_CONTRACTS.md`, `V2/11_detail/V2_GOLDEN_TESTS.md`
- [ ] Verify **GT-W2a, GT-W2b, GT-W2c**.
- [ ] Build Agent Trace view · ▶ V2-S2.
- [ ] Run **E8** (paired single-vs-multiagent EFM).
- ✅ Multi-agent narratives produced with trace; single-vs-multi EFM comparison recorded (report even if multi doesn't win).

### W5 — Explainable RL prevention  (Path 3 spine)
- [ ] ▶ W5 prompt · 📄 `V2/06_rl_prevention/W5_RL_PREVENTION.md`, v1 `10_ips/IPS.md`, `V2/11_detail/V2_AI_CONTRACTS.md`, `V2/11_detail/V2_GOLDEN_TESTS.md`, `V2/11_detail/V2_ENV_SETUP.md`
- [ ] Verify **GT-W5a, GT-W5b, GT-W5c, GT-W5d**.
- [ ] Build RL panel · ▶ V2-S5.
- [ ] Run **E11** (RL vs static: containment/disruption/false-block/deferral/convergence).
- ✅ RL policy chooses actions with reward-decomposition explanations; still honors safe mode/approval/rollback; beats or matches static (report honestly).

---

## PHASE Z — Write the v2 paper
- [ ] Drop E7–E12 numbers into `V2/01_research/V2_PAPER_BLUEPRINT.md`.
- [ ] Choose Route A (strengthen v1) or Route B (second paper) per that doc.
- [ ] Screenshots from the v2 screens you built.
- ✅ v2 paper draft (or strengthened v1 paper) with real, paired-comparison results.

---

## v2 document map
```
v2 overview:     V2/00_overview/00_README_V2
v2 research:     V2/01_research/{V2_LITERATURE_AND_GAPS, V2_PAPER_BLUEPRINT}
v2 workstreams:  V2/02..07/  (W1 adversarial, W2 multiagent, W3 counterfactual,
                              W4 efm-validation, W5 rl, W6 cross-dataset)
v2 integration:  V2/08_integration/V2_INTEGRATION
v2 experiments:  V2/09_experiments/V2_EXPERIMENTS  (E7–E12)
v2 prompts:      V2/10_prompts/{PROMPTS_V2_CLAUDECODE, PROMPTS_V2_FRONTEND}
v2 AI detail:    V2/11_detail/{V2_AI_CONTRACTS, V2_GOLDEN_TESTS, V2_ENV_SETUP}
this checklist:  V2/BUILD_ORDER_V2.md  <-- you are here
(LLM prompts for W2 live in v1's 07_ai/detail/LLM_PROMPTS.md — not duplicated)
```

## Three rules (same as v1)
1. **v2 is additive + flag-gated.** If Claude Code edits v1 logic, stop it.
2. **Golden tests before frontend/experiment.** GT-W1a and GT-W4a guard your v2 novelty.
3. **Contracts are truth.** Correct any invented shape against `V2_AI_CONTRACTS.md`.
