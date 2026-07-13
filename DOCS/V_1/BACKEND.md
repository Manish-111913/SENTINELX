# SENTINELX — Backend Documentation

> Document 11. FastAPI. This is the spec Claude Code / Copilot will build against.

---

## 1. Structure (modular monolith)
```
backend/
  app/
    main.py                 # FastAPI app, startup (load models), routers
    config.py               # env-driven settings (DB, LLM_PROVIDER, ENFORCER, ...)
    db.py                   # engine/session (SQLite|Postgres via DATABASE_URL)
    models/                 # SQLAlchemy models (see DATABASE.md)
    schemas/                # Pydantic request/response
    auth/                   # JWT, password hashing, RBAC dependency
    routers/                # auth, alerts, incidents, actions, approvals,
                            # policies, explanations, narratives, admin, health,
                            # experiments, stream(ws)
    services/
      ingestion.py          # FlowSource: replay|generator|live
      preprocess.py         # versioned feature transform
      detection.py          # xgboost + mlp inference
      explain.py            # SHAP + LIME + perturbation
      correlation.py        # incidents
      risk.py               # transparent risk score
      xpe.py                # action selection + JustificationObject + gates
      enforcer/             # SimulatedEnforcer | IptablesEnforcer | CloudEnforcer
      llm/                  # LLMClient: OllamaClient | AnthropicClient | OpenAIClient
      rag.py                # Chroma + embeddings + retrieval
      narrate.py            # grounded narrative generation
      efm.py                # Explanation Faithfulness Metric (C3)
      audit.py              # append-only logging
    workers/
      narration_worker.py   # async: narrate + EFM off the hot path
    ml/artifacts/           # xgboost.pkl, mlp.keras, scaler.pkl, feature_names.json, shap explainer
  alembic/                  # migrations + seed
  tests/
  Dockerfile
  requirements.txt
```

## 2. Core dependencies
`fastapi, uvicorn, pydantic, sqlalchemy, alembic, python-jose[cryptography], passlib[bcrypt], xgboost, scikit-learn, tensorflow-cpu (or keras), shap, lime, pandas, numpy, chromadb, sentence-transformers, httpx (ollama/api), python-multipart, websockets`. Pin versions.

## 3. Auth & RBAC
- JWT (access + refresh). Passwords hashed (argon2/bcrypt).
- `require_role(*roles)` FastAPI dependency on every protected route. RBAC enforced **server-side**, never trust the frontend.
- Roles per SRS §4.

## 4. API surface (representative — full OpenAPI auto-generated)

### Auth
- `POST /auth/login` → tokens
- `POST /auth/refresh`
- `GET /auth/me`

### Alerts & explanations
- `GET /alerts?from&to&class&status&severity` (paginated)
- `GET /alerts/{id}` → alert + attribution
- `GET /alerts/{id}/explanation?method=shap|lime` → attribution object (LIME computed on demand)
- `POST /alerts/{id}/perturb` → perturbation result (E2/PC)
- `POST /alerts/{id}/ack`

### Incidents
- `GET /incidents`, `GET /incidents/{id}` (with member alerts + timeline)

### Prevention / actions
- `GET /actions?status` (pending/applied/…)
- `GET /actions/{id}` → full Justification Object + narrative + EFM
- `POST /actions/{id}/approve` (analyst+) → executes
- `POST /actions/{id}/reject` (analyst+)
- `POST /actions/{id}/rollback`
- `POST /actions/manual` (analyst+) → manually trigger an action (still builds a JustificationObject)

### Narratives
- `GET /narratives/{alert_id}?audience=analyst|exec`
- `POST /narratives/{id}/feedback` (faithful/unfaithful)

### Policies & admin
- `GET/POST/PUT /policies` (admin)
- `POST /admin/safe-mode` (admin) toggle
- `GET/POST /admin/thresholds` (admin)
- `GET/POST /admin/users` (admin)
- `GET /admin/drift`

### Health & experiments
- `GET /health`, `GET /version` (model versions, providers)
- `POST /experiments/replay` (researcher) → start a CICIDS replay
- `GET /experiments/metrics?exp=E1|E2|E3|E4` → export
- `GET /audit?filters` (auditor/admin, read-only)

### Streaming
- `WS /stream` → pushes new alerts, new pending actions, applied/rolled-back events.

## 5. Request pipeline wiring
On each ingested flow, `ingestion` calls the pipeline (`preprocess→detection→explain→alert→correlation→risk→xpe`). XPE either executes (via enforcer), queues an approval, or records a suggestion. The narration worker picks up new alerts/actions to generate narrative+EFM, then emits a WS update.

## 6. Validation, rate limiting, logging
- Pydantic validates all input. 
- Rate-limit auth + experiment endpoints (slowapi or simple middleware).
- Structured JSON logs with per-stage timing (feeds E6).
- Every state change → `audit.log(...)`.

## 7. Config (env)
```
DATABASE_URL=sqlite:///./sentinelx.db        # or postgresql://...
LLM_PROVIDER=ollama                          # ollama|anthropic|openai
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
ANTHROPIC_API_KEY=...                        # only if provider=anthropic
ENFORCER=simulated                           # simulated|iptables|cloud
QUEUE_BACKEND=inprocess                       # inprocess|redis
EFM_THRESHOLD=0.6
JWT_SECRET=...
```

## 8. Testing
- Unit: preprocess determinism, detection output shape, risk math, XPE gating, EFM math, enforcer apply/rollback.
- Integration: replay a small attack file → assert alerts, one action, valid justification, rollback restores state.
- Contract: OpenAPI schema stable for the frontend.

## 9. Local run
`uvicorn app.main:app --reload` after `alembic upgrade head` + seed. Or `docker compose up`.
