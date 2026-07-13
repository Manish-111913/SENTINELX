# SENTINELX — Backend & AI Build Prompts (Claude Code / Copilot)

> Document 15. Paste these into Claude Code (or Copilot Chat in your IDE) **in order**. Each prompt says exactly **which docs to attach** as context. Build in the same sequence as the roadmap so you always have a runnable system.

**Setup once:** put the whole `SENTINELX/` docs folder in your repo (e.g., `/docs`). In Claude Code, attach files with `@docs/...`. Always keep `00_README_START_HERE.md` attached so the tool never loses the novelty triangle and the "nothing faked" rules.

**Global instruction to prepend to every prompt:**
> *"You are building SENTINELX, a local-first explainable IDS/IPS in Python/FastAPI. Follow the attached docs exactly. Never hardcode results or fake data — every value must come from real computation or the DB. Keep provider/enforcer/DB pluggable via env. Write tests for what you build. Ask before inventing anything not in the docs."*

---

## P0 — Scaffold
> Attach: `00_README_START_HERE.md`, `04_backend/BACKEND.md`, `12_roadmap/DEVELOPMENT_ROADMAP.md`

```
Create the backend project skeleton exactly as described in BACKEND.md §1:
the folder structure, config.py driven by the env vars in BACKEND.md §7,
db.py that selects SQLite or Postgres from DATABASE_URL, a FastAPI main.py
with a /health and /version endpoint, requirements.txt with pinned versions,
a Dockerfile, and an .env.example with the documented defaults (sqlite,
ollama, simulated enforcer, inprocess queue). Set up Alembic. Do not implement
business logic yet. Give me the commands to run it locally.
```

## P1 — Database + auth + RBAC
> Attach: `06_database/DATABASE.md`, `02_requirements/SRS.md`

```
Implement all SQLAlchemy models from DATABASE.md (users, model_versions,
flows, alerts, attributions, incidents, incident_alerts, policies, actions,
narratives, approvals, rollbacks, firewall_rules, threat_techniques,
audit_logs) with the indexes listed. Create the first Alembic migration and a
seed script that inserts: a default admin user, the default policies, and the
ATT&CK subset into threat_techniques (create a small attack_subset.json with
T1498, T1110, T1046 per THREAT_INTEL.md §2). Implement JWT auth (login,
refresh, /auth/me), password hashing, and a require_role dependency enforcing
the RBAC roles in SRS §4. Audit log must be append-only (no update/delete
route). Add tests for auth + RBAC.
```

## P2 — Detection + baseline (Sprint 1, E1)
> Attach: `07_ai/AI_MODELS.md`, `09_ids/IDS.md`, `01_research/RESEARCH_PAPER_BLUEPRINT.md`

```
Implement the detection layer:
1) A train.py that loads CICIDS2017 CSVs, cleans them (fix column-name
   whitespace, drop inf/NaN, drop leaky columns), does a stratified split with
   a fixed seed, fits a scaler on train, trains an XGBoost multi-class model
   and a Keras MLP baseline (architecture mirroring the base paper), logs
   per-class Accuracy/Precision/Recall/Specificity/F1 and a confusion matrix,
   fits a SHAP TreeExplainer on the XGBoost model, and saves all artifacts to
   ml/artifacts/ (xgboost.pkl, mlp.keras, scaler.pkl, feature_names.json, shap
   explainer) plus a model_versions row.
2) services/preprocess.py implementing the exact versioned feature transform
   (must reuse feature_names.json order).
3) services/detection.py loading artifacts once at startup and exposing
   predict(vector) -> (class, confidence, proba) for both models.
4) services/ingestion.py with a FlowSource interface and a ReplaySource that
   streams rows from a CICIDS csv at a configurable rate.
5) /alerts endpoints and the pipeline step that raises + persists an Alert
   (with model_version) when an attack is predicted above the per-class
   threshold.
Add an /experiments/replay endpoint and /experiments/metrics?exp=E1 that
returns the per-class metrics + confusion matrix. Write tests: preprocessing
determinism and detection output shape. Confirm E1 acceptance: replaying an
attack file produces correct alerts and exportable metrics.
```

## P3 — Explanation L1 (Sprint 2, E2)
> Attach: `08_xai/EXPLAINABLE_AI.md`, `07_ai/AI_MODELS.md`

```
Implement services/explain.py:
- SHAP: use the persisted TreeExplainer to compute top-k (k=10) signed feature
  contributions for a given flow; store as an attribution object on the alert.
- LIME: compute on demand with LimeTabularExplainer (same k).
- Perturbation: given an alert, remove/replace its top-k features, re-run
  detection, and report the prediction change (reproducing the base paper's
  method).
Add endpoints: GET /alerts/{id}/explanation?method=shap|lime and
POST /alerts/{id}/perturb. Add /experiments/metrics?exp=E2 returning
perturbation results in a table matching the base paper's format. Tests:
attribution has k features; perturbation returns before/after predictions.
```

## P4 — Prevention / XPE (Sprint 3, C1, E4)
> Attach: `10_ips/IPS.md`, `08_xai/EXPLAINABLE_AI.md`, `01_research/RESEARCH_PAPER_BLUEPRINT.md` (for the Justification Object schema)

```
Implement the Explainable Prevention Engine:
- services/risk.py: the transparent weighted risk score from IPS.md §3, weights
  from config/policies.
- services/xpe.py: match (class, risk band) to a policy, select action_type +
  autonomy + reversible, and BUILD THE JUSTIFICATION OBJECT (exact schema in
  the Blueprint) before any effect. Apply the gating logic: safe_mode ->
  suggest; ambiguous risk -> approval; else policy autonomy.
- services/enforcer/: an Enforcer interface + SimulatedEnforcer that writes to
  the firewall_rules table (block_ip, rate_limit, isolate_host, lock_account,
  terminate_session[irreversible], quarantine). Each action stores its inverse.
- Endpoints: GET /actions, GET /actions/{id} (full justification),
  POST /actions/{id}/approve|reject|rollback, POST /actions/manual.
  Approvals create rows; rollback executes the inverse; everything audited.
- /admin/safe-mode toggle; /policies CRUD.
- /experiments/metrics?exp=E4: percent of actions with a valid Justification
  Object and rollback success rate.
Tests: high-risk alert -> justified action -> approve -> firewall row ->
rollback restores state; irreversible actions force approval; safe mode
converts actions to suggestions. Confirm C1 + E4 acceptance.
```

## P5 — Threat-intel RAG (supports C2)
> Attach: `11_threat_intel/THREAT_INTEL.md`, `07_ai/AI_MODELS.md`

```
Implement services/rag.py: load threat_techniques into a local Chroma
collection using a local sentence-transformer (all-MiniLM-L6-v2) for
embeddings. Provide retrieve(technique_id, class) that returns the exact
technique doc plus top-3 semantic neighbors (description + mitigation). Add a
one-time index build on startup if the collection is empty. Test retrieval
returns the mapped technique for each attack class.
```

## P6 — Grounded narrative + EFM (Sprint 4, C2, C3, E3)
> Attach: `08_xai/EXPLAINABLE_AI.md`, `07_ai/AI_MODELS.md`

```
Implement the natural-language layer and faithfulness metric:
- services/llm/: an LLMClient Protocol + OllamaClient (calls local Ollama at
  OLLAMA_URL with OLLAMA_MODEL, temperature 0) and stub AnthropicClient/
  OpenAIClient behind the same interface, selected by LLM_PROVIDER.
- services/narrate.py: build the grounded prompt EXACTLY per AI_MODELS §3.3 —
  the model may ONLY reference provided features/values/technique/action, and
  MUST return JSON {narrative, claimed_features, claimed_techniques}. Support
  audience=analyst|exec.
- services/efm.py: implement EFM per EXPLAINABLE_AI §5 — ANA (with hallucination
  penalty λ), PC (perturb the CITED features and check prediction change), and
  EFM = α·ANA_pen + (1-α)·PC. Store efm_ana, efm_pc, efm, flagged on the
  narrative.
- workers/narration_worker.py: async — for each new alert/action, generate the
  narrative, compute EFM, attach, and if EFM < EFM_THRESHOLD set flagged=true
  AND force the related action to approval_required (BR-2). Emit a WS update.
- Endpoints: GET /narratives/{alert_id}?audience, POST /narratives/{id}/feedback,
  /experiments/metrics?exp=E3 (EFM distribution + averages + ANA/PC breakdown).
Tests: narrative JSON parses and claimed_features ⊆ provided features; a
deliberately wrong narrative yields low EFM and gets flagged. Confirm C2+C3+E3.
```

## P7 — Streaming + wiring + full pipeline
> Attach: `03_architecture/SYSTEM_ARCHITECTURE.md`, `04_backend/BACKEND.md`

```
Wire the full analysis pipeline (Architecture §3): on each ingested flow run
preprocess -> detect -> explain -> alert -> correlate -> risk -> xpe -> (act|
queue|suggest), and enqueue narration. Implement services/correlation.py
(window-based incidents) and the WS /stream endpoint pushing new alerts,
pending actions, applied/rolled-back events. Add per-stage timing logs feeding
/experiments/metrics?exp=E6 (latency per stage). Add an integration test: a
small attack file end-to-end produces alert -> justified action -> narrative +
EFM, all visible via the API.
```

## P8 — Compose + local run + docs
> Attach: `12_roadmap/DEVELOPMENT_ROADMAP.md`

```
Finalize docker-compose.yml with services: backend (uvicorn), frontend (the
cloned React app, served static), ollama (with a note to pull the model), and
optional chroma. Ensure `docker compose up` starts everything offline with the
.env defaults. Write a README with: setup, dataset download steps, model
training command, seeding, running, and how to reproduce each experiment
(E1–E6). Verify all SRS acceptance criteria (AC-1..AC-6).
```

---

## Stretch prompts (optional, after the paper's core works)
- **Counterfactuals:** *"Add counterfactual explanations to services/explain.py using the existing perturbation search: for a flagged flow, find the minimal feature change that flips the class to BENIGN, and expose it on the alert detail."*
- **Sigma export:** *"Add an endpoint that turns a detected pattern into a Sigma-style YAML rule for sharing."*
- **ADFA-LD baseline:** *"Add a second training path reproducing the base paper's ADFA-LD pipeline (TF-IDF bigrams + chi²→150 features, binary MLP) and an /experiments/metrics?exp=E1_adfa endpoint so I can produce a head-to-head comparison table with Gaspar 2024."*

---

## Tips for driving Claude Code / Copilot well
- One prompt = one sprint. Don't paste all prompts at once.
- After each prompt, run the tests it wrote and the acceptance check before moving on.
- If it starts to fake data or hardcode a metric, stop it and point at the "nothing faked" rule in `00_README_START_HERE.md`.
- Commit and tag after each milestone (roadmap §3) — this is also your reproducibility evidence for the paper.
