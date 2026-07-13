# SENTINELX — AI Models Documentation

> Document 6. Detection models, training, inference, and the LLM/RAG layer. All local-runnable.

---

## 1. Detection models

### 1.1 Primary: XGBoost multi-class
- **Why:** high accuracy on tabular flows; **SHAP TreeExplainer is exact and millisecond-fast** (critical for real-time XAI — the base paper noted SHAP was expensive because it used KernelExplainer on an MLP). This single choice fixes the biggest weakness of the baseline.
- **Input:** CICIDS2017 flow features (after preprocessing, §2).
- **Output:** class ∈ {BENIGN, DoS-Hulk, DoS-GoldenEye, DoS-slowloris, FTP-Patator, SSH-Patator, PortScan} + probability vector.
- **Config:** `n_estimators≈300`, `max_depth≈8`, `learning_rate≈0.1`, class weights or SMOTE for imbalance. Fixed `random_state`.

### 1.2 Baseline: MLP (mirrors the base paper)
- **Why:** gives you the *direct* apples-to-apples comparison to Gaspar 2024. Keras MLP: input → dense(relu) → dense(relu) → dense(sigmoid/softmax).
- Used in E1 (report both) and E2 (perturbation parity).
- On ADFA-LD (secondary), reproduce their exact pipeline (TF-IDF bigrams + chi²→150 feats, binary MLP) so a reviewer can verify continuity.

### 1.3 Training procedure
1. Load CICIDS2017 CSVs → clean (drop inf/NaN, strip whitespace in column names — a known CICIDS quirk).
2. Encode labels; split stratified train/val/test (e.g., 60/20/20), fixed seed.
3. Fit scaler on train only; persist scaler.
4. Train XGBoost + MLP; log metrics per class.
5. Fit **SHAP TreeExplainer** on XGBoost, persist explainer/background.
6. Save artifacts to `ml/artifacts/` and register a `model_versions` row.

### 1.4 Inference
- Load artifacts once at startup (module-level singletons).
- `predict(vector) -> (class, confidence, proba_vector)`.
- Runs on CPU in <50 ms/flow typically.

### 1.5 Model monitoring / drift (supporting, not core novelty)
- Track rolling class distribution + confidence histogram.
- Simple drift flag: population stability index (PSI) on incoming feature means vs training. Surface on admin dashboard. (Keep lightweight — it's not the paper's point.)

---

## 2. Feature preprocessing (versioned, reproducible)
- CICIDS2017: numeric flow features (Flow Duration, Flow Bytes/s, Fwd/Bwd Packet Length stats, IAT stats, Flag counts, etc.).
- Steps: column-name normalization → drop non-predictive/leaky columns (e.g., raw IPs used only for correlation, not as features) → impute/clip inf → scale.
- **Persist the exact feature order** — SHAP and the frontend rely on it. Store as `feature_names.json` alongside the scaler. Version it in `model_versions`.

---

## 3. LLM layer (C2) — pluggable, grounded

### 3.1 Provider abstraction
```python
class LLMClient(Protocol):
    def complete(self, system: str, user: str, schema: dict|None) -> dict|str: ...
```
- `OllamaClient` (local): calls local Ollama HTTP API; models: `llama3.1:8b` or `mistral`. Temperature 0.
- `AnthropicClient` / `OpenAIClient` (prod): same interface, API key from env.
- Chosen by `LLM_PROVIDER` env. **Backend code never hardcodes a provider.**

### 3.2 Grounding = RAG over ATT&CK + attribution (this is what makes C2 novel, not just "call an LLM")
The narrative generator receives **only**:
1. The attribution object (top-k SHAP features + values).
2. Detection result (class, confidence).
3. Retrieved ATT&CK technique docs (from the vector store) matching the predicted class.
4. The chosen prevention action + policy.

The system prompt **forbids** introducing any cause not present in these inputs and **requires** the model to output, in structured JSON, the list of features/techniques it relied on (`claimed_features`). This list is what EFM checks. No open-ended "explain this attack from your knowledge."

### 3.3 Narrative prompt contract (store this exact shape)
```
SYSTEM: You are a security explanation engine. You may ONLY reference the
features, values, technique, and action provided. Do NOT introduce any other
cause. Output JSON: {narrative, claimed_features:[...], claimed_techniques:[...]}.

USER: detection={class,confidence}; top_features=[...]; attck=[retrieved docs];
action={type,target,policy}; audience={analyst|exec}.
```

### 3.4 Hallucination prevention (layered)
1. RAG grounding (only provided facts).
2. Structured output (JSON schema) — no free prose beyond `narrative`.
3. `claimed_features` must be a subset of provided features → any extra = hallucination penalty in EFM.
4. EFM gate: narrative with EFM < threshold is flagged and never auto-trusted; action forced to approval (BR-2).

### 3.5 Vector store / RAG
- Chroma (local, embedded). Corpus = `threat_techniques` descriptions + mitigations + a small curated notes set.
- Embeddings: a local sentence-transformer (e.g., `all-MiniLM-L6-v2`) so RAG is also offline.
- Retrieval: technique-ID exact match first, then semantic top-3 for context.

---

## 4. Memory / feedback (kept minimal & honest)
- **Analyst feedback loop:** analyst can mark a narrative "faithful/unfaithful" and an action "correct/incorrect." Stored, and reported as an experiment signal (E5). Do **not** claim online model retraining unless you actually implement and evaluate it — that would be an over-claim.

---

## 5. What NOT to build (scope discipline)
- No GNNs, no federated learning, no full multi-agent swarm in v1. They're future work (name them in the paper). Adding them now risks a shallow, unfinished system — the opposite of what reviewers reward.
- No "predictive threat forecasting" / "business impact prediction" unless you have data and an eval for them. Unevaluated AI claims get papers rejected.
