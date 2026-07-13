# SENTINELX v2 — AI/XAI Data Contracts (EXACT shapes for v2 additions)

> The v2 counterpart to v1's `07_ai/detail/AI_CONTRACTS.md`. Only NEW or EXTENDED shapes are here; everything from v1 still applies unchanged. Attach this to every v2 backend prompt alongside the v1 contracts.

Rule (same as v1): keys are snake_case exactly as written; scores are floats in [0,1]; nothing renamed. v2 shapes EXTEND v1 shapes — they never replace them.

---

## W1 — Adversarial XAI

### Attack request / result
```python
# adversarial.run(config) -> AttackResult
AttackConfig = {
  "attack_type": str,        # "scaffolding" | "evasion"
  "target_alert_id": str | None,   # for evasion
  "target_model_version_id": str,  # for scaffolding
  "params": dict             # attack-specific knobs
}
AttackResult = {
  "attack_type": str,
  "success": bool,                 # did the explanation become misleading?
  "clean_attribution": Attribution,      # v1 shape
  "attacked_attribution": Attribution,   # v1 shape
  "clean_efm": float,
  "attacked_efm": float,
  "efm_drop": float,               # clean_efm - attacked_efm
  "attack_suspected": bool         # raised when PC collapses w/ high confidence
}
```

### Defense report
```python
# defense.report(alert_id) -> DefenseReport
DefenseReport = {
  "ensemble_agreement": float,     # LIME vs SHAP rank agreement, 0..1 (low = suspicious)
  "stability": float,              # explanation stability under probing, 0..1
  "efm": float,
  "attack_suspected": bool,
  "decision": str                  # "trust" | "flag_for_review"
}
```

### Justification Object extension
`justification["attack_suspected"]: bool` — set true when defense flags manipulation.

---

## W2 — Multi-agent

### Agent trace (stored on the narrative)
```python
AgentTrace = {
  "evidence_bundle": dict,   # Evidence Agent output (features/technique/action/correlated)
  "reasoning": {             # Reasoning Agent output
    "reasoning": str, "claimed_features": list[str], "claimed_techniques": list[str]
  },
  "coordinator": {           # Coordinator output = final
    "narrative": str, "claimed_features": list[str], "claimed_techniques": list[str],
    "removed_unsupported": list[str]   # what the coordinator stripped as hallucination
  }
}
# StoredNarrative (v1 shape) gains:
#   "explainer_mode": "single" | "multiagent"
#   "agent_trace": AgentTrace | None
```
EFM is computed on the coordinator's final `claimed_features` — identical EFM contract as v1. This is what makes E8 a clean single-vs-multi comparison.

---

## W3 — Counterfactual recourse

```python
# counterfactual.generate(alert_id) -> Recourse
Recourse = {
  "counterfactual": [        # minimal changes that flip class to BENIGN
    {"feature": str, "from": float, "to_below": float | None, "to_above": float | None}
  ],
  "contrastive_absent": list[str],   # features whose ABSENCE removes the attack label
  "validity": bool,          # did applying the counterfactual actually flip the prediction?
  "num_features_changed": int,
  "within_feasible_range": bool,
  "note": str                # human-readable
}
# Justification Object gains:  justification["recourse"]: Recourse | None
```

---

## W4 — EFM validation / study

```python
StudyStimulus = {
  "stimulus_id": str,
  "alert_id": str,
  "attribution": Attribution,       # v1 shape
  "narrative": str,
  "efm": float,                     # HIDDEN from participants in the survey pack
  "planted_low_faithfulness": bool  # ground-truth label for E10c
}
StudyResponse = {
  "stimulus_id": str,
  "participant_hash": str,          # anonymized
  "faithfulness_rating": int,       # Likert 1..5
  "trust_rating": int,              # Likert 1..5
  "ts": str
}
StudyResult = {
  "spearman_rho": float, "p_value": float,   # human rating vs EFM
  "fleiss_kappa": float,                      # inter-rater agreement
  "sensitivity": dict,   # {"alpha":[...], "lam":[...], "k":[...]} -> Kendall tau stability
  "ablation_auc": {"ana_only": float, "pc_only": float, "efm": float}
}
```

---

## W5 — Explainable RL prevention

```python
# rl env step
RLState = {                 # vector fed to the policy
  "predicted_class": str, "confidence": float,
  "risk_components": {"containment_need": float, "asset_value": float,
                      "correlation": float},
  "recent_actions": list[str]
}
RLReward = {                # DECOMPOSED — this decomposition IS the explanation
  "containment": float, "collateral_disruption": float,
  "false_block_cost": float, "latency_penalty": float,
  "total": float           # w_c*containment - w_d*disruption - w_f*false_block - w_l*latency
}
# policy inference
RLDecision = {
  "action_type": str,      # from the v1 action space
  "reward_attribution": RLReward,   # which term drove the choice (per-component values)
  "uncertainty": float,    # 0..1; high -> defer to human
  "deferred_to_human": bool
}
# Justification Object gains:
#   justification["rl_reason"]: RLReward | None
#   justification["uncertainty"]: float | None
#   justification["policy"]["source"]: "static" | "rl"
```

---

## W6 — Cross-dataset

```python
# model_versions gains a column:  "dataset": "cicids" | "unsw" | "cic_iot" | "adfa"
# experiment endpoints gain a dataset filter; metrics shape unchanged from v1, per dataset.
BaselineComparison = {      # the ADFA head-to-head vs Gaspar 2024
  "dataset": "adfa",
  "sentinelx": {"accuracy": float, "precision": float, "recall": float,
                "specificity": float, "f1": float},
  "gaspar_2024": {"accuracy": float, "precision": float, "recall": float,
                  "specificity": float, "f1": float},
  "sentinelx_adds": list[str]   # ["explainable prevention","grounded NL","EFM"]
}
```

---

## Hard rules (v2)
- Every v2 field is OPTIONAL on the base objects and defaults to null/absent when that workstream isn't built — so v1 objects stay valid.
- EFM contract is UNCHANGED across v1/v2. W1 and W2 both feed the same `efm.compute`. Do not fork EFM.
- `claimed_features` validation against `feature_names` still applies everywhere (W2 coordinator output, W1 attacked narrative).
