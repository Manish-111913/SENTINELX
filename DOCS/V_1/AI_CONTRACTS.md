# SENTINELX — AI/XAI Data Contracts (EXACT shapes)

> The single most important doc for making the AI parts work. Every AI/XAI service must produce and consume these EXACT shapes. The frontend, the database, and the EFM all depend on these keys. Do not rename a key. If Claude Code proposes a different shape, correct it to match this.

Attach this to EVERY backend AI prompt (P2–P6 in v1, all W-prompts in v2).

---

## 1. Feature vector (internal)
```python
# preprocess.transform(flow: dict) -> FeatureVector
FeatureVector = dict  # {feature_name: float}, ORDER matters, matches feature_names.json
# Always accompanied by:
feature_names: list[str]   # loaded from ml/artifacts/feature_names.json
```
Rule: SHAP, LIME, perturbation, counterfactuals ALL use `feature_names` order. Never reorder.

## 2. Detection result
```python
# detection.predict(vec: FeatureVector) -> DetectionResult
DetectionResult = {
  "predicted_class": str,        # e.g. "DoS-Hulk" | "BENIGN"
  "confidence": float,           # 0..1, probability of predicted_class
  "proba": dict,                 # {class_name: prob}, sums to 1
  "model": str,                  # "xgboost" | "mlp"
  "model_version_id": str
}
```

## 3. Attribution object (L1 — SHAP/LIME)
```python
# explain.attribute(vec, method="shap"|"lime", k=10) -> Attribution
Attribution = {
  "method": str,                 # "shap" | "lime"
  "base_value": float,           # SHAP base / LIME intercept
  "top_features": [              # EXACTLY k items, sorted by |contribution| desc
    {
      "feature": str,            # must be a name in feature_names
      "value": float,            # the flow's actual value for this feature
      "contribution": float      # signed; + pushes toward predicted_class
    }
  ],
  "predicted_class": str,        # echoed from DetectionResult
  "model_version_id": str
}
```
Frontend `ShapBars` reads `top_features[].feature/value/contribution` EXACTLY.

## 4. Perturbation result (E2 / PC term of EFM)
```python
# explain.perturb(alert_id, features: list[str], mode="remove"|"replace") -> PerturbResult
PerturbResult = {
  "original": {"predicted_class": str, "confidence": float},
  "perturbed": {"predicted_class": str, "confidence": float},
  "changed": bool,               # did predicted_class flip?
  "confidence_drop": float,      # original.confidence - perturbed.confidence
  "features_perturbed": list[str]
}
```

## 5. Retrieved threat context (RAG for C2)
```python
# rag.retrieve(technique_id: str, predicted_class: str) -> list[TechniqueDoc]
TechniqueDoc = {
  "technique_id": str,           # "T1498"
  "name": str,
  "tactic": str,
  "severity": float,             # 0..1
  "description": str,
  "mitigation": str
}
```

## 6. Justification Object (C1 — the central artifact)
```python
# xpe.build_justification(alert, attribution, risk, policy, techniques) -> Justification
Justification = {
  "action_id": str,
  "alert_id": str,
  "action_type": str,            # BLOCK_IP | RATE_LIMIT | ISOLATE_HOST | LOCK_ACCOUNT
                                 # | TERMINATE_SESSION | QUARANTINE | SUGGEST_ONLY
  "target": str,                 # e.g. IP
  "risk_score": float,           # 0..1
  "risk_band": str,              # Low | Medium | High | Critical
  "trigger": {
    "detection_model": str,
    "predicted_class": str,
    "confidence": float
  },
  "evidence": {
    "top_features": list,        # same shape as Attribution.top_features
    "attack_technique": str,     # "T1498 Network Denial of Service"
    "iocs": list[str]
  },
  "policy": {"rule_id": str, "autonomy": str},   # suggest|approval_required|autonomous
  "narrative": str | None,       # filled async by narrate
  "faithfulness": {"efm": float | None, "flagged": bool},
  "rollback": {"reversible": bool, "restore_action": str | None, "ttl_seconds": int | None},
  "human": {"required": bool, "decided_by": str | None, "decided_at": str | None},
  # v2 optional additions (only if that workstream built):
  "recourse": dict | None,       # W3
  "rl_reason": dict | None,      # W5
  "uncertainty": float | None,   # W5
  "attack_suspected": bool | None # W1
}
```

## 7. Narrative I/O (C2) — THE critical contract
```python
# narrate.generate(attribution, detection, techniques, action, audience) -> NarrativeResult
# The LLM MUST return this exact JSON (see LLM_PROMPTS.md for the prompt that enforces it):
NarrativeResult = {
  "narrative": str,                 # human-readable, audience-tailored
  "claimed_features": list[str],    # feature names the narrative relied on
  "claimed_techniques": list[str]   # technique ids the narrative relied on
}
# Wrapper adds:
StoredNarrative = {
  **NarrativeResult,
  "audience": str,                  # analyst | exec
  "llm_provider": str, "model_name": str,
  "efm_ana": float, "efm_pc": float, "efm": float, "flagged": bool
}
```
CRITICAL: if the LLM returns anything that isn't parseable as `NarrativeResult`, retry once with a stricter instruction, then fall back to a template narrative and set `flagged=true`. Never let a parse failure crash the pipeline.

## 8. EFM I/O (C3)
```python
# efm.compute(narrative_result, attribution, provided_features, perturb_fn,
#             alpha=0.5, lam=0.5, k=10) -> EFMResult
EFMResult = {
  "ana": float,        # |claimed ∩ true_topk| / |true_topk|
  "ana_penalized": float,  # ana - lam * hallucination_rate  (>=0)
  "hallucination_rate": float,  # |claimed \ provided| / |claimed|
  "pc": float,         # fraction of claimed features whose perturbation flips/degrades
  "efm": float,        # alpha*ana_penalized + (1-alpha)*pc
  "flagged": bool      # efm < EFM_THRESHOLD
}
```
See AI_GOLDEN_TESTS.md for a worked numeric example you must reproduce.

## 9. WebSocket event (frontend live feed)
```python
WSEvent = {
  "type": str,          # "new_alert" | "new_pending_action" | "action_applied"
                        # | "action_rolled_back" | "narrative_ready"
  "payload": dict       # the relevant object (Alert/Justification/StoredNarrative)
}
```

## 10. Hard rules
- Keys are snake_case, exactly as above.
- All probabilities/scores are floats in [0,1].
- `top_features` length == k everywhere (pad/truncate consistently).
- `claimed_features` values MUST be validated against `feature_names`; anything not in it counts as a hallucination in EFM.
- Timestamps are ISO-8601 strings (UTC).
