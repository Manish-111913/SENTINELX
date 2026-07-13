# W1 — Adversarial Robustness of Explanations

> Deepens v1's L1 (SHAP/LIME) and C3 (EFM). The strongest standalone sequel. Anchored in Slack et al. 2020 (Fooling LIME/SHAP), SHLIME 2025 (ensemble defense), and the 2025 "explanation-as-attack-surface" review.

---

## 1. The research question
Can an adversary manipulate SENTINELX so that a genuinely malicious flow (or a biased detection model) produces an **innocuous SHAP/LIME explanation and narrative**, hiding the true decision logic? And can **EFM + an explainer ensemble** detect and blunt that manipulation?

This matters uniquely for SENTINELX: v1's whole thesis is *explainable prevention*. If the explanation can be faked, the prevention justification is compromised. Showing this, then defending it, is a complete arc.

## 2. Threat model (state precisely — reviewers require it)
- **Attacker goal:** cause a misleading explanation while (a) the flow is malicious, or (b) the model is biased on a sensitive feature — without the analyst noticing.
- **Attacker capability (two tiers, evaluate both):**
  - T1 *Model-side (scaffolding, Slack et al.):* attacker controls/poisons the deployed detection model; wraps it so it behaves normally on real inputs but returns benign-looking behavior on the perturbation samples LIME/SHAP generate (which are out-of-distribution). Result: honest-looking explanations for a biased model.
  - T2 *Input-side (explanation-guided evasion):* attacker perturbs the flow to shift SHAP mass onto innocuous features while keeping the attack effective.
- **Attacker knowledge:** access to the explanation endpoint (as in Slack et al.); does NOT need the analyst's approval.
- **Defender (SENTINELX):** has both LIME and SHAP, has EFM, has perturbation machinery from v1.

## 3. Attack implementation
### 3.1 T1 — Scaffolding attack
- Train an OOD detector `is_OOD(x)` that distinguishes real flows from the synthetic perturbation samples LIME/SHAP create.
- Build a scaffolded model: on real inputs → biased/malicious behavior; on OOD (perturbation) inputs → an innocuous "display" model that yields the desired benign explanation.
- Reproduce on your CICIDS pipeline the effect Slack et al. showed on COMPAS.

### 3.2 T2 — Explanation-guided evasion
- Use gradient/perturbation search to find flow modifications that (i) preserve attack semantics as much as possible and (ii) move top-k SHAP mass to benign features. Measure how far attribution can be steered.

## 4. Defense (this is your positive contribution)
1. **Explainer ensemble (SHLIME-style):** combine LIME + SHAP; the two have complementary OOD vulnerabilities, so disagreement between them is a manipulation signal. Normalize (SHAP∈[0,1], LIME unbounded → rank-based agreement).
2. **EFM as an attack detector:** under a successful scaffolding attack, the narrative's cited features won't survive perturbation on the *real* model → **PC (perturbation consistency) collapses → EFM drops.** So EFM, built in v1 for honesty, doubles as a manipulation alarm. This is the elegant, novel twist.
3. **Explanation-stability monitoring:** repeat explanations under small probes; high instability = suspicious (Ghorbani et al. idea).
4. **EFM-gate hardening:** any explanation below τ under probing forces human review (already in v1 via BR-2 — now repurposed as a security control).

## 5. What to build (on top of v1)
- `v2/adversarial/scaffolding.py` — OOD detector + scaffolded model wrapper.
- `v2/adversarial/evasion.py` — explanation-guided perturbation search.
- `v2/defense/ensemble_explainer.py` — LIME+SHAP agreement + disagreement score.
- `v2/defense/stability_monitor.py` — explanation-stability probing.
- Wire EFM to emit an **attack-suspected** flag when PC collapses while detection confidence stays high.
- New endpoints: `/v2/adversarial/run` (researcher), `/v2/defense/report`.

## 6. Experiments (E7 — see V2_EXPERIMENTS)
- **E7a Attack success:** % of biased/malicious cases where the attack yields an innocuous explanation (baseline, no defense).
- **E7b Detection by EFM:** distribution of EFM under attack vs clean; ROC of "EFM < τ ⇒ attacked."
- **E7c Ensemble robustness:** attack success vs LIME-only, SHAP-only, ensemble.
- **E7d Recovery:** with full defense (ensemble + EFM-gate + stability), residual attack success.

## 7. Metrics
Attack success rate; EFM AUC as attack detector; explanation-agreement (LIME vs SHAP rank correlation) clean vs attacked; false-alarm rate of the defense on clean traffic.

## 8. Limitations to state
- T1 assumes attacker controls the model (supply-chain / poisoning) — realistic but strong; scope it.
- Defense raises compute (two explainers + probing) — report the overhead (ties to v1's E6 latency).
- EFM-as-detector is a *correlational* signal, not a proof of manipulation — say so.

## 9. Why publishable
Turns v1's own explanation layer into a studied attack surface and shows the v1 metric (EFM) has a second life as a defense — a tidy, novel, falsifiable story grounded in the most-cited paper in this niche.
