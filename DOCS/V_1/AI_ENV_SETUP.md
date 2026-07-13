# SENTINELX — AI Environment Setup (versions, models, dataset gotchas)

> The boring doc that prevents the most wasted hours. Exact versions and the traps that break AI builds. Attach to P0 (scaffold) and P2 (detection).

---

## 1. Python & core versions (pin these)
Use Python 3.11 (3.12 works; avoid 3.13 for now — some ML wheels lag).
```
# requirements.txt (pin exact versions in your repo)
fastapi
uvicorn[standard]
pydantic>=2
sqlalchemy>=2
alembic
python-jose[cryptography]
passlib[bcrypt]
numpy<2.0            # IMPORTANT: many ML libs still break on numpy 2.x; pin <2 first
pandas
scikit-learn
xgboost
shap                 # pin the version you install; SHAP APIs shift between minors
lime
tensorflow-cpu       # or keras+tf; CPU build is enough locally
chromadb
sentence-transformers
httpx
websockets
stable-baselines3    # only if building W5 (RL)
gymnasium            # only if building W5
```
Rule: after first successful install, run `pip freeze > requirements.lock` and commit it. Reproducibility (and your paper) depend on it.

## 2. SHAP gotchas (the #1 AI-build trap)
- Use `shap.TreeExplainer(xgb_model)` for XGBoost — it's exact and fast. Do NOT use KernelExplainer on XGBoost (slow; the base paper's mistake on their MLP).
- For the MLP baseline, if you need SHAP, use `shap.KernelExplainer` with a SMALL background sample (e.g., 100 rows) or it will hang.
- SHAP output shape differs by version and by binary-vs-multiclass. For multiclass XGBoost, `shap_values` may be a list per class OR a 3D array. Handle both: select the row for the PREDICTED class. Write GT-1 to assert the shape you actually get.
- Set `check_additivity=False` if you hit additivity errors on some versions.

## 3. LIME gotchas
- `LimeTabularExplainer(training_data=X_train, feature_names=feature_names, class_names=classes, discretize_continuous=True)`.
- LIME is stochastic — set `random_state` and fix `num_samples` for reproducibility (EFM needs stable outputs).
- LIME is slow per instance; compute on demand only (not in the hot path).

## 4. Ollama (local LLM) setup
```
# install ollama (see ollama.com), then:
ollama pull llama3.1:8b        # ~4.7GB; needs ~8GB RAM free
# optional smaller/faster:
ollama pull mistral
# verify:
curl http://localhost:11434/api/tags
```
- App calls `POST http://localhost:11434/api/chat` with `"format":"json"` and `"options":{"temperature":0}`.
- If 8B is too slow on your laptop, use a 3B/quantized model for dev and note it in the paper (model size is a reported variable).
- API fallback: set `LLM_PROVIDER=anthropic` + key; same interface, no code change.

## 5. Embeddings for RAG (offline)
- `sentence-transformers` downloads `all-MiniLM-L6-v2` (~90MB) on first use — do this once while online, it then works offline.
- Chroma persists locally (`chromadb.PersistentClient(path="./chroma")`). Build the index once from `attack_subset.json`; skip rebuild if the collection is non-empty.

## 6. CICIDS2017 dataset gotchas (will bite you)
- Download from the Canadian Institute for Cybersecurity (CIC) — the labeled flow CSVs (MachineLearningCSV / GeneratedLabelledFlows). Registration/redirect required; can't be fetched blindly.
- **Column names have leading spaces** (e.g., `" Flow Duration"`). Strip whitespace on all column names first — this breaks everything if skipped.
- Contains `Infinity` and `NaN` in `Flow Bytes/s` / `Flow Packets/s`. Replace inf→NaN, then drop or impute. Document which.
- Labels have inconsistent casing/spacing (`"DoS Hulk"`, `"DoS  Hulk"`). Normalize labels.
- Severe class imbalance (BENIGN dominates). Use class weights or SMOTE on TRAIN ONLY (never on test) — document choice.
- Drop identifier/leaky columns (Flow ID, raw IPs, timestamps) from the FEATURE set — keep IPs only for correlation/target, not as model inputs.

## 7. UNSW-NB15 / CIC-IoT (only if doing W6)
- UNSW-NB15: has an official train/test split; use it. Categorical features (proto, service, state) need encoding.
- CIC-IoT-2023: large; sample for local dev.

## 8. ADFA-LD (only for the base-paper head-to-head)
- Reproduce the base paper: sequences of system calls → TF-IDF with bigrams (n=2) → chi-squared feature selection → ~150 features → binary MLP. Match their preprocessing so the comparison is fair.

## 9. Determinism checklist (for the paper)
```
- set PYTHONHASHSEED, numpy seed, random seed, sklearn random_state,
  xgboost random_state, tensorflow seed, LIME random_state
- LLM temperature=0
- RL: fix seed, report results across >=3 seeds
- commit requirements.lock, feature_names.json, and model_versions rows
```

## 10. Startup order (backend)
1. Load feature_names.json + scaler + models (fail fast if missing → tell user to run train.py).
2. Build/verify Chroma index.
3. Warm the LLM client (ping Ollama; if down, log a clear message — narration will fall back).
4. Then accept requests.

## 11. Common failure messages → cause
- "shap_values shape mismatch" → multiclass shape handling (see §2).
- "LLM returned non-JSON" → expected occasionally; fallback handles it (GT-6). If constant, your model doesn't support `format:json` → switch model or add stricter retry.
- "inf/NaN in input" → CICIDS cleaning skipped (§6).
- Ollama connection refused → `ollama serve` not running / model not pulled.
