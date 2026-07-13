# SENTINELX v2 — Environment Setup (extra deps & gotchas per workstream)

> v2 counterpart to v1's `AI_ENV_SETUP.md`. Only the ADDITIONS needed for v2. v1's setup still applies. Install only what the workstreams you picked require.

---

## 1. Extra Python deps by workstream
```
# W1 adversarial — no heavy new deps; uses existing shap/lime/sklearn.
#   (the OOD detector is a small sklearn classifier)

# W2 multi-agent — no new deps; reuses the v1 LLMClient (Ollama/API).

# W3 counterfactual
dice-ml            # optional; you can also use the v1 perturbation search alone

# W4 EFM validation
scipy              # spearmanr, kendalltau
statsmodels        # fleiss' kappa (statsmodels.stats.inter_rater) OR compute manually
# (a survey form can just be Google Forms; no dep needed)

# W5 RL prevention
gymnasium
stable-baselines3  # PPO/DQN
# stable-baselines3 needs a compatible torch; install torch CPU build first:
#   pip install torch --index-url https://download.pytorch.org/whl/cpu

# W6 cross-dataset — no new deps; just more loaders
```
After installing any v2 deps: `pip freeze > requirements.lock` again and commit.

## 2. W1 — adversarial gotchas
- The scaffolding attack (Slack et al.) needs an OOD detector that separates REAL flows from the synthetic perturbation samples LIME/SHAP generate. Generate those synthetic samples the SAME way your LIME/SHAP does, or the attack won't reproduce.
- SHAP's ~1% run-to-run variance (noted in v1 env doc) matters here: fix seeds so "EFM dropped" is the attack, not noise. Run clean baseline EFM a few times first to know the noise floor.
- Keep the attack in the researcher-only endpoint; never expose it in normal operation.

## 3. W2 — multi-agent gotchas
- Three LLM calls per explanation → 3× latency. Use the smallest model that still returns valid JSON for dev; report model size as a variable (same as v1).
- Enforce `format:"json"` on every agent call (Ollama). If an agent returns prose, apply the same retry→fallback as v1 narration.
- The coordinator's `removed_unsupported` is your hallucination signal — make sure it's actually logged, not discarded.

## 4. W3 — counterfactual gotchas
- Counterfactual search on flows can produce physically impossible values (e.g., negative packet counts). Constrain each feature to its training min/max and integrality (counts are integers). Without constraints, `validity` may be true but the recourse is nonsense.
- DiCE expects a sklearn/keras-style model wrapper; if it fights your XGBoost, fall back to the v1 perturbation/boundary search — it's enough.

## 5. W4 — study gotchas
- Anonymize participants (hash). Get consent; check if your institution needs IRB for human subjects.
- You need VARIANCE to measure correlation — that's why stimuli must include planted low-faithfulness narratives (generate them by relaxing grounding or reusing W1 attacked narratives). All-faithful stimuli → flat ratings → meaningless rho.
- Compute rho/kappa with scipy/statsmodels, then VERIFY against the hand-checked values in GT-W4.

## 6. W5 — RL gotchas
- Wrap the v1 pipeline as a Gymnasium env: `reset()` starts a replayed attack scenario; `step(action)` applies the action via the SIMULATED enforcer and returns the decomposed reward. Never let RL training touch a real enforcer.
- Episodes must include benign traffic so the agent can be penalized for false blocks — otherwise it learns to block everything.
- Small training budget locally; report >=3 seeds with variance (GT-W5d). Do not claim optimality.
- Reward weights (w_c, w_d, w_f, w_l) are a modeling choice — expose them in config and report sensitivity.

## 7. W6 — dataset download quirks (the traps)
- **UNSW-NB15**: from UNSW/ACCS. Use the official partitioned train/test CSVs. Encode categorical features (proto, service, state). Different feature set than CICIDS → its own `feature_transform_unsw` + `feature_names_unsw.json`.
- **CIC-IoT-2023**: very large; sample for local dev; note the sample size in the paper.
- **ADFA-LD**: system-call sequences. Reproduce base-paper preprocessing exactly: TF-IDF with bigrams (n=2) → chi-squared selection → ~150 features → binary MLP. This is the ONLY way the head-to-head table is fair.
- Each dataset has its own attack classes → its own ATT&CK class→technique mapping in `threat_techniques`. Seed per dataset.

## 8. Determinism additions (paper)
- W1: fix seeds for attack + OOD detector; report EFM noise floor.
- W4: fix the stimulus sample; report N participants + demographics.
- W5: report seeds and cross-seed variance for every RL number.
- W6: same seeds/splits per dataset; commit each dataset's feature_names + model_versions row.

## 9. Common v2 failures → cause
- "EFM didn't drop under attack" → OOD samples not generated like LIME/SHAP's, OR seeds not fixed (noise masking effect). See §2.
- "Multi-agent slower, no faithfulness gain" → a real finding, not a bug; report it (small local models may not benefit). See W2 doc §7.
- "Counterfactual flips but is nonsense" → missing feasibility constraints. See §4.
- "spearman rho ~0" → stimuli lack variance (no planted-unfaithful). See §5.
- "RL blocks everything" → no benign traffic / no false-block penalty in reward. See §6.
- "stable-baselines3 import error" → torch not installed / wrong build. See §1.
