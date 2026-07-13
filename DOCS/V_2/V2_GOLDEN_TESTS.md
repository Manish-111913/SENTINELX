# SENTINELX v2 — Golden Tests (worked examples per workstream)

> v2 counterpart to v1's `AI_GOLDEN_TESTS.md`. Build only the tests for workstreams you build. Reuses v1 GT-1..GT-6 (still must pass). Attach to each workstream's build prompt.

---

## W1 — Adversarial XAI (GT-W1)

### GT-W1a — attack lowers EFM
Setup: take a clean alert whose narrative EFM = 0.91 (faithful). Apply the scaffolding attack so the displayed explanation points at benign features while the real model is unchanged.
Expected:
```
clean_efm      = 0.91
attacked_efm   < 0.60          # PC collapses: the cited (benign) features don't move the real model
efm_drop       > 0.30
attack_suspected = true         # PC low while detection confidence stays high
success        = true
```
Assertion: `attacked_efm < clean_efm` and `attack_suspected == true`. **This is the core W1 result** — EFM detects the manipulation.

### GT-W1b — defense reduces attack success
Setup: run the same attack with `DEFENSE_MODE=ensemble_efm`.
Expected: `ensemble_agreement` drops (LIME and SHAP disagree under attack), `decision == "flag_for_review"`, residual `success` rate lower than with defense off.
Assertion: attack success (defense on) < attack success (defense off).

### GT-W1c — no false alarms on clean traffic
Setup: run defense on 100 clean alerts.
Assertion: `attack_suspected == true` on a small fraction only (report the false-alarm rate; it must be well below the true-detection rate from GT-W1a).

---

## W2 — Multi-agent (GT-W2)

### GT-W2a — trace structure
Setup: generate a narrative with `EXPLAINER_MODE=multiagent`.
Expected: `agent_trace` has all three parts (evidence_bundle, reasoning, coordinator); `coordinator.narrative` parses; `claimed_features ⊆ feature_names`.
Assertion: three agent steps present; final claimed_features all valid.

### GT-W2b — coordinator catches hallucination
Setup: force the reasoning agent (via a test double) to claim a feature NOT in the evidence bundle.
Expected: `coordinator.removed_unsupported` contains that feature; it does NOT appear in the final `claimed_features`.
Assertion: `len(removed_unsupported) >= 1` and the bad feature is absent from final claims.

### GT-W2c — paired comparison runs
Setup: same alert, mode single then multiagent.
Expected: two StoredNarratives, same alert_id, each with its own EFM.
Assertion: both EFMs computed by the SAME efm.compute (E8 validity).

---

## W3 — Counterfactual (GT-W3)

### GT-W3a — counterfactual actually flips
Setup: DoS-Hulk alert; generate recourse; APPLY the proposed counterfactual to the flow; re-predict.
Expected:
```
recourse.validity == true        # prediction became BENIGN when the changes were applied
recourse.num_features_changed <= k
```
Assertion: applying the returned counterfactual flips the class. A counterfactual that does NOT flip is a bug (validity must be false in that case, never silently true).

### GT-W3b — feasibility
Assertion: every proposed `to_below`/`to_above` lies within the min/max range observed in training data for that feature (`within_feasible_range == true`), or is explicitly marked infeasible.

---

## W4 — EFM validation (GT-W4)

### GT-W4a — correlation math on synthetic data
Setup: 20 synthetic stimuli where you KNOW the ground truth: 10 faithful (EFM high, human rating should be high), 10 planted-unfaithful (EFM low). Feed matching synthetic human ratings.
Expected: `spearman_rho > 0.5`, `p_value < 0.05` on this clean synthetic set (real human data will be noisier — this test only checks the MATH is right).
Assertion: rho computed correctly (verify against scipy.stats.spearmanr on the same arrays).

### GT-W4b — Fleiss' kappa
Setup: 3 raters, known agreement pattern.
Assertion: kappa matches a hand-computed / scipy reference value for that pattern.

### GT-W4c — ablation separates planted
Setup: the 10 faithful vs 10 planted stimuli.
Expected: `ablation_auc.efm >= ablation_auc.ana_only` and `>= ablation_auc.pc_only` (full EFM separates at least as well as either term alone).
Assertion: full-EFM AUC is the best or tied-best separator.

---

## W5 — RL prevention (GT-W5)

### GT-W5a — reward decomposition sums
Setup: one env step with known weights and component values.
Expected: `RLReward.total == w_c*containment - w_d*collateral_disruption - w_f*false_block_cost - w_l*latency_penalty` (exact float match within 1e-6).
Assertion: recomputed total equals reported total.

### GT-W5b — uncertainty gating defers
Setup: a state where the policy's action-value uncertainty exceeds the defer threshold.
Expected: `deferred_to_human == true`; the action is NOT enforced; an approvals row is created (same path as v1 approval).
Assertion: uncertain RL action never auto-enforces.

### GT-W5c — safe mode still wins
Setup: safe mode ON, POLICY_SOURCE=rl.
Assertion: every RL action becomes SUGGEST_ONLY regardless of the policy's choice (v1 BR-3 still holds under RL).

### GT-W5d — convergence sanity
Setup: train for a small budget across >=3 seeds.
Assertion: mean episode reward increases over training (report the curve + variance); do NOT assert optimality — just a positive trend.

---

## W6 — Cross-dataset (GT-W6)

### GT-W6a — loader feature counts
Assertion: UNSW loader yields its expected feature count after encoding; ADFA loader yields ~150 features (TF-IDF bigram + chi²), matching the base paper.

### GT-W6b — pipeline dataset-agnostic
Setup: run detection→explain→xpe→narrate→EFM on a UNSW alert.
Assertion: all v1 golden-test shapes (GT-1..GT-3) hold unchanged on UNSW — proving the downstream pipeline didn't hardcode CICIDS.

### GT-W6c — baseline comparison populated
Assertion: `BaselineComparison` for ADFA has all five metrics for both SENTINELX and gaspar_2024, and `sentinelx_adds` lists the three v1 contributions.

---

## How to use
Put these in `tests/test_v2_golden.py`, grouped by workstream. Run a workstream's tests before building its frontend screen or running its experiment. **GT-W1a (attack lowers EFM) and GT-W4a (correlation math) are the two that guard your v2 novelty most** — never skip them.
