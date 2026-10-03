### IEEE-style document header

**Title:** SENTILEX — An Explainable, Justification-Gated Intrusion Detection and Prevention System: Technical Implementation Audit

**Author:** [AUTHOR NAME — to be filled in]
**Affiliation:** [INSTITUTION / DEPARTMENT — to be filled in]
**Email:** [EMAIL — to be filled in]
**Document date:** 2026-08-17
**Document type:** Technical audit / pre-publication reference material — **this is not a research paper, a results report, or a claim of novelty.** It is a factual inventory of what exists in the repository, prepared to support later research-paper drafting.

---

## How to read this document

Every claim below is tagged with a status and a file citation:

- **Implemented** — verified present and functioning in code (read directly, and in several cases executed read-only: the test suite was run, and dataset files were loaded and inspected programmatically).
- **Partially implemented** — code exists but is incomplete, gated behind missing data, or produces no output yet.
- **Planned / documentation only** — described in `DOCS/` but no corresponding code exists.
- **Not found in the repository** — checked for and absent.

All file paths are relative to the repository root `d:\IPS AND IDS\` unless stated otherwise. This document was compiled by reading the actual source (backend Python, frontend TypeScript, SQL migrations, and the `DOCS/` markdown set) and, where noted, executing read-only checks (`pytest`, `pandas` schema introspection, `sqlite3` row counts). No project files were modified in the process of preparing this audit.

---

## 1. Project overview

**Plain-language summary.** SENTILEX (repository/product name "SentinelX" in code and docs) is a network intrusion detection and *simulated* prevention system built for a student research project. It watches network flow records, uses a trained machine-learning model to flag likely attacks, explains *why* it flagged each one in both a numeric form (which traffic features mattered) and a plain-English narrative, decides whether to recommend or auto-apply a blocking action, and lets a human analyst approve, reject, or roll back that action. A second layer of the system checks whether its own explanations can be trusted, using a custom scoring method, and a set of research extensions probes that trust boundary further — e.g., can an attacker fool the explanation, does a committee of LLM agents explain better than one, would reinforcement learning choose better prevention actions than fixed rules.

**Technical summary.** SENTILEX is a modular-monolith FastAPI backend (`BACKEND/app/`) paired with a React/TypeScript single-page frontend (`FRONTEND/src/`). The core (v1) pipeline classifies CICIDS2017-shaped network-flow feature vectors with a trained XGBoost model (Keras MLP as a secondary/baseline model), computes SHAP/LIME attributions, correlates alerts into incidents with a rule-based windowing algorithm, computes a linear risk score, selects a prevention action through an "Explainable Prevention Engine" (XPE) that enforces a justification-before-action invariant and a human-approval gate, applies the action only against a simulated in-database firewall-rule table (never a real network device), and generates a retrieval-grounded LLM narrative whose faithfulness to the numeric evidence is scored by a custom metric, EFM (Explanation Faithfulness Metric). A second layer ("v2", `BACKEND/app/v2/`) adds: adversarial attacks/defenses against the explanations, a three-agent LLM narrative pipeline, counterfactual/contrastive "recourse" explanations, a reinforcement-learning (DQN) prevention-policy research environment, cross-dataset generalization tooling (code complete, target datasets absent), and human-subject-study infrastructure to validate EFM against human judgment. A third layer ("v3", `DOCS/V_3/`) exists only as roadmap documentation — no v3 code exists anywhere in the repository.

- **Real-world problem addressed:** the explainability/trust gap in ML-based network intrusion detection and, specifically, in *automated prevention* (blocking/rate-limiting/etc.) — most published XAI-for-IDS work explains detections, not prevention actions, per the project's own literature review (`DOCS/V_1/LITERATURE_AND_GAP_ANALYSIS.md`).
- **Intended users:** four role types enforced server-side — `viewer`, `analyst`, `admin`, `researcher` (`BACKEND/app/models/user.py`, `BACKEND/app/auth/deps.py`).
- **Main input:** network flow records shaped like CICIDS2017 CICFlowMeter output (78 numeric features + label), supplied via a "replay" of a CSV/parquet file (`BACKEND/app/services/ingestion.py`).
- **Main output:** an `Alert` (predicted class, confidence, risk score), an `Attribution` (top-k SHAP/LIME features), a `Narrative` (LLM text + faithfulness score), and an `Action` (prevention decision + justification + status), all persisted to the database and pushed live to the frontend over a WebSocket.
- **Main use cases:** alert triage and explanation review; prevention-action approval/rollback; policy configuration; explanation-faithfulness auditing; adversarial-robustness experimentation; multi-agent vs. single-agent narrative comparison; RL-vs-static policy comparison; cross-dataset generalization testing; human-subject faithfulness study.
- **End-to-end workflow (v1):** flow ingested → `detection.py` scores it with XGBoost → if confidence clears a per-class threshold, an `Alert` is created and broadcast → `correlation.py` groups it into an `Incident` (rule-based, 5-minute window) → `risk.py` computes a weighted risk score → `explain.py` computes SHAP attribution → `xpe.py` selects/gates a prevention action against policy and safe-mode, persists a "Justification Object," and (if allowed) applies it via `SimulatedEnforcer` (a DB row, not a real firewall) → `rag.py` retrieves the relevant MITRE ATT&CK technique → `narrate.py` calls an LLM (Ollama by default) to produce a narrative constrained to only the supplied evidence → `efm.py` scores that narrative's faithfulness → results stream to the frontend over `/stream` and are reviewable/actionable by an analyst.

---

## 2. Complete architecture

```
                                   Analyst / Admin / Researcher (browser)
                                                │
                                                ▼
                      FRONTEND  React 19 + Vite 6 + TS  (FRONTEND/src/)
                      hand-rolled router (App.tsx) · localStorage JWT (api.ts)
                                                │
                              REST (Bearer JWT) │  WebSocket (/stream?token=)
                                                ▼
                      BACKEND  FastAPI modular monolith (BACKEND/app/main.py)
        ┌───────────────────────────────────────┴───────────────────────────────────────┐
        │  routers/  (auth, alerts, actions, admin, audit, incidents, narratives,        │
        │             threat_techniques, stream, experiments, v2_*)                      │
        │  auth/     JWT (HS256, python-jose) + bcrypt (passlib) + RBAC deps             │
        └───────────────────────────────────────┬───────────────────────────────────────┘
                                                ▼
                      PROCESSING / AI PIPELINE  (app/services/, app/v2/)
        ingestion.py → detection.py (XGBoost/Keras MLP) → correlation.py (rule-based)
        → risk.py (linear formula) → explain.py (SHAP TreeExplainer / LIME)
        → xpe.py (policy gate, Justification Object, approval workflow)
        → enforcer/simulated.py (writes firewall_rules row — NOT a real firewall)
        → rag.py (ChromaDB + all-MiniLM-L6-v2 embeddings, MITRE ATT&CK retrieval)
        → narrate.py + services/llm/{ollama,anthropic,openai}_client.py (LLM narrative)
        → efm.py (faithfulness score) → services/events.py → ws_manager.py (broadcast)
        v2 research extensions plug in alongside: adversarial/, agents/ (multi-agent
        LLM), explain/ (counterfactual, contrastive), rl/ (Gymnasium + DQN), data/
        (UNSW/CIC-IoT/ADFA loaders), defense/, study/ (human-subject validation)
                                                │
                                                ▼
                      DATABASE  SQLite (default) via SQLAlchemy + Alembic
                      BACKEND/sentinelx.db — 19 tables (users, flows, alerts,
                      attributions, incidents, actions, approvals, rollbacks,
                      firewall_rules, narratives, policies, threat_techniques,
                      audit_logs, system_settings, model_versions, study_stimuli,
                      study_responses, rl_checkpoints, incident_alerts)
                                                │
                              also: BACKEND/chroma/ (persisted vector store)
                              BACKEND/app/ml/artifacts/ (trained model files)
                                                │
                                                ▼
                      RESPONSE  JSON over REST + live event push over WebSocket
                      back to FRONTEND for analyst review / approval / rollback

        EXTERNAL SERVICES: Ollama (local LLM, docker-compose service, default
        provider) — optionally Anthropic API / OpenAI API (env-gated, code-complete)
```

| Layer | Technology | Location | Status |
|---|---|---|---|
| Frontend | React 19 + Vite 6 + TypeScript, Tailwind v4, hand-rolled router | `FRONTEND/src/` | Implemented |
| Backend | FastAPI modular monolith | `BACKEND/app/main.py` | Implemented |
| REST API | ~30 v1 endpoints + ~15 v2 endpoints | `BACKEND/app/routers/*.py` | Implemented |
| Realtime | Single WebSocket `/stream`, JWT via query param | `BACKEND/app/routers/stream.py`, `app/services/ws_manager.py` | Implemented |
| AI/ML (detection) | XGBoost (primary) + Keras MLP (secondary) | `BACKEND/train.py`, `app/services/detection.py` | Implemented |
| AI/ML (explainability) | SHAP `TreeExplainer`, LIME `LimeTabularExplainer` | `app/services/explain.py` | Implemented |
| AI/ML (RAG) | ChromaDB `PersistentClient` + `all-MiniLM-L6-v2` embeddings | `app/services/rag.py` | Implemented |
| AI/ML (LLM narrative) | Ollama (default) / Anthropic / OpenAI, pluggable | `app/services/narrate.py`, `app/services/llm/` | Implemented |
| AI/ML (v2 research) | adversarial attacks, multi-agent LLM, counterfactual/contrastive, RL (DQN), cross-dataset loaders | `app/v2/*` | Implemented (data-gated for cross-dataset) |
| Database | SQLite (default), Postgres theoretically supported via `DATABASE_URL` | `app/db.py`, `alembic/` | Implemented (SQLite); Postgres driver not installed — gap, see §3 |
| Storage | Chroma vector store, ML artifact files, SQLite file | `BACKEND/chroma/`, `app/ml/artifacts/`, `BACKEND/sentinelx.db` | Implemented |
| Auth/authz | JWT (HS256) + bcrypt + 4-role RBAC | `app/auth/security.py`, `app/auth/deps.py` | Implemented |
| Deployment | Docker Compose: `ollama`, `backend`, `frontend` services | `docker-compose.yml`, `BACKEND/Dockerfile`, `FRONTEND/Dockerfile` | Implemented (local/single-node only — no cloud/K8s config anywhere) |
| Enforcement | Simulated only — writes to `firewall_rules` table | `app/services/enforcer/simulated.py` | Implemented as simulation; real enforcer classes (`iptables`, `cloud`) referenced in config but **not implemented** |

---

## 3. Technology stack

| Category | Technology | Version | Purpose | Evidence/File |
|---|---|---|---|---|
| Language (backend) | Python | 3.11 | Backend runtime | `BACKEND/Dockerfile` (`python:3.11-slim`) |
| Language (frontend) | TypeScript | ~5.8.2 | Frontend type-safety | `FRONTEND/package.json` |
| Backend framework | FastAPI | 0.115.6 | REST/WebSocket API | `BACKEND/requirements.txt` |
| ASGI server | uvicorn[standard] | 0.34.0 | App server | `BACKEND/requirements.txt` |
| Validation | Pydantic / pydantic-settings | 2.10.4 / 2.7.1 | Request/response schemas, config | `BACKEND/requirements.txt`, `app/config.py` |
| ORM | SQLAlchemy | 2.0.36 | DB models/queries | `BACKEND/requirements.txt`, `app/db.py` |
| Migrations | Alembic | 1.14.0 | Schema migrations (8 revisions) | `BACKEND/alembic/versions/` |
| Auth | python-jose[cryptography] | 3.3.0 | JWT encode/decode (HS256) | `app/auth/security.py` |
| Password hashing | passlib[bcrypt] + bcrypt | 1.7.4 / 4.0.1 | bcrypt password hashing | `app/auth/security.py` |
| Numeric/data | numpy, pandas, pyarrow | 1.26.4 / 2.2.3 / 25.0.0 | Feature engineering, parquet I/O | `app/services/preprocess.py`, `train.py` |
| Classical ML | scikit-learn | 1.5.2 | Scaling, splits, metrics | `train.py` |
| Gradient boosting | XGBoost | 2.1.3 | Primary detection classifier | `train.py`, `app/services/detection.py` |
| Deep learning | tensorflow-cpu + tf-keras | 2.18.0 | Secondary MLP classifier | `train.py`, `app/services/detection.py` |
| Explainability | SHAP | 0.46.0 | `TreeExplainer` feature attribution | `app/services/explain.py` |
| Explainability | LIME | 0.2.0.1 | `LimeTabularExplainer` (on-demand) | `app/services/explain.py` |
| Embeddings | sentence-transformers (`all-MiniLM-L6-v2`) | 3.3.1 | RAG document embeddings (via ChromaDB wrapper) | `app/services/rag.py` |
| Vector DB | ChromaDB | 0.5.23 | Persistent RAG store, `threat_techniques` collection | `app/services/rag.py`, `BACKEND/chroma/` |
| LLM (local, default) | Ollama / `llama3.1:8b` | — | Default narrative-generation provider | `app/services/llm/ollama_client.py`, `docker-compose.yml` |
| LLM (cloud, optional) | Anthropic (`claude-sonnet-4-5`) | — | Env-gated alternate provider | `app/services/llm/anthropic_client.py` |
| LLM (cloud, optional) | OpenAI (`gpt-4o-mini`) | — | Env-gated alternate provider | `app/services/llm/openai_client.py` |
| RL environment | Gymnasium | 1.0.0 | v2 prevention-policy env | `app/v2/rl/env.py` |
| RL algorithm | Stable-Baselines3 (DQN) | 2.4.0 | v2 policy training | `app/v2/rl/train.py` |
| HTTP client | httpx | 0.28.1 | Outbound LLM API calls | `app/services/llm/*` |
| WebSockets | websockets | 14.1 | Realtime push | `app/services/ws_manager.py` |
| Testing | pytest | 8.3.4 | 219 tests (see §12) | `BACKEND/tests/` |
| Frontend framework | React + react-dom | 19.0.1 | UI | `FRONTEND/package.json` |
| Build tool | Vite | 6.2.3 | Frontend bundler/dev server | `FRONTEND/vite.config.ts` |
| CSS | Tailwind CSS | 4.1.14 | Styling | `FRONTEND/package.json` |
| Icons | lucide-react | 0.546.0 | Icon set | `FRONTEND/package.json` |
| Animation | motion (Framer Motion) | 12.23.24 | Listed dependency; usage not confirmed in reviewed files | `FRONTEND/package.json` |
| Containerization | Docker / Docker Compose | — | 3-service local deployment (ollama, backend, frontend) | `docker-compose.yml` |
| Web server (static) | nginx | 1.27-alpine | Serves frontend build | `FRONTEND/Dockerfile`, `nginx.conf` |
| **Unused dependency** | `@google/genai` | ^2.4.0 | Listed but **zero usages found** in `FRONTEND/src` — scaffold leftover | `FRONTEND/package.json`; grep returned no matches |
| **Unused dependency** | `express`, `dotenv` | — | Listed but **zero usages found**; `clean` script references a nonexistent `server.js` | `FRONTEND/package.json` |
| **Gap** | Postgres driver (`psycopg2`/`asyncpg`) | — | `DATABASE_URL` code path is DB-agnostic, but **no Postgres driver is in `requirements.txt`** — Postgres is not actually runnable out of the box despite the code appearing to support it | `BACKEND/requirements.txt` (absent) |

---

## 4. Application workflow (traced from code)

### 4.1 Core detection → explanation → prevention → narrative workflow (v1)

1. A flow row (CICIDS2017-shaped) is read by `ReplaySource.stream()` from a CSV/parquet file (`app/services/ingestion.py:35-55`), or arrives via the live-generator path.
2. `detection.predict(flow, model="xgboost")` (`app/services/detection.py:145-171`) builds the raw feature vector, scales it with the persisted `StandardScaler`, and returns a predicted class + per-class probabilities.
3. If `confidence >= threshold[predicted_class]` (admin-configurable, default 0.5 per class; `app/services/detection.py:22,174-215`), an `Alert` row is created and a `new_alert` WebSocket event is broadcast (`ingestion.py:199-207`).
4. `correlation.correlate()` (`app/services/correlation.py:17-52`) groups the alert into an `Incident` by `(src_ip, technique, 5-minute window)`.
5. `risk.compute_risk()` (`app/services/risk.py:37-57`) computes a weighted linear risk score from confidence, technique severity, asset value (hardcoded 0, no data source), and correlation weight.
6. `explain.attribute_shap()` (`app/services/explain.py:48-76`) computes the SHAP attribution synchronously and persists it as an `Attribution` row.
7. `xpe.create_action()` (`app/services/xpe.py`) matches a `Policy`, applies safe-mode/threshold gating, builds a "Justification Object" (evidence + risk + policy) **before** any enforcement effect, and — if autonomy permits — calls `enforcer/simulated.py` to write a `firewall_rules` row (never a real network call) and emits `new_pending_action`/`action_applied`.
8. `rag.retrieve()` (`app/services/rag.py:108-138`) does an exact MITRE ATT&CK technique-ID match, then up to 3 semantic neighbors (only the top exact/predicted-class match is actually inserted into the LLM prompt).
9. `narrate.generate()` (`app/services/narrate.py`) calls the configured LLM provider (Ollama by default) with a system prompt that forbids introducing facts not in the supplied evidence, and a user prompt containing the top SHAP features, the ATT&CK technique, and the chosen action; on parse/network failure it falls back to a deterministic, non-hallucinating template.
10. `efm.compute()` (`app/services/efm.py:33-81`) scores the narrative's faithfulness (ANA − hallucination penalty, blended with a perturbation-consistency check) and flags it if `efm < EFM_THRESHOLD` (default 0.6); a flagged narrative can force human approval or override an autonomous action (`xpe.reconcile_after_narration`).
11. All of the above is pushed live to the frontend over `/stream` (`app/services/events.py` → `ws_manager.py`) and is queryable via REST (`GET /alerts`, `GET /alerts/{id}/explanation`, `GET /narratives/{alert_id}`, `GET /actions`).
12. An analyst reviews the alert in `FRONTEND/src/components/pages/Alerts.tsx` / `Actions.tsx`, and can approve/reject/roll back the action (`POST /actions/{id}/approve|reject|rollback`, role-gated to `analyst`/`admin`).

### 4.2 Adversarial-robustness workflow (v2, W1)

1. A researcher selects a real, already-scored alert in `AdversarialLab.tsx` and triggers `POST /v2/adversarial/run`.
2. `app/v2/adversarial/scaffolding.py` reproduces the Slack et al. (2020) "Fooling LIME and SHAP" attack: an out-of-distribution detector (`LocalOutlierFactor`) lets a wrapped model return a fabricated benign-looking distribution off-distribution, then runs a real LIME explanation against the wrapped model.
3. `app/v2/adversarial/evasion.py` runs a real, non-gradient greedy feature-suppression search (replaces top-SHAP features with their LIME-background mean until just before the class would flip).
4. `service.py` recomputes real EFM/narrative before and after the attack, derives `efm_drop`/`attack_suspected`, and can invoke `app/v2/defense/` (ensemble agreement + stability probing) to detect the manipulation.
5. `compute_e7_metrics()` computes a real (small-sample) ROC-AUC of attack detectability, with and without defense, over real alerts — exposed at `GET /v2/adversarial/metrics`.

### 4.3 Multi-agent narrative workflow (v2, W2)

1. `POST /v2/narratives/{alert_id}/multiagent` triggers `app/v2/agents/orchestrator.py`, which runs three LLM-backed agents strictly in sequence: **Evidence Agent** (assembles only provided facts, no reasoning) → **Reasoning Agent** (must cite exact claimed features/techniques) → **Coordinator Agent** (strips any claim not present in the evidence bundle — a real consistency filter, not just an LLM call).
2. Each agent has a deterministic, non-LLM fallback if the API call fails.
3. The resulting narrative is persisted with `explainer_mode="multiagent"` and a full `agent_trace_json`, retrievable via `GET /v2/narratives/{alert_id}/trace` and rendered in `AgentTracePanel.tsx`.
4. `compute_e8_metrics()` runs a real paired single-vs-multiagent comparison (EFM delta, latency) over real alerts.

### 4.4 RL prevention-policy workflow (v2, W5)

1. `app/v2/rl/env.py` defines a Gymnasium environment (7 discrete actions, state = one-hot class + confidence + [containment need, asset value, correlation] + one-hot last action) that applies chosen actions via v1's real `SimulatedEnforcer` against a private in-memory SQLite instance.
2. `app/v2/rl/train.py` trains a `stable_baselines3.DQN` policy (3 seeds, 4000 timesteps each by default); a **real trained checkpoint exists on disk** (`app/ml/artifacts/rl/dqn_policy.zip`, ~120 KB).
3. `policy_service.py` loads the checkpoint, computes a real entropy-based uncertainty score from the Q-values, and defers to a human above an 0.85 uncertainty threshold.
4. `GET /v2/rl/compare/{alert_id}` returns the RL policy's suggested action alongside v1's static-policy decision for the same alert (advisory only — RL never auto-enforces; `service.py` docstring).

### 4.5 Counterfactual / contrastive recourse workflow (v2, W3)

1. `GET /v2/recourse/{alert_id}` (gated by `ENABLE_COUNTERFACTUALS`) triggers `app/v2/explain/counterfactual.py`, a custom greedy + binary-search heuristic (Wachter et al. 2017-inspired, not DiCE) that finds the minimal per-feature change (toward the LIME-background mean) that flips the real XGBoost prediction to BENIGN.
2. `contrastive.py` separately finds single "pertinent negative" features whose removal alone flips the class (Dhurandhar et al. 2018-inspired).
3. Both are persisted into `Action.justification_json["recourse"]` and rendered in `RecoursePanel.tsx`.

### 4.6 Human-subject faithfulness-study workflow (v2, W4)

1. `POST /v2/study/build` (`app/v2/study/stimulus_builder.py`) samples real narrated alerts and builds a mix of faithful (real narrative as-is) and "planted" (W1 scaffolding-attack-manipulated) stimuli.
2. `GET /v2/study/export` produces a blind survey pack with ground-truth EFM/ANA/PC/planted-flag fields stripped out.
3. `POST /v2/study/responses` collects anonymized (`participant_hash`) 1–5 Likert faithfulness/trust ratings.
4. `GET /v2/study/results` (`app/v2/study/analysis.py`) computes Spearman ρ (human rating vs. EFM), Fleiss' κ (inter-rater agreement), a sensitivity sweep over EFM's α/λ/k parameters, and ablation ROC-AUC of ANA-only vs. PC-only vs. full EFM at separating planted from real stimuli.
5. **As of this audit, `study_stimuli` and `study_responses` both have 0 rows in `BACKEND/sentinelx.db`** — the pipeline is implemented and testable but has not been run against real human participants (see §12, §14).

---

## 5. AI / ML / NLP components

### 5.1 Detection classifiers

| | XGBoost (primary) | Keras MLP (secondary) |
|---|---|---|
| Algorithm | Gradient-boosted trees, multi-class softmax | Feedforward NN, 64→32→softmax |
| Library/version | `xgboost==2.1.3` | `tensorflow-cpu==2.18.0` / `tf-keras==2.18.0` |
| Config | `n_estimators=300, max_depth=8, learning_rate=0.1, objective=multi:softprob, random_state=42` | `Dense(64,relu)→Dense(32,relu)→Dense(n,softmax)`, Adam, `epochs=15` |
| Input | 77-feature CICFlowMeter vector (scaled) | Same |
| Output | Per-class probability + predicted class | Same |
| Training vs. inference | Both — trained by `train.py`, served by `app/services/detection.py` | Same |
| Pre-trained/fine-tuned | **Custom-trained from scratch** on CICIDS2017; not a pretrained/fine-tuned model | Same |
| Classes | 7 fixed classes (`RAW_LABEL_MAP`): BENIGN, DoS-Hulk, DoS-GoldenEye, DoS-slowloris, FTP-Patator, SSH-Patator, PortScan | Same |
| Source | `BACKEND/train.py:340-348` (train), `app/services/detection.py:145-171` (infer) | `train.py:118-130,361-369`; `detection.py:97` |
| Live-serving default | **XGBoost is the model actually used by the ingestion pipeline** (`ingestion.py:91,100`) | Available via `model="mlp"` param, not the default path |

### 5.2 Explainability

- **SHAP** — `shap.TreeExplainer` fit at train time, applied on every alert synchronously (hot path). Returns top-10 features by `|contribution|` at raw (unscaled) values, plus a base value. `app/services/explain.py:48-76`.
- **LIME** — `LimeTabularExplainer`, built fresh per call from a persisted 200-row raw background sample; explicitly documented as on-demand only, never on the hot path. `app/services/explain.py:79-126`.
- **Perturbation testing** — zero/replace named features, re-run the real model, report class-flip/confidence-drop; used both standalone (`POST /alerts/{id}/perturb`) and as the dependency EFM's PC term calls into. `app/services/explain.py:150-219`.
- **Ensemble agreement (v2)** — Jaccard overlap of SHAP's and LIME's top-k feature sets, `app/v2/defense/ensemble_explainer.py:15-23`.
- **Stability monitoring (v2)** — 5 small Gaussian-noise probes, mean Jaccard overlap of top-k SHAP sets between baseline and probes (Ghorbani et al.-inspired). `app/v2/defense/stability_monitor.py:21-54`.

### 5.3 Retrieval-Augmented Generation (RAG)

| Property | Value | Evidence |
|---|---|---|
| Embedding model | `all-MiniLM-L6-v2` | `app/services/rag.py:20,28-34` (via `chromadb.utils.embedding_functions.SentenceTransformerEmbeddingFunction`) |
| Embedding dimension | Not stated as a constant in code (MiniLM-L6-v2's published dimension is 384, but this number does not appear in the file) | Not found in the repository as an explicit constant |
| Chunking strategy | **None** — one MITRE ATT&CK technique = one document (`name + description + mitigation` concatenated) | `app/services/rag.py:57-58` |
| Vector database | ChromaDB `PersistentClient`, embedded (no separate server), persisted at `BACKEND/chroma/`, collection `threat_techniques` | `app/services/rag.py:18-19,37-45`; confirmed on-disk `chroma.sqlite3` |
| Similarity metric | **Not explicitly set in code** — relies on Chroma's default (cosine, for its default HNSW index) | Not found in the repository as an explicit setting |
| Retrieval mechanism | Exact technique-ID match first, then up to 3 semantic neighbors via `collection.query`; only the top match is actually inserted into the LLM prompt | `app/services/rag.py:108-138`; `app/services/narrate.py:107,128-132` |
| Index build | Lazy, idempotent, seeded from the `threat_techniques` SQL table (only 3 rows seeded — see §6) | `app/services/rag.py:73-105` |

### 5.4 LLM narrative generation

| Property | Value | Evidence |
|---|---|---|
| Providers implemented | Ollama (default), Anthropic, OpenAI — common `LLMClient` protocol | `app/services/llm/{ollama,anthropic,openai}_client.py`, `base.py` |
| Default model | `llama3.1:8b` via local Ollama (`docker-compose.yml` runs an `ollama` service) | `app/services/llm/ollama_client.py`, `config.py` |
| Alternate models (env-gated) | `claude-sonnet-4-5` (Anthropic), `gpt-4o-mini` (OpenAI) | `anthropic_client.py:11`, `openai_client.py:12` |
| Prompting approach | System prompt explicitly forbids introducing any feature/technique/cause not present in the supplied evidence; strict JSON-only output schema (`narrative`, `claimed_features`, `claimed_techniques`) | `app/services/narrate.py:44-63` (system prompt quoted in full in the file) |
| Context construction | Top SHAP features (name/value/contribution), one ATT&CK technique, chosen action, audience mode (analyst vs. exec) | `narrate.py:99-140` |
| Output processing | JSON parse with strict type checks (objects in `claimed_features` are rejected, not coerced); one retry with a stricter suffix prompt; deterministic non-hallucinating fallback template on repeated failure, auto-flagged | `narrate.py:143-193` |
| Guardrails | EFM faithfulness scoring post-hoc (§5.5); fallback path is structurally incapable of introducing unsupported claims (built only from the same evidence, in Python, not by the LLM) | `narrate.py`, `efm.py` |
| Multi-agent variant (v2) | Evidence → Reasoning → Coordinator pipeline, each independently LLM-backed with deterministic fallbacks, Coordinator strips unsupported claims post-hoc | `app/v2/agents/*` |

### 5.5 Explanation Faithfulness Metric (EFM) — the project's stated core novelty claim

A custom, non-ML, non-standard-library formula (not sourced from a cited external metric as-is, though the project's own reconciliation memo instructs situating it relative to ERASER (DeYoung et al. 2020) and Jacovi & Goldberg 2020 — see §15/§17):

- `hallucination_rate` = claimed features not present in the true evidence set ÷ claimed count.
- `ANA` (Attribution-Narrative Alignment) = `|claimed ∩ true_top_k| / |true_top_k|`, penalized: `ana_penalized = max(0, ana − λ·hallucination_rate)` (`λ=0.5` default).
- `PC` (Perturbation Consistency) = fraction of claimed features that are "load-bearing," determined by re-perturbing the model and checking for a class flip or ≥0.3 confidence drop.
- `EFM = α·ana_penalized + (1−α)·PC` (`α=0.5` default); flagged if `EFM < 0.6` (default threshold).
- Source: `app/services/efm.py:33-81`. Pinned by a golden test to `EFM ≈ 0.583` for a specific documented input (`BACKEND/tests/test_efm_golden.py`, matching `DOCS/V_1/AI_GOLDEN_TESTS.md` GT-3) — **this is a unit-test worked example, not an experimental result** (see §14).

### 5.6 Rule-based (explicitly not ML) components

- **Alert correlation** — deterministic `(src_ip, technique, 5-min window)` grouping; module docstring states "no ML, no black box." `app/services/correlation.py`.
- **Risk scoring** — weighted linear sum (`risk = w1·confidence + w2·severity + w3·asset_value + w4·correlation`, weights from config, `asset_value` hardcoded to 0 — "no data source yet"). `app/services/risk.py:37-57`.
- **MITRE ATT&CK mapping** — a static 6-entry Python dict, not a model. `app/services/threat_map.py`.

### 5.7 Adversarial ML (v2)

- **Scaffolding attack** — real implementation of Slack, Hilgard, Jia, Singh & Lakkaraju, "Fooling LIME and SHAP" (AAAI/AIES 2020): an out-of-distribution detector switches the model's output to a fabricated benign distribution off-distribution, fooling a real LIME explainer run against it. `app/v2/adversarial/scaffolding.py`.
- **Evasion** — a real but simple, non-gradient greedy feature-suppression search (explicitly not FGSM/PGD, which are gradient-based and inapplicable to a non-differentiable tree ensemble). `app/v2/adversarial/evasion.py`.

### 5.8 Reinforcement learning (v2)

- **Algorithm:** DQN (`stable_baselines3.DQN`, `MlpPolicy`). **Environment:** custom `gymnasium.Env` subclass, `Discrete(7)` action space, real reward decomposition (quoted in §8). **Training:** real, runnable, 3-seed training script; a real trained checkpoint (`dqn_policy.zip`, ~120 KB) exists on disk. `app/v2/rl/`.

### 5.9 Counterfactual/contrastive explanation (v2)

- **Not DiCE, not gradient-based** — a custom greedy + binary-search heuristic over SHAP-ranked features (Wachter et al. 2017-inspired), explicitly documented in-code as "a real, bounded, honestly-partial search, not a fabricated 'optimal' one." `app/v2/explain/counterfactual.py`.
- **Contrastive/pertinent-negative search** (Dhurandhar et al. 2018-inspired): single-feature-removal class-flip search. `app/v2/explain/contrastive.py`.

---

## 6. Dataset / data

### 6.1 Primary dataset — CICIDS2017 (implemented, verified programmatically)

No dataset ships with embedded metadata, license, or README inside `DATASETS/` — attribution exists only in code comments and `DOCS/`. Identity was confirmed by directly loading the files with pandas during this audit (not merely inferred from filenames):

| File (`DATASETS/RAW/`) | Rows | Label distribution (verified) |
|---|---|---|
| Benign-Monday-no-metadata.parquet | 458,831 | Benign: 458,831 |
| Botnet-Friday-no-metadata.parquet | 176,038 | Benign 174,601 / Bot 1,437 |
| Bruteforce-Tuesday-no-metadata.parquet | 389,714 | Benign 380,564 / FTP-Patator 5,931 / SSH-Patator 3,219 |
| DDoS-Friday-no-metadata.parquet | 221,264 | DDoS 128,014 / Benign 93,250 |
| DoS-Wednesday-no-metadata.parquet | 584,991 | Benign 391,235 / DoS Hulk 172,846 / DoS GoldenEye 10,286 / DoS slowloris 5,385 / DoS Slowhttptest 5,228 / Heartbleed 11 |
| Infiltration-Thursday-no-metadata.parquet | 207,630 | Benign 207,594 / Infiltration 36 |
| Portscan-Friday-no-metadata.parquet | 119,522 | Benign 117,566 / PortScan 1,956 |
| WebAttacks-Thursday-no-metadata.parquet | 155,820 | Benign 153,677 / Brute Force 1,470 / XSS 652 / SQL Injection 21 |

- **Columns:** 78 total — standard CICFlowMeter feature set (Protocol, Flow Duration, packet/byte statistics, IAT statistics, flag counts, etc.) + `Label`. Verified via `df.shape`/`df.columns` on `Benign-Monday-no-metadata.parquet` (458,831 rows × 78 columns).
- **`DATASETS/RAW_INSCOPE/`** contains 4 of the 8 files (Benign-Monday, Bruteforce-Tuesday, DoS-Wednesday, Portscan-Friday), byte-identical in size to their `RAW/` counterparts — a subset/staging copy, not different data.
- **Format:** Parquet, no CSV originals present.
- **Preprocessing scope:** `preprocess.py`'s `RAW_LABEL_MAP` only recognizes 7 classes (see §5.1); rows labeled DDoS, Bot, Infiltration, Heartbleed, DoS Slowhttptest, and the Web Attack subtypes are **present in the raw data but dropped during training** since they fall outside the frozen 7-class scope.
- **Source identification (not embedded, inferred from code/docs):** `app/services/preprocess.py`, `app/services/ingestion.py`, `app/v2/data/registry.py`, and `app/models/model_version.py` all reference CICIDS2017 by name in comments; `DOCS/V_1/AI_ENV_SETUP.md` §6 names it explicitly and documents the "cleaned Kaggle mirror" (`dhoogla/cicids2017`) as the intended source, with known data quirks (leading-space column names, `Infinity`/`NaN` in `Flow Bytes/s`, inconsistent label casing, class imbalance).
- **License:** Not found in the repository (no license/citation file ships with the parquet files).
- **Train/val/test split:** 60/20/20, stratified, `random_state=42`, two chained `sklearn.train_test_split` calls; optional `--benign-train-cap` undersamples BENIGN in TRAIN only (val/test untouched, an explicit anti-leakage design). `train.py:321-337`.
- **Data collection method:** Not applicable/not found — the dataset is a third-party published dataset (CICIDS2017), not self-collected.

### 6.2 Secondary/cross-dataset loaders — code present, data absent (partially implemented)

`app/v2/data/loaders/{adfa,cic_iot,unsw}.py` implement real, functional loaders for ADFA-LD, CIC-IoT-2023, and UNSW-NB15 respectively (including a real TF-IDF-bigram + chi² feature pipeline for ADFA-LD system-call sequences). **None of these three datasets' raw files exist anywhere in the repository** — confirmed by a recursive filesystem search of `DATASETS/`, which contains only the CICIDS2017 parquet files above. Each loader raises a typed `DatasetNotAvailableError` rather than fabricating substitute data; `app/v2/data/registry.py.is_available()` checks real file existence. A referenced "Gaspar 2024" baseline-comparison JSON file (`app/data/gaspar_2024_reference.json`) also does not exist in the repository.

### 6.3 Synthetic test fixture — explicitly not a research dataset

`BACKEND/tests/fixtures/generate_synthetic_fixture.py` generates a 120-row, CICIDS2017-shaped synthetic CSV used only to exercise the pipeline's mechanics in the test suite. Its own docstring states: **"THIS IS NOT CICIDS2017 ... Any metrics produced by training on this file are meaningless as research results and must never be reported as real E1 numbers."** The locally-committed `app/ml/artifacts/metrics.json` currently reflects a training run against this synthetic fixture (n=120), not the real CICIDS2017 parquet data — a real training run against `DATASETS/RAW_INSCOPE/` has not been executed and captured in this audit (see §14).

### 6.4 Seed/demo data (implemented, clearly non-research)

`app/seed.py` seeds exactly: 1 admin user (`admin@sentinelx.local` / documented default password `ChangeMe123!`), 3 hardcoded prevention policies, and 3 MITRE ATT&CK technique records (from `app/data/attack_subset.json`). This is bootstrap/demo configuration, not a dataset.

---

## 7. Data preprocessing pipeline (exact, from `app/services/preprocess.py`)

```
Raw CSV/parquet (CICIDS2017-shaped, 78 columns)
   │
   ▼ normalize_columns()              — strip whitespace from column names
   │
   ▼ locate label column               — among ("Label","label"); error if absent
   │
   ▼ _normalize_label()                — lowercase/collapse whitespace, map via
   │                                      RAW_LABEL_MAP to 1 of 7 canonical classes;
   │                                      rows with any other label are DROPPED
   │
   ▼ drop identifier columns           — Flow ID, Source/Dest IP, Timestamp,
   │                                      Source Port (Destination Port KEPT
   │                                      deliberately as a feature)
   │
   ▼ pd.to_numeric(errors="coerce")    — coerce every remaining feature to numeric
   │
   ▼ replace inf/-inf → NaN, then dropna on feature columns
   │                                      (rows DROPPED, never imputed, at train time)
   │
   ▼ sort feature columns alphabetically + append "label"
   ▼
Clean feature matrix + label column  →  StandardScaler.fit_transform (train.py)
                                       →  XGBoost / Keras MLP training
```

At **inference time** (`vector_from_flow`, `preprocess.py:94-108`) the pipeline diverges deliberately: missing/non-numeric/non-finite values are **zero-filled** rather than dropped, so a single noisy live flow can never crash inference — documented as an intentional train/inference asymmetry, not an inconsistency. A `FEATURE_TRANSFORM_VERSION = "v1"` constant is persisted into `metrics.json` for traceability.

No tokenization/embedding step exists in this pipeline (it is entirely tabular numeric data) — embeddings only apply to the separate RAG pipeline (§5.3), which chunks MITRE ATT&CK documents, not flow data. No data augmentation or synthetic data generation is used for the detection model (the synthetic fixture in §6.3 is for testing pipeline mechanics only, not augmentation).

---

## 8. Algorithms and mathematical components

**Risk scoring** (`app/services/risk.py:37-57`) — weighted linear combination, clamped to [0,1]:

risk = clip( w1·confidence + w2·severity + w3·asset_value + w4·correlation, 0, 1 )

Default weights (`app/config.py`): w1=0.5, w2=0.4, w3=0.05, w4=0.05. `asset_value` is currently always 0 (no data source implemented). Risk bands: Low <0.3, Medium [0.3,0.7), High [0.7,0.85), Critical ≥0.85.

**Correlation weight** (`app/services/correlation.py:55-61`) — linear normalization of alert count n in a correlated incident:

correlation_weight = min(1, max(0, (n-1)/4))

**Explanation Faithfulness Metric (EFM)** (`app/services/efm.py:33-81`) — see §5.5 for the full derivation. In summary, with C = claimed feature set, T = true top-k SHAP feature set, H = hallucination rate:

ANA_pen = max(0, |C∩T|/|T| - λ·H),   EFM = α·ANA_pen + (1-α)·PC

with α = λ = 0.5 by default, and PC (perturbation consistency) computed empirically by re-running the model after removing the claimed features.

**SHAP attribution** — standard TreeSHAP (Lundberg & Lee), computed via `shap.TreeExplainer`; not re-derived by SENTILEX, used as a library. Returns, for predicted class c: φ_i per feature i such that Σφ_i + φ_0 = f_c(x) (base value + contributions = model output), consumed at raw feature scale.

**RAG retrieval** — nearest-neighbor search over embedded MITRE ATT&CK documents; the similarity function is Chroma's library default (cosine, per its default HNSW index) and is **not explicitly configured** in SENTILEX's own code — see §5.3.

**Ensemble agreement (v2)** (`app/v2/defense/ensemble_explainer.py:15-23`) — Jaccard index of two top-k feature sets S_SHAP, S_LIME:

J = |S_SHAP ∩ S_LIME| / |S_SHAP ∪ S_LIME|

**Stability (v2)** (`app/v2/defense/stability_monitor.py:21-54`) — mean Jaccard overlap between the baseline top-k SHAP set and n=5 Gaussian-perturbed re-computations (perturbation magnitude 1% of feature value by default).

**RL reward decomposition (v2)** (`app/v2/rl/common.py:72-96`, quoted verbatim from source):

```python
severity_frac = ACTION_SEVERITY[action_type] / MAX_SEVERITY
containment = severity_frac * risk_score
collateral_disruption = severity_frac
false_block_cost = (1.0 - confidence) * severity_frac
latency_penalty = 0.0 if action_type == "SUGGEST_ONLY" else 0.05
total = (
    weights.w_c * containment
    - weights.w_d * collateral_disruption
    - weights.w_f * false_block_cost
    - weights.w_l * latency_penalty
)
```

**RL policy uncertainty (v2)** (`app/v2/rl/policy_service.py:34-40`) — normalized entropy of the softmax over Q-values, used to defer to a human above a 0.85 threshold.

**Counterfactual search (v2)** (`app/v2/explain/counterfactual.py:45-123`) — not a closed-form optimization; a greedy per-feature binary search (12 steps) over the interval between the real value and the LIME-background mean, committing the first feature-set that flips the real model's prediction to BENIGN. This is a bounded heuristic, explicitly not claimed as globally optimal.

**Human-study statistics (v2)** (`app/v2/study/analysis.py`) — Spearman's ρ (human rating vs. EFM correlation), a from-scratch Fleiss' κ implementation (inter-rater agreement), Kendall's τ (ranking stability under EFM parameter sweeps), and ROC-AUC (ablation: ANA-only vs. PC-only vs. full EFM separating planted vs. real narratives). All are standard statistical formulas from `scipy`/`sklearn`, applied to SENTILEX-specific data — not novel mathematics in themselves.

**Not mathematically distinct enough to formalize further:** MITRE ATT&CK mapping (static dict lookup), alert correlation (rule-based windowing, no scoring function beyond the weight above), RBAC (boolean role-membership check).

---

## 9. API analysis

### 9.1 Core (v1) endpoints

| Method | Endpoint | Purpose | Auth | Source |
|---|---|---|---|---|
| GET | `/health` | Liveness check | None | `main.py:130` |
| GET | `/version` | App/LLM/enforcer/DB metadata | None | `main.py:135` |
| GET | `/public/summary` | Unauthenticated landing-page aggregate stats | None | `main.py:146` |
| POST | `/auth/login` | Email/password → JWT pair | None (credentials) | `routers/auth.py:19` |
| POST | `/auth/refresh` | Refresh token → new JWT pair | Refresh token | `routers/auth.py:31` |
| GET | `/auth/me` | Current user profile | Bearer (any role) | `routers/auth.py:48` |
| GET | `/alerts`, `/alerts/{id}` | List/get alerts | Bearer | `routers/alerts.py` |
| POST | `/alerts/{id}/ack` | Acknowledge alert | Bearer | `routers/alerts.py:93` |
| GET | `/alerts/{id}/explanation` | SHAP/LIME attribution | Bearer | `routers/alerts.py:112` |
| POST | `/alerts/{id}/perturb` | Feature-removal perturbation test | Bearer | `routers/alerts.py:145` |
| GET | `/actions`, `/actions/{id}` | List/get prevention actions | Bearer | `routers/actions.py` |
| POST | `/actions/{id}/approve\|reject\|rollback` | Approval workflow | `analyst`/`admin` | `routers/actions.py` |
| POST | `/actions/manual` | Analyst-initiated manual action | `analyst`/`admin` | `routers/actions.py:92` |
| GET/POST | `/admin/safe-mode`, `/admin/thresholds` | Global safe-mode + per-class thresholds | `admin` | `routers/admin.py` |
| GET/POST/PUT | `/policies`, `/policies/{id}` | Prevention policy CRUD | `admin` | `routers/admin.py` |
| GET | `/narratives`, `/narratives/{alert_id}` | LLM narratives | Bearer (list: `analyst`/`admin`/`researcher`) | `routers/narratives.py` |
| POST | `/narratives/{id}/feedback` | Faithful/unfaithful feedback → audit log | Bearer | `routers/narratives.py:74` |
| GET | `/incidents`, `/incidents/{id}` | Correlated incidents | Bearer | `routers/incidents.py` |
| WS | `/stream` | Live event push | JWT via `?token=` | `routers/stream.py` |
| GET | `/audit` | Append-only audit trail | `admin` | `routers/audit.py` |
| GET | `/threat-techniques` | MITRE ATT&CK reference data | Bearer | `routers/threat_techniques.py` |
| POST | `/experiments/replay` | Replay a dataset through the full pipeline | `researcher`/`admin` | `routers/experiments.py:24` |
| GET | `/experiments/metrics?exp=E1..E6` | Real E1–E6 metric computation (JSON/CSV) | `researcher`/`admin` | `routers/experiments.py:76` |

### 9.2 v2 research endpoints

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| POST | `/v2/adversarial/run` | Run scaffolding/evasion attack on a real alert | `researcher`/`admin` |
| GET | `/v2/defense/report`, `/v2/adversarial/metrics` | Manipulation detection, E7 metrics | `researcher`/`admin` |
| GET | `/v2/datasets/status` | Real file-existence check per dataset | any authenticated |
| GET | `/v2/datasets/baseline-comparison` | ADFA-vs-Gaspar2024 (currently `available:false`) | any authenticated |
| GET | `/v2/narratives/e8-metrics` | Single vs. multi-agent comparison | `researcher`/`admin` |
| POST | `/v2/narratives/{alert_id}/multiagent` | Generate multi-agent narrative | `researcher`/`admin` |
| GET | `/v2/narratives/{alert_id}/trace` | Agent trace | `researcher`/`admin` |
| GET | `/v2/recourse/{alert_id}` | Counterfactual + contrastive recourse | any authenticated |
| POST | `/v2/rl/train` | Train/persist a new DQN checkpoint | `researcher`/`admin` |
| GET | `/v2/rl/compare/{alert_id}` | RL vs. static policy | any authenticated |
| POST | `/v2/study/build` | Build EFM-validation stimuli | `researcher`/`admin` |
| GET | `/v2/study/export` | Blind survey pack | `researcher`/`admin` |
| POST | `/v2/study/responses` | Submit Likert rating | any authenticated |
| GET | `/v2/study/results` | Full study analysis | `researcher`/`admin` |

Request/response bodies are fully typed Pydantic models (`app/schemas/*.py`, `app/schemas/v2_*.py`); no raw/untyped JSON endpoints were found. All ORM access is via SQLAlchemy (no raw SQL string interpolation observed).

---

## 10. Database analysis

**Technology:** SQLite by default (`sqlite:///./sentinelx.db`), via SQLAlchemy 2.0 + Alembic; `DATABASE_URL` is DB-agnostic in code, but no Postgres driver ships in `requirements.txt` (gap — see §3). Live file `BACKEND/sentinelx.db` verified to contain real, non-trivial data: 97 flows, 56 alerts, 56 attributions, 56 narratives, 57 actions, 58 approvals, 56 incidents, 68 audit_log entries, 2 firewall_rules, 1 user, 4 policies, 3 threat_techniques, 4 model_versions, 1 system_setting, 2 rollbacks; **`study_stimuli`, `study_responses`, and `rl_checkpoints` are all empty (0 rows)** — those v2 subsystems are implemented but not yet exercised against real study participants/persisted checkpoints in this database.

**19 tables**, all with `String(36)` UUID primary keys:

`users, flows, attributions, incidents, incident_alerts (join), policies, actions, approvals, firewall_rules, threat_techniques, audit_logs, rollbacks, system_settings, alerts, study_responses, study_stimuli, rl_checkpoints, model_versions, narratives`

Key relationships: `alerts.flow_id → flows.id`; `alerts.model_version_id → model_versions.id`; `attributions.alert_id → alerts.id` (1:1); `actions.alert_id → alerts.id`; `actions.incident_id → incidents.id` (nullable); `actions.policy_id → policies.id` (nullable); `approvals.action_id → actions.id`; `firewall_rules.created_by_action → actions.id` (nullable); `rollbacks.action_id → actions.id`; `narratives.alert_id → alerts.id`; `narratives.action_id → actions.id` (nullable); `study_responses.stimulus_id → study_stimuli.id`; `study_stimuli.alert_id → alerts.id`; `incident_alerts` join table on `(incident_id, alert_id)`.

**Migration history:** 8 chained Alembic revisions, from an initial 13-table schema through incremental additions (`duplicate_count`, `dataset`, `attack_suspected`, multi-agent columns, study tables, `rl_checkpoints`). No drift found between the models and the migration chain.

**Indexes:** `flows(ts, src_ip)`, `incidents(src_ip, ts_start)`, `actions(status, created_at)`, `firewall_rules(target, active)`, `alerts(ts, predicted_class, status)`, `audit_logs(ts, actor_id)`, `narratives(flagged)`, `attributions.alert_id` unique.

**Vector storage:** separate from the relational DB — ChromaDB persisted at `BACKEND/chroma/` (see §5.3), not part of `sentinelx.db`.

**Caching:** **No Redis or dedicated cache layer is implemented.** `QUEUE_BACKEND=redis` is a documented-but-unbuilt future option (`app/workers/narration_worker.py` comment); the only caching present is Python-level module-singleton ML-artifact loading (`app/services/detection.py`) and `functools.lru_cache` on the settings object (`app/config.py:86`).

---

## 11. Security

### Implemented

- **Password hashing:** bcrypt via passlib (`app/auth/security.py:8,11-16`) — real salted hash, not reversible.
- **Authentication:** stateless JWT (HS256, python-jose), typed access/refresh tokens with expiry (30 min / 7 days default); WebSocket auth uses the same JWT via query param. `app/auth/security.py`, `app/auth/deps.py`, `routers/stream.py`.
- **Authorization (RBAC):** server-side `require_role(*roles)` FastAPI dependency, applied per-route; 4 fixed roles (`viewer/analyst/admin/researcher`) stored as a plain string column, no separate permissions table. `app/auth/deps.py:30-38`.
- **Input validation:** Pydantic schemas on every request body; regex/range-constrained query params (`Query(50, ge=1, le=500)`, `pattern="^(shap|lime)$"`). Real, enforced (422 on violation), not a stub.
- **Audit logging:** append-only `audit_logs` table, written only through one service function, no update/delete route exists anywhere in the routers.
- **CORS:** explicitly configured, but wide-open (`allow_origins=["*"]`); code comment argues this is acceptable because auth is bearer-token (not cookie) based (`allow_credentials=False`).

### Absent (not found in the repository)

- **No rate limiting** anywhere (no `slowapi`/throttling middleware; no login brute-force protection/lockout).
- **No token revocation/blacklist** — logout is a client-side `localStorage` clear only; access tokens remain valid until natural expiry.
- **No secrets manager** — secrets are plain environment variables; **`JWT_SECRET` ships with an insecure literal default (`"changeme-dev-secret"`)** in both `app/config.py` and `docker-compose.yml`, overridable but not forced.
- **No TLS/HTTPS termination** configured anywhere in the repo (no cert handling in either Dockerfile/compose).
- **No MFA, OAuth/SSO, CSRF protection, or security-headers middleware** (`Strict-Transport-Security`, `X-Frame-Options`, etc.).
- **Enforcement is 100% simulated** (see §2, §4.1) — no real firewall/network/OS-level action is ever taken; `SimulatedEnforcer`'s own docstring: *"For the demo enforcer this IS the firewall."* Pluggable `iptables`/`cloud` enforcer interfaces are referenced in config but have no corresponding implementation classes.
- **Default seeded credentials** (`admin@sentinelx.local` / `ChangeMe123!`) are a known, documented default — appropriate for a demo, a real deployment risk if unchanged.

---

## 12. Experimental capability

**Test suite:** 219 tests collected across 23 files in `BACKEND/tests/`. Run read-only during this audit (2026-08-17, Python 3.11.9, real virtualenv): **218 passed, 1 skipped, 0 failed, in 756 s.** No repository files were modified by the run (all trained-artifact outputs are gitignored). The single skip is `test_gt_w6b_pipeline_dataset_agnostic_on_unsw`, honestly skipped because UNSW-NB15 data is not present locally.

**Test categories found:**
- **"Golden" regression tests** — exact numeric reproduction of worked examples documented in `DOCS/V_1/AI_GOLDEN_TESTS.md` / `DOCS/V_2/V2_GOLDEN_TESTS.md` (e.g. `test_efm_golden.py`: `efm == pytest.approx(0.583, abs=0.001)`; `test_xpe_golden.py`: exact risk-score/band checks; `test_v2_study.py`: `fleiss_kappa(...) == pytest.approx(-1/3, abs=1e-6)`; `test_v2_rl.py`: hand-computed reward `0.0567`).
- **Integration tests** exercising real SHAP/LIME/XGBoost/DQN/RAG computation end-to-end (via HTTP `TestClient` and a temp SQLite DB), asserting *shape/range/relational* properties (e.g. `0 ≤ confidence ≤ 1`, `attack_success_rate_with_defense ≤ attack_success_rate`) rather than fixed accuracy targets.
- **Unit tests** for preprocessing, RBAC, narrative parsing/fallback logic, correlation math.

**Dedicated experiments API** (`GET /experiments/metrics?exp=E1..E6`, `/v2/adversarial/metrics` (E7), `/v2/narratives/e8-metrics` (E8), `/v2/study/results` (E10-adjacent)): backed by **real computation throughout** — E1 reads `train.py`'s real sklearn/XGBoost confusion-matrix output; E2 re-runs real perturbations; E3 averages real stored EFM values; E4 counts real DB rows; E6 uses real `time.perf_counter()` samples. Unavailable states (e.g. a dataset's model not yet trained) return honest HTTP 404/501/503 errors rather than placeholder numbers — verified in `app/routers/experiments.py` and `app/v2/data/service.py`.

**What is *not* currently measured:** there is **no held-out benchmark evaluation against a fixed accuracy/F1/AUC target anywhere in the test suite or codebase.** The one classical-ML metrics computation that exists (`train.py`'s `per_class_metrics`, real accuracy/precision/recall/specificity/F1/confusion-matrix) currently reflects, in the checked-in `metrics.json`, a training run against the 120-row **synthetic** test fixture, not the real CICIDS2017 data present in `DATASETS/RAW_INSCOPE/` — a full training run against the real dataset (via `python train.py --data-dir DATASETS/RAW_INSCOPE`) has not been captured in this audit. Latency/throughput measurement exists (`app/services/latency.py`) but is in-process, resets on restart, and is not persisted or benchmarked against a target.

---

## 13. Baselines

- **Internal baseline:** the Keras MLP is trained alongside XGBoost on identical data/features specifically to "mirror the base paper" (per code comments), i.e., it functions as an internal comparison point for the primary XGBoost model. `train.py`.
- **External baseline (Gaspar 2024, ADFA-LD):** implemented in `app/v2/data/service.py` (`baseline_comparison()`), but **currently returns `sentinelx: None, gaspar_2024: None, available: False`** because neither the ADFA-LD raw data nor the `gaspar_2024_reference.json` file exist in the repository. **No populated baseline comparison currently exists.**
- Numbers such as CORTEX's "24.9%→14.2% false-positive rate" (cited in `DOCS/V_2/W2_MULTIAGENT.md`) or ARCS's "27%/31%" figures (cited in `DOCS/V_2/W5_RL_PREVENTION.md`) are **external literature values attributed to other published systems, not SENTILEX's own results** — they should not be conflated with SENTILEX baseline comparisons.

**Conclusion for §13 per the task's explicit instruction:** beyond the internal XGBoost-vs-MLP comparison, **no baseline comparison against another published intrusion-detection or explainability system currently produces numbers in this repository.**

---

## 14. Current results

**No validated, publication-ready experimental results exist in this repository.** Specifically:

| Candidate "result" | What it actually is | Source |
|---|---|---|
| `EFM ≈ 0.583` (GT-3) | A **hand-computed worked example** used as a unit-test target value, not a result from running the system on real data | `DOCS/V_1/AI_GOLDEN_TESTS.md`, `BACKEND/tests/test_efm_golden.py` |
| `app/ml/artifacts/metrics.json` | Real sklearn output, but from training on the **120-row synthetic test fixture** (explicitly labeled "meaningless as research results" by its own generator script), not the real CICIDS2017 data | `BACKEND/tests/fixtures/generate_synthetic_fixture.py`, `app/ml/artifacts/metrics.json` |
| `218 passed, 1 skipped` (test suite) | Software-correctness verification, observed 2026-08-17 during this audit — **not an experimental/benchmark result** | This audit, read-only `pytest` run |
| Gaspar 2024 comparison | Structurally implemented, currently empty (`available: false`) — no numbers | §13 above |
| E7 (adversarial), E8 (multi-agent), E10 (study) metrics endpoints | Real computation code exists and is exercised by tests on small (n≤5) samples or `sample_size` parameters, but **no large-scale run with reported, reproducible numbers exists in the repository** as of this audit | `app/v2/adversarial/service.py`, `app/v2/agents/service.py`, `app/v2/study/analysis.py` |
| Human-subject study (W4) | 0 rows in `study_stimuli`/`study_responses` — **the study has not been conducted** | `BACKEND/sentinelx.db` row counts (this audit) |

---

## 15. Potential research contribution

### Clearly implemented (demonstrable in code today)

- A justification-before-action architecture for automated IPS decisions (the "Justification Object," `xpe.py`), with a working approval/rollback/TTL/safe-mode state machine.
- A working, end-to-end explainable detection → narrative → faithfulness-scoring pipeline (SHAP → LLM narrative with anti-hallucination prompt constraints → EFM scoring), including a documented, tested fallback path that structurally cannot hallucinate.
- A functioning adversarial-attack-and-defense pair specifically targeting the *explanation* layer (not just the classifier), with measurable EFM degradation under attack and an ensemble/stability-based detector.
- A working three-agent LLM narrative pipeline with a real post-hoc consistency filter (Coordinator Agent), independently comparable to the single-agent baseline via E8.
- A working RL (DQN) prevention-policy research environment reusing the production simulated-enforcement code, with a real trained checkpoint.
- Working counterfactual/contrastive recourse generation grounded in the same real model and real SHAP evidence used elsewhere in the system.
- A working human-subject-study data-collection and statistical-analysis pipeline (blind export, Likert collection, Spearman/Fleiss-κ/Kendall-τ/AUC), ready to run but not yet run.

### Potential contributions (need real experimentation to substantiate)

- EFM validated against actual human faithfulness judgments (requires running the W4 study — currently 0 participants).
- Cross-dataset generalization claims (requires obtaining UNSW-NB15/CIC-IoT-2023/ADFA-LD data and the Gaspar 2024 reference).
- Quantified adversarial-robustness claims at scale (current E7 runs are small-sample, `sample_size≈5`).
- Quantified multi-agent-vs-single-agent narrative-quality claims at scale (E8 is similarly small-sample).
- RL-vs-static prevention-policy effectiveness at scale (current training is 3 seeds × 4000 timesteps — a small research-scale run, not a converged/benchmarked policy).
- Real-CICIDS2017-trained detection metrics (current `metrics.json` reflects the synthetic test fixture, not the real dataset shipped in `DATASETS/`).

### Not sufficient for novelty claims on their own

- SHAP/LIME application to a tabular IDS classifier (standard, well-published technique).
- JWT + RBAC + FastAPI CRUD architecture (standard engineering, not a research contribution).
- The RAG pipeline architecture itself (single-document-per-technique retrieval over ChromaDB is a standard, simple RAG pattern).
- Rule-based alert correlation and linear risk scoring (explicitly simple/interpretable by the project's own design intent, not claimed as novel by the docs).
- Using XGBoost/Keras MLP as classifiers (standard model choices for tabular IDS data).

The project's own internal reconciliation memo (`DOCS/VERIFICATION_AND_RECONCILIATION_MEMO.md`) independently reaches a similar conclusion for the EFM claim specifically, instructing that it be positioned as *"the first metric (to our knowledge) that binds a generated narrative to numeric attribution AND model sensitivity AND ATT&CK grounding in the IDS/IPS prevention setting"* rather than an unqualified "first faithfulness metric" claim — see §17.

---

## 16. Research gaps that may need investigating (not confirmed gaps — starting points only)

| Area | Why it may matter | Related SENTILEX component | What to search for |
|---|---|---|---|
| Explainability specifically for *prevention* actions (vs. detection) | The project's own literature review calls XAI-for-IDS "mature/saturated" but XAI-for-IPS "sparse" | `xpe.py`, Justification Object | Papers on explainable automated response/SOAR, not just explainable classification |
| Faithfulness metrics for generated text explanations | EFM needs to be positioned relative to existing faithfulness-evaluation literature, not presented as unprecedented | `efm.py` | ERASER (DeYoung et al. 2020), Jacovi & Goldberg 2020 "Towards Faithfully Interpretable NLP Systems," comprehensiveness/sufficiency metrics |
| Adversarial attacks on post-hoc tabular explanations | W1 reproduces a known attack (Slack et al. 2020) in a new (IDS) setting | `app/v2/adversarial/` | Follow-up work on SHAP/LIME manipulation, detection/defense methods beyond ensemble-agreement |
| LLM-based multi-agent security-operations reasoning | An active, fast-moving area per the project's own literature review | `app/v2/agents/` | Recent (2024–2026) work on multi-agent SOC copilots, agent-trace faithfulness |
| RL for automated intrusion-response action selection | Established but still-developing subfield | `app/v2/rl/` | Hammar & Stadler-style RL-for-response papers, reward-shaping for security actions |
| Human-centered evaluation of security XAI (trust, comprehension) | The W4 study, if run, would be a direct contribution here — but is not yet run | `app/v2/study/` | Human-subject XAI evaluation methodology, particularly in security contexts |
| Cross-dataset generalization of IDS classifiers | Common criticism of single-dataset IDS papers, per the project's own docs | `app/v2/data/`, currently data-gated | Cross-dataset IDS benchmarking papers, domain-shift analysis |

---

## 17. Missing information for a research paper — checklist

### Technical information missing
- A completed run of `train.py` against the real CICIDS2017 data in `DATASETS/RAW_INSCOPE/` with results captured separately from the synthetic-fixture `metrics.json`.
- A stated embedding dimension and similarity metric for the RAG pipeline (currently implicit/library-default, not asserted in code — §5.3).

### Dataset information missing
- License/citation metadata for the shipped CICIDS2017 parquet files (none ships with the data itself).
- UNSW-NB15, CIC-IoT-2023, and ADFA-LD raw data files (loaders are ready; data is not present).
- The Gaspar 2024 reference JSON needed for the ADFA baseline comparison.

### Experimental information missing
- Any large-sample (not n≈5) run of E7 (adversarial), E8 (multi-agent), E11 (RL).
- Any run of the W4 human-subject study (currently 0 participants/0 responses).
- A benchmark run against real CICIDS2017 with reported accuracy/precision/recall/F1/confusion matrix.

### Baseline comparisons missing
- A populated SENTILEX-vs-Gaspar-2024 comparison table.
- Any comparison against other published IDS/XAI systems beyond the internal XGBoost-vs-MLP pair.

### Evaluation metrics missing
- No accuracy/F1/AUC target has been benchmarked against real data in this repository as of this audit.
- No formal precision/recall/ROC-AUC for the detection model on the real dataset (only on the synthetic fixture).

### Literature/references missing
- **Independent verification of every arXiv citation used across `DOCS/`** — the project's own `DOCS/VERIFICATION_AND_RECONCILIATION_MEMO.md` explicitly flags this as an open, "blocking issue for submission," warning that "arXiv IDs [may be] future-dated, auto-generated, or misattributed."
- A properly framed positioning of EFM against ERASER and Jacovi & Goldberg 2020 (instructed by the same memo, not yet executed).

### Mathematical formulation missing
- None of the core formulas are missing from the code (risk, EFM, correlation weight, RL reward are all implemented and quoted in §8) — what's missing is a peer-reviewed derivation/justification for the specific weight choices (e.g., why α=λ=0.5, why the linear risk weights are 0.5/0.4/0.05/0.05), which currently appear to be design defaults rather than empirically tuned or theoretically derived values.

### Architecture diagrams missing
- No formal architecture diagram exists inside the repository itself (the diagram in §2 above was constructed for this audit from source code, not copied from an existing project artifact).

### Other missing information
- A stated formal threat model / limitations section beyond the scattered docstring-level caveats found throughout the code and `DOCS/`.
- Confirmation of which LLM provider/model was actually used for any given generated narrative in the database (the `Narrative.llm_provider`/`model_name` fields exist and are populated per-row, but no aggregate audit of provider/model distribution across the 56 stored narratives was performed in this audit).

---

## 18. Final research-oriented summary

1. **Description:** SENTILEX is a FastAPI/React intrusion detection and simulated-prevention system that pairs a trained XGBoost/Keras-MLP classifier over CICIDS2017-shaped network flow data with a SHAP/LIME explanation layer, a rule-gated automated-prevention engine, and an LLM-generated, retrieval-grounded natural-language narrative whose faithfulness to the numeric evidence is scored by a custom metric (EFM); a substantial "v2" research layer adds adversarial-robustness testing, multi-agent LLM narration, counterfactual recourse, RL-based prevention-policy research, cross-dataset tooling, and human-subject-study infrastructure.
2. **Problem being solved:** the explainability and trust gap in ML-based intrusion detection and, specifically, automated prevention decisions, which the project's own literature review identifies as comparatively under-addressed relative to detection-only XAI.
3. **Current technical approach:** a modular-monolith FastAPI backend with a strict pipeline (detect → correlate → score risk → explain → gate/justify → simulate-enforce → retrieve context → narrate → score faithfulness), backed by a real SQLite database with real accumulated data (56 alerts/actions/narratives at the time of this audit), and a comprehensive (219-test, currently 218-passing) automated test suite including exact "golden" reproductions of documented worked examples.
4. **Main technologies:** FastAPI, SQLAlchemy/Alembic, XGBoost, TensorFlow/Keras, SHAP, LIME, ChromaDB + sentence-transformers, Ollama/Anthropic/OpenAI LLMs, Gymnasium + Stable-Baselines3, React/Vite/TypeScript.
5. **AI/ML methods:** gradient-boosted-tree and MLP classification; TreeSHAP and LIME post-hoc explanation; retrieval-augmented LLM generation with strict anti-hallucination prompting and deterministic fallback; a custom composite faithfulness metric (EFM); (v2) a published explanation-fooling attack reproduction, a multi-agent LLM consistency-filtering pipeline, a Wachter-inspired counterfactual search, and DQN reinforcement learning over a custom Gymnasium environment.
6. **Dataset:** CICIDS2017 (verified programmatically during this audit: 8 files, ~2.3M total rows, standard 78-column CICFlowMeter schema), scoped in training to 7 of its label classes; UNSW-NB15/CIC-IoT-2023/ADFA-LD loaders exist but their data does not ship with the repository.
7. **Current evaluation:** software-correctness testing only (219 tests, 218 passing as of 2026-08-17) plus exact reproduction of hand-computed worked examples ("golden tests"); **no benchmark evaluation against real CICIDS2017 data or any external baseline has been run and captured in this repository as of this audit.**
8. **Possible contribution:** most plausibly the Justification-Object-gated prevention architecture (C1) combined with the EFM faithfulness metric (C3), *if* EFM is carefully positioned relative to prior faithfulness-metric literature (ERASER, Jacovi & Goldberg) and validated against the not-yet-run human-subject study (W4); secondarily, the adversarial-attack/defense results on explanation faithfulness (W1) and the multi-agent-vs-single-agent narrative comparison (W2), both currently only small-sample-tested.
9. **Major limitations:** no real-dataset detection-accuracy benchmark yet captured; no populated external baseline comparison; the human-validation study for the paper's central novelty metric (EFM) has zero participants so far; enforcement is entirely simulated (no real-world deployment validation); several literature citations in the project's own docs are explicitly flagged by the project itself as unverified.
10. **Most important experiments to run before publication:** (a) a full `train.py` run against the real `DATASETS/RAW_INSCOPE/` CICIDS2017 data with captured, reported metrics; (b) the W4 human-subject faithfulness study at a real participant sample size, to actually validate EFM against human judgment; (c) larger-sample E7/E8/E11 runs (adversarial, multi-agent, RL) than the current n≈5 smoke-test scale; (d) independent verification of every literature citation currently used to motivate the work, per the project's own flagged concern; (e) if feasible, acquisition of at least one secondary dataset (UNSW-NB15, CIC-IoT-2023, or ADFA-LD) to substantiate any generalization claim.

---

*Prepared as a factual technical audit to support later research-paper drafting. No project files were modified in the course of this analysis. All findings above trace to specific files in the repository as cited; anything not explicitly cited to a file was marked "Not found in the repository."*
