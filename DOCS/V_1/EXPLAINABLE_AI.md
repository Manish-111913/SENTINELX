# SENTINELX — Explainable AI Documentation

> Document 7. This is where your novelty lives. Read it most carefully.

---

## 1. Three layers of explanation
| Layer | Question answered | Method | Where |
|---|---|---|---|
| L1 Attribution | *Why was this flow flagged?* | SHAP (primary), LIME (on demand) | detection stage |
| L2 Prevention (C1) | *Why was this action taken, and can it be undone?* | Justification Object | XPE stage |
| L3 Narrative (C2) | *What does this mean, in words a human can act on?* | grounded LLM + RAG | async worker |
| — Certification (C3) | *Is the narrative honest?* | EFM | after L3 |

The base paper only has L1. L2, L3, and the C3 certification are new.

---

## 2. L1 — Attribution (continuity with baseline)
- **SHAP TreeExplainer** on XGBoost → exact Shapley values, fast. Store top-k (k=10, matching base paper) as the attribution object.
- **LIME** available per-alert for the LIME-vs-SHAP comparison the base paper cared about (and for E2). Use `LimeTabularExplainer`.
- **Perturbation validation** (reproduce base paper): remove/replace top-k features, re-run detection, measure prediction change. This is E2 and also a building block of EFM's PC term.

Output object:
```json
{"method":"shap","base_value":0.12,
 "top_features":[{"feature":"Flow Bytes/s","value":918273,"contribution":0.31}, ...]}
```

## 3. L2 — Explainable Prevention Engine (C1)
The gap: IPS actions are black boxes. Fix: **no action executes without a Justification Object** that links the action to the evidence that caused it.

### 3.1 Risk score (transparent, not a black box itself — deliberately)
```
risk = w1·confidence + w2·technique_severity + w3·asset_value + w4·correlation_weight
```
All weights are visible/configurable by admin. **We keep risk scoring interpretable on purpose** — it would be self-defeating to make the "explainable prevention" decision itself opaque. State this design choice in the paper; it's a point in your favor.

### 3.2 Action selection
XPE matches (predicted_class, risk band) against `policies`. Each policy names an `action_type`, an `autonomy` level, and whether it's `reversible`.

### 3.3 Justification Object
Built before execution (schema in Blueprint). Contains: trigger (model+class+confidence), evidence (top SHAP features + ATT&CK technique + IOCs), policy, risk, rollback plan, and later the narrative + EFM. This object is:
- shown in the UI,
- written to `actions.justification_json`,
- logged immutably.

### 3.4 Rollback binding
Each action stores its inverse (`BLOCK_IP`→`UNBLOCK_IP`, etc.) and a TTL. Reversibility is a first-class field. Irreversible actions always require approval (BR-4). Rollback is one click and is itself audited.

### 3.5 Autonomy & safe mode
`suggest` | `approval_required` | `autonomous`, overridable globally by safe mode. Evaluate autonomy levels separately in the paper (E4) — e.g., precision of autonomous actions vs approval-gated.

## 4. L3 — Grounded Natural-Language Explanation (C2)
See AI_MODELS §3. Key points for the XAI chapter:
- The narrative is a **translation** of L1+L2, not new reasoning.
- Two audiences: **analyst** (feature-level, technique-level, next step) and **executive** (impact + what was done, no jargon).
- Constrained JSON output including `claimed_features`/`claimed_techniques` so it is checkable.

## 5. C3 — Explanation Faithfulness Metric (the novel metric)

### 5.1 Definition (repeat from Blueprint, with implementation detail)
```
ANA = |claimed_features ∩ true_top_k| / |true_top_k|
hallucination_rate = |claimed_features \ provided_features| / |claimed_features|
ANA_pen = max(0, ANA − λ·hallucination_rate)          # λ≈0.5
PC = fraction of cited features whose perturbation flips/degrades the prediction
EFM = α·ANA_pen + (1−α)·PC                              # α≈0.5
```

### 5.2 Computing PC (reuses base paper machinery)
For the features the narrative *cited*, zero/replace them in the flow vector, re-predict. If confidence drops below threshold or class flips → those features were load-bearing → the narrative was pointing at real drivers. Aggregate across cited features.

### 5.3 Interpreting EFM
- EFM ≈ 1: narrative faithfully reflects both the attribution and the model's actual sensitivity.
- Low ANA: LLM talked about the wrong features (or made some up).
- Low PC: LLM cited features that don't actually move the model → plausible-sounding but hollow explanation.
- **Gate:** EFM < τ ⇒ flag narrative, force approval, surface a "low-confidence explanation" badge in UI.

### 5.4 Why EFM is a contribution, stated defensively
- It's the first metric (to our knowledge, per the surveys) that binds a *generated security narrative* to the *numeric attribution* AND to *model sensitivity* (via perturbation).
- It's model-agnostic and cheap (PC reuses perturbation you already do).
- We report its sensitivity to α, λ, k and acknowledge it is proposed, not yet standardized (threats-to-validity).

## 6. Counterfactual explanations (nice-to-have, strengthens paper)
Optional L1+ extension: "the flow would have been classified BENIGN if Flow Bytes/s were below X." Implement via the perturbation search you already have. If time permits, add as a secondary explanation type and a bonus experiment. Not required for the minimum viable paper.

## 7. Evaluation summary (maps to experiments)
- E2: L1 fidelity (perturbation) — reproduces + extends base paper.
- E3: L3 faithfulness (EFM) — new.
- E4: L2 correctness (valid justification, rollback success) — new.
- E5: human study — does L3 reduce time-to-decision / raise trust vs L1-only (base paper's survey extended to prevention).
