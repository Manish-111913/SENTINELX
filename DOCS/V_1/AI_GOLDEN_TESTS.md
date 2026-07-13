# SENTINELX — AI Golden Tests (worked examples to verify correctness)

> Concrete numeric examples. If your implementation reproduces these, the AI math is correct. If not, you have a bug. Turn each into an automated test. Attach to P3 (explain), P4 (xpe), P6 (narrate+EFM).

---

## GT-1 — Attribution shape
Given a flow classified `DoS-Hulk`, confidence 0.94, k=3, `explain.attribute` must return:
```json
{
  "method": "shap", "base_value": 0.12, "predicted_class": "DoS-Hulk",
  "top_features": [
    {"feature": "Flow Bytes/s",          "value": 918273.0, "contribution": 0.31},
    {"feature": "Fwd Packet Length Std",  "value": 412.0,    "contribution": 0.22},
    {"feature": "SYN Flag Count",         "value": 1.0,      "contribution": 0.15}
  ]
}
```
Assertions: `len(top_features)==k`; sorted by `abs(contribution)` desc; every `feature` ∈ feature_names.

## GT-2 — Perturbation / PC building block
Remove `["Flow Bytes/s","Fwd Packet Length Std","SYN Flag Count"]` from the flow, re-predict.
Suppose new prediction: `BENIGN`, confidence 0.61.
```json
{"original":{"predicted_class":"DoS-Hulk","confidence":0.94},
 "perturbed":{"predicted_class":"BENIGN","confidence":0.61},
 "changed": true, "confidence_drop": 0.33,
 "features_perturbed":["Flow Bytes/s","Fwd Packet Length Std","SYN Flag Count"]}
```
Assertion: `changed == (original.class != perturbed.class)`.

## GT-3 — EFM, fully worked (THE key test)
Inputs:
- true_top_k (from GT-1) = `["Flow Bytes/s","Fwd Packet Length Std","SYN Flag Count"]`
- provided_features (all features shown to the LLM) = the same 3 (k=3 case)
- Narrative claimed_features = `["Flow Bytes/s","Fwd Packet Length Std","Packet Rate"]`
  - Note: "Packet Rate" is NOT in provided_features → a hallucination.
- Perturbation of the CLAIMED-and-valid features (`Flow Bytes/s`,`Fwd Packet Length Std`):
  removing them flips the prediction → both are "load-bearing" → PC counts them.
  (For a claimed feature not in the model / not valid, it can't be perturbed → counts against PC.)

Compute (alpha=0.5, lam=0.5, k=3):
```
claimed = {Flow Bytes/s, Fwd Packet Length Std, Packet Rate}   (3)
valid_claimed = {Flow Bytes/s, Fwd Packet Length Std}          (2 in provided)
hallucinated = {Packet Rate}                                    (1)
hallucination_rate = 1/3 = 0.333

true_topk = {Flow Bytes/s, Fwd Packet Length Std, SYN Flag Count}  (3)
claimed ∩ true_topk = {Flow Bytes/s, Fwd Packet Length Std}        (2)
ANA = 2/3 = 0.667
ANA_pen = max(0, 0.667 - 0.5*0.333) = max(0, 0.667 - 0.167) = 0.500

PC: of the claimed features, how many are load-bearing when perturbed?
  Perturb the 2 valid claimed features together -> prediction flips -> they are load-bearing.
  We score PC over CLAIMED features: 2 of 3 claimed are load-bearing
  (Packet Rate can't move the model -> not load-bearing).
  PC = 2/3 = 0.667

EFM = 0.5*ANA_pen + 0.5*PC = 0.5*0.500 + 0.5*0.667 = 0.250 + 0.333 = 0.583
```
Result:
```json
{"ana":0.667,"ana_penalized":0.500,"hallucination_rate":0.333,
 "pc":0.667,"efm":0.583,"flagged": true}   // if EFM_THRESHOLD=0.6, 0.583<0.6 -> flagged
```
**Your efm.compute MUST return efm≈0.583 (±0.001) for these inputs.** This single test catches almost every EFM bug.

### GT-3b — a faithful narrative (sanity high case)
claimed_features = exactly true_top_k, no hallucination, all load-bearing:
```
ANA = 3/3 = 1.0 ; hallucination_rate = 0 ; ANA_pen = 1.0 ; PC = 3/3 = 1.0
EFM = 0.5*1.0 + 0.5*1.0 = 1.0 -> flagged=false
```

## GT-4 — Justification Object completeness
For a High-risk DoS alert in approval mode, `xpe.build_justification` must yield an object where:
- `action_type == "BLOCK_IP"`, `target` is the src IP,
- `risk_band == "High"` when 0.7 <= risk < 0.85 (define bands: Low<0.3, 0.3<=Med<0.7, 0.7<=High<0.85, Critical>=0.85),
- `policy.autonomy == "approval_required"`,
- `rollback.reversible == true`, `rollback.restore_action == "UNBLOCK_IP"`,
- `human.required == true`,
- `narrative == null` initially, filled after narrate.
Assertion: no action executes while `narrative`/`faithfulness` unset AND autonomy=autonomous but efm not yet computed — such actions must wait or be gated to approval (BR-2).

## GT-5 — EFM gate forces approval (BR-2)
Given an autonomous-policy action whose narrative computes EFM=0.42 (< threshold 0.6):
- `flagged == true`,
- the action's `human.required` flips to `true` (forced to approval),
- an approvals row is created,
- nothing is enforced until a human approves.
Assertion: a low-EFM autonomous action never reaches the enforcer automatically.

## GT-6 — Fallback on LLM failure
Simulate the LLM returning invalid JSON twice:
- narrate returns the deterministic fallback template,
- `flagged == true`, `llm_provider`/`model_name` still recorded,
- the pipeline does NOT crash; the alert/action still exist and are visible.

---

## How to use these
Put GT-1..GT-6 in `tests/test_ai_golden.py`. Run after building each AI service. If GT-3 passes, your novelty (EFM) is implemented correctly — that's the one to guard most.
