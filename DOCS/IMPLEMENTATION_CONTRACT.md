# SENTINELX — Implementation Contract (Algorithms, Defaults, Edge Cases, Failures)

> Add to `DOCS/V_1/`. **Attach this to EVERY backend prompt (P2–P8) alongside `AI_CONTRACTS.md`.**
>
> `AI_CONTRACTS.md` fixes the *data shapes* (keys, types). This doc fixes the *decisions*: the exact algorithms, the default hyperparameters (with justification, so you can defend them to a reviewer), how every edge case resolves, and what happens on failure. Where this doc gives a number, the coding tool must use it and must NOT invent an alternative. Where it says "config", it is an env/`config.py` value with the stated default.
>
> Rule for the AI tool: *if a computation is ambiguous, do exactly what this document says. Do not improvise the math on any novelty module (EFM, risk, XPE, perturbation).*

---

## 0. Hyperparameter reference (single source of truth — copy into `config.py`)

| Name | Default | Where used | Justification (for the paper) |
|---|---|---|---|
| `TOP_K` | 10 | SHAP/LIME/perturbation/EFM | Matches base paper (Gaspar 2024) k=10 → direct continuity. |
| `DETECT_THRESHOLD_DEFAULT` | 0.5 | detection → alert | Standard; overridden per class below. |
| `DETECT_THRESHOLD_PER_CLASS` | see §1.2 | detection → alert | Tuned on validation for recall on attack classes. |
| `PERTURB_BASELINE` | `"train_mean"` | perturbation, PC | Mean-imputation is the standard ERASER-style masking; deterministic and cheap. Alternatives (`zero`, `resample`) reported as ablation. |
| `PERTURB_FLIP_MODE` | `"class_or_confdrop"` | perturbation, PC | A perturbation "succeeds" if predicted class changes OR confidence for original class drops ≥ `PERTURB_CONF_DROP`. |
| `PERTURB_CONF_DROP` | 0.20 | PC | A 20-point confidence drop is a meaningful degradation without requiring a full flip; report sensitivity. |
| `EFM_ALPHA` (α) | 0.5 | EFM | Equal weight to narrative-attribution alignment (ANA) and model-sensitivity (PC); report α∈{0.3,0.5,0.7} sweep. |
| `EFM_LAMBDA` (λ) | 0.5 | ANA penalty | Each hallucinated feature costs half its share; report λ sweep. |
| `EFM_THRESHOLD` (τ) | 0.60 | EFM gate | Below this, narrative is flagged + action forced to approval. Calibrate on a labeled narrative set in E3; 0.60 is the starting value. |
| `RISK_WEIGHTS` w1..w4 | 0.40, 0.25, 0.20, 0.15 | risk score | Confidence dominates; technique severity next; asset value and correlation are contextual modifiers. All admin-visible. Report a sensitivity table. |
| `RISK_BANDS` | L<0.30, M<0.60, H<0.85, C≥0.85 | XPE policy match | Four bands matching the abstract's Low/Med/High/Critical. |
| `CORR_WINDOW_SECONDS` | 300 | correlation | 5-minute window groups bursty activity from one source without over-merging. |
| `ACTION_TTL_SECONDS` | 3600 | rollback | Temporary blocks auto-expire in 1h; permanent actions set TTL=null. |
| `LLM_TEMPERATURE` | 0.0 | narration | Determinism → reproducible narratives + stable EFM. |
| `LLM_TIMEOUT_SECONDS` | 30 | narration | Local 8B model budget; see failure behavior §6. |
| `SHAP_TIMEOUT_MS` | 2000 | explain | TreeExplainer is ms-fast; timeout guards pathological cases. |
| `RANDOM_SEED` | 42 | everywhere stochastic | One seed for all splits/LIME/SMOTE → reproducibility. |

> Every number above must appear in `config.py` with these defaults and be logged into the `model_versions.metrics_json` / experiment record so the paper can cite the exact configuration.

---

## 1. Detection → alert

### 1.1 Predict
`detection.predict(vec)` returns `DetectionResult` (shape in AI_CONTRACTS §2). Confidence = probability of `predicted_class`.

### 1.2 Alerting rule (exact)
Raise an alert iff `predicted_class != "BENIGN"` **and** `confidence >= threshold(predicted_class)`.
Per-class thresholds (start here; retune on validation, record final values):
```
DoS-Hulk 0.60 · DoS-GoldenEye 0.60 · DoS-slowloris 0.55 · FTP-Patator 0.55 · SSH-Patator 0.55 · PortScan 0.50 · (others) DETECT_THRESHOLD_DEFAULT
```
Below-threshold non-benign predictions are logged (for metrics) but do NOT create an alert.

### 1.3 Severity (set on the alert row)
`severity = risk_band(risk_score)` computed after the risk step (§3). Until risk is computed, severity is provisional = band of `confidence`.

### 1.4 Edge cases
- Unknown/extra feature in incoming flow → drop it; missing feature → impute with `train_mean`; log a `feature_mismatch` warning; never crash.
- All-benign replay → zero alerts is a valid result, not an error.

---

## 2. Perturbation procedure (shared by E2 and by EFM's PC term)

One function, used two ways. **Define it once; do not write two versions.**

```
perturb(vec, features_to_perturb) -> DetectionResult_after:
  v2 = copy(vec)
  for f in features_to_perturb:
      v2[f] = PERTURB_BASELINE value for f    # train_mean[f]
  return detection.predict(v2)

perturb_success(before: DetectionResult, after: DetectionResult) -> bool:
  if after.predicted_class != before.predicted_class: return True
  if (before.confidence - after.proba[before.predicted_class]) >= PERTURB_CONF_DROP: return True
  return False
```

- **E2 (attribution fidelity):** perturb the *attribution's* top-k; report class-change rate + mean confidence drop, in the base paper's table format.
- **PC (for EFM):** perturb only the features the *narrative cited* (see §4).
- `train_mean[f]` is persisted at training time into `ml/artifacts/train_stats.json`. If absent → fail fast with a clear message (do not silently use zero).

---

## 3. Risk score + bands (transparent by design)

```
risk = w1*confidence
     + w2*technique_severity          # threat_techniques.severity for the class's ATT&CK id, 0..1
     + w3*asset_value                 # target asset value 0..1; default 0.5 if unknown
     + w4*correlation_weight          # see below, 0..1
risk = clip(risk, 0, 1)
```
- `correlation_weight = min(1.0, alerts_from_same_src_in_window / 10)` — 10+ alerts in the window ⇒ full weight. (`window = CORR_WINDOW_SECONDS`.)
- `technique_severity`: from the seeded `threat_techniques` table; if class has no mapped technique → 0.4 and log.
- Weights sum to 1.0; expose all four + the four component values in the Justification Object so the score is fully auditable. **This transparency is a paper point — the "explainable prevention" decision must not itself be a black box.**

Bands: `RISK_BANDS` (§0). `risk_band(x)` returns "Low|Medium|High|Critical".

---

## 4. EFM — Explanation Faithfulness Metric (the contribution; specify to the last decimal)

Inputs: the narrative's `claimed_features` (from the LLM JSON), the alert's `provided_features` (the top-k attribution feature names actually given to the LLM), the attribution's `true_top_k` (same as provided_features in v1), and the flow vector.

```
# 4.1 ANA — Attribution–Narrative Alignment
claimed = set(claimed_features)
provided = set(provided_features)          # == true_top_k in v1
true_top = set(true_top_k)

if len(claimed) == 0:
    ANA = 0.0; hallucination_rate = 1.0    # a narrative that cites nothing is unfaithful by definition
else:
    ANA = len(claimed & true_top) / len(true_top)                 # recall of the real drivers
    hallucination_rate = len(claimed - provided) / len(claimed)   # cited things never given to it
ANA_pen = max(0.0, ANA - EFM_LAMBDA * hallucination_rate)

# 4.2 PC — Perturbation Consistency (does the model actually depend on cited features?)
cited_valid = [f for f in claimed if f in provided]   # only score features that were legitimately available
if len(cited_valid) == 0:
    PC = 0.0
else:
    before = detection.predict(vec)
    # per-feature: perturb that single cited feature, check success
    successes = sum(perturb_success(before, perturb(vec, [f])) for f in cited_valid)
    PC = successes / len(cited_valid)                 # fraction of cited features that actually move the model

# 4.3 EFM
EFM = EFM_ALPHA * ANA_pen + (1 - EFM_ALPHA) * PC
flagged = EFM < EFM_THRESHOLD
```

Store `efm_ana=ANA_pen`, `efm_pc=PC`, `efm=EFM`, `flagged` on the narrative row.

### 4.4 Interpretation (put in paper)
- Low ANA → LLM discussed the wrong or invented features.
- Low PC → LLM cited features the model doesn't actually rely on (plausible but hollow).
- `flagged=True` → force related action to `approval_required` (BR-2) and show a "low-confidence explanation" badge.

### 4.5 Positioning (do NOT claim "first faithfulness metric")
PC is an ERASER-style comprehensiveness/sufficiency check (DeYoung et al. 2020) applied to the *cited* features; ANA is a narrative-to-attribution alignment. **EFM's novelty is the binding of a generated security narrative to attribution + model sensitivity + ATT&CK grounding in the IDS/IPS setting** — say exactly that. Cite ERASER and Jacovi & Goldberg 2020.

### 4.6 Edge cases
- LLM returns invalid JSON → retry once with a "return valid JSON only" reminder; on second failure set narrative status `generation_failed`, EFM null, action stays at its pre-narrative autonomy but is flagged for review. Never fabricate an EFM.
- `provided_features` empty (no attribution yet) → do not narrate; queue until attribution exists.

---

## 5. XPE gating — exact decision table

Evaluate top to bottom; first match wins:

| # | Condition | Result |
|---|---|---|
| 1 | `safe_mode == true` | `SUGGEST_ONLY` (no effect) |
| 2 | `action.reversible == false` | `approval_required` |
| 3 | narrative exists AND `narrative.flagged == true` | `approval_required` (BR-2) |
| 4 | `risk_band == "Critical"` AND policy.autonomy == autonomous | `autonomous` (but always audited) |
| 5 | matched policy exists | use `policy.autonomy` (suggest / approval_required / autonomous) |
| 6 | no policy matched | `SUGGEST_ONLY` + log "no policy" |

The Justification Object is built **before** any effect in every branch (even suggest), so there is always a record of *why*.

### 5.1 Action + inverse table (exact)
```
BLOCK_IP ↔ UNBLOCK_IP · RATE_LIMIT ↔ REMOVE_RATE_LIMIT · ISOLATE_HOST ↔ REJOIN_HOST
LOCK_ACCOUNT ↔ UNLOCK_ACCOUNT · QUARANTINE ↔ RELEASE · TERMINATE_SESSION → (none, irreversible → rule 2 forces approval) · SUGGEST_ONLY → (none)
```
`SimulatedEnforcer` writes/removes a `firewall_rules` row; the "effect" is that row's existence. Rollback executes the inverse and audits it.

### 5.2 Edge cases
- Duplicate action for an IP already blocked → no-op, link to the existing rule, audit "already_enforced".
- Rollback whose inverse fails (rule already removed) → mark rollback `executed=true` with note "target already restored"; do not error.
- TTL expiry → background job runs the inverse exactly as a manual rollback; audited with actor=`system`.

---

## 6. LLM / narration failure behavior (currently unspecified — pin it)

| Failure | Behavior |
|---|---|
| Ollama unreachable / timeout (`LLM_TIMEOUT_SECONDS`) | narrative status `generation_failed`; alert/action still fully functional via L1 attribution + Justification Object; retry on next worker pass; surface "narrative unavailable" in UI. |
| Invalid JSON from LLM | one retry (§4.6), then `generation_failed`. |
| API mode key missing while `LLM_PROVIDER=anthropic|openai` | startup config check fails loudly; never run with a broken provider. |
| RAG store empty | build index on startup; if build fails, narration proceeds with attribution + action only, `attck` context empty, and logs a warning. |

Narration is **always off the hot path** (worker), so no LLM failure can block detection/alerting/prevention. State this as a reliability property in the paper.

---

## 7. Correlation (`correlation.py`) — exact algorithm

```
on new alert A:
  find open incident I where I.src_ip == A.src_ip AND (A.ts - I.ts_end) <= CORR_WINDOW_SECONDS
  if found: attach A to I; I.ts_end = A.ts; recompute I.risk = max(member risks); I.technique = mode(member techniques)
  else: create incident I(src_ip=A.src_ip, ts_start=ts_end=A.ts, technique=A.technique, risk=A.risk, status=open)
close incident when no new alert for 2*CORR_WINDOW_SECONDS (background sweep).
```
- Grouping key in v1 = `src_ip` (simple, defensible). Multi-key/graph correlation is V2.
- An alert matches at most one incident (the most recent open one for that src). No multi-incident membership in v1.

---

## 8. What this doc deliberately does NOT change
- No new modules, no new contributions. It only removes ambiguity from existing V1 modules.
- Shapes stay as in `AI_CONTRACTS.md`. If a shape here seems to differ, `AI_CONTRACTS.md` wins on keys/types and this doc wins on values/algorithms.
- All numbers are defaults you may retune on validation — but you must then **record the final value** in the experiment log for the paper.

---

## 9. How to use with the prompts
Prepend to P2–P8: *"Also attach IMPLEMENTATION_CONTRACT.md. Use its exact algorithms, defaults, edge-case rules, and failure behavior. Do not invent hyperparameters, masking strategies, aggregation choices, or failure handling — take them from this file. Put every default in config.py."*
