# W3 — Counterfactual & Contrastive Recourse

> Deepens v1's L1+ (optional counterfactual). Anchored in Wachter et al. 2017 (counterfactuals), Dhurandhar et al. 2018 (CEM), and the 2025 "shift from attribution to actionable recourse" observation. Lower-risk; fits as a paper section.

---

## 1. Research question
SHAP/LIME say *which* features mattered. Analysts also need *what would have to change* for the decision to differ. Can SENTINELX provide **minimal counterfactual recourse** tied to a prevention decision, and is it more actionable than attribution alone?

## 2. Two explanation forms to add
- **Counterfactual (Wachter):** the minimal change to the flow's features that flips the class to BENIGN — "this would be benign if Flow Bytes/s < X and SYN count < Y." Answers *what to change*.
- **Contrastive / pertinent negatives (CEM):** which features, if **absent**, would remove the attack classification — pairs naturally with the base paper's "features that mislead the model" finding.

## 3. Method (reuses v1 machinery — cheap to build)
- Counterfactuals via the v1 perturbation/search engine: constrained search for the smallest feature delta (L1/L0-sparse) that crosses the decision boundary, respecting feasibility (don't propose impossible flow values).
- Optional: use DiCE (Diverse Counterfactual Explanations) library for multiple, diverse counterfactuals.
- Feasibility constraints: only perturb actionable/plausible features; bound to realistic ranges from training data.

## 4. Integration with the Justification Object (the C1 tie-in)
Add a `recourse` field to the Justification Object:
```json
"recourse": {
  "counterfactual": [{"feature":"Flow Bytes/s","from":918273,"to_below":50000}],
  "contrastive_absent": ["SYN Flag Count"],
  "note": "Had these held, no BLOCK_IP would have triggered."
}
```
This makes the *prevention* decision counterfactually explainable — a natural, novel extension of C1 (not just "why blocked" but "what would have avoided the block").

## 5. What to build
- `v2/explain/counterfactual.py` — sparse boundary search (+ optional DiCE).
- `v2/explain/contrastive.py` — pertinent-negative search.
- Extend `xpe.py` to attach `recourse` to the Justification Object.
- Frontend: a "What would change this?" panel on the alert/action detail.

## 6. Experiments (E9)
- **E9a Validity:** % of counterfactuals that actually flip the prediction when applied.
- **E9b Sparsity/feasibility:** avg #features changed; % within realistic ranges.
- **E9c Actionability (human, folds into W4):** analysts rate recourse vs SHAP-only for "I know what to do next."

## 7. Limitations
- Counterfactuals on network flows can be physically implausible; feasibility constraints are essential and imperfect — state this.
- Multiple valid counterfactuals exist; report diversity, don't claim uniqueness.

## 8. Why publishable (as a section or short paper)
Moves the base-paper lineage from passive attribution to **actionable recourse bound to a prevention action** — the exact shift the 2025 reviews call for.
