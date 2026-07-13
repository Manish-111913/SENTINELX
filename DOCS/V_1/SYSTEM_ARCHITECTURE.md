# SENTINELX — System Architecture

> Document 4. Local-first design; production path is a config change, not a rewrite.

---

## 1. Guiding principle
**Modular monolith for local dev, service-splittable for production.** You build one FastAPI app organized into clear internal modules (routers/services). Because the boundaries are clean, any hot module (detection, LLM) can later be pulled into its own service without rewriting logic. Do **not** start with microservices — it will sink the FYP.

## 2. High-level components

```
                    ┌────────────────────────────────────────┐
                    │            React Frontend                │
                    │  (built in Firebase Studio, cloned local)│
                    │  Dashboard · Alerts · Explanations ·     │
                    │  Actions/Approvals · Policies · Admin     │
                    └───────────────┬──────────────────────────┘
                                    │ REST + WebSocket/SSE
                    ┌───────────────▼──────────────────────────┐
                    │           FastAPI Backend                 │
                    │                                            │
                    │  Auth/RBAC ── API routers                  │
                    │        │                                   │
                    │  ┌─────▼─────────────────────────────┐     │
                    │  │ Ingestion → Detection → Explain →  │     │
                    │  │ Correlate → Risk → XPE → NL/EFM    │     │
                    │  │        (the analysis pipeline)      │     │
                    │  └─────┬───────────────┬──────────────┘     │
                    │        │               │                    │
                    │   Enforcer iface   LLM client (pluggable)   │
                    └────────┼───────────────┼────────────────────┘
                             │               │
              ┌──────────────▼──┐   ┌─────────▼─────────┐   ┌──────────────┐
              │ Firewall/Enforce │   │ Ollama (local) OR │   │  Vector store │
              │ (DB table local, │   │ API (prod)        │   │  (Chroma/     │
              │ iptables/prod)   │   │                   │   │  FAISS) for   │
              └──────────────────┘   └───────────────────┘   │  ATT&CK RAG   │
                                                              └──────────────┘
        ┌──────────────┐    ┌──────────────┐    ┌──────────────────────────┐
        │  SQLite(local)│    │ Redis (opt.  │    │ ML artifacts: xgboost.pkl │
        │  Postgres(prod)│   │ queue/cache) │    │ mlp.keras, scaler, shap  │
        └──────────────┘    └──────────────┘    └──────────────────────────┘
```

## 3. The analysis pipeline (the heart)
A single ordered pipeline processes each flow. Each stage is a pure-ish function so it's testable and swappable:

1. **Ingest** — flow dict in (from CSV replay or feed).
2. **Preprocess** — apply the versioned feature transform → feature vector.
3. **Detect** — XGBoost predict → (class, confidence). MLP runs in parallel for baseline logging.
4. **Explain** — SHAP TreeExplainer on the vector → attribution object (top-k). (LIME lazily, on request.)
5. **Alert** — if attack & confidence ≥ threshold → persist Alert + attribution.
6. **Correlate** — group into Incident (same src / window / technique).
7. **Risk** — compute risk score.
8. **XPE** — select action, build Justification Object, apply autonomy/safe-mode gate.
9. **Act or Queue** — execute via Enforcer, or create Approval task.
10. **Narrate + EFM** (async worker) — generate narrative, compute EFM, attach, flag if low.
11. **Push** — emit event to frontend over WebSocket/SSE.

Stages 1–9 are synchronous and fast (<500 ms). Stage 10 is async (LLM latency off the hot path — important for NFR-1 and for E6).

## 4. Pluggable interfaces (why prod = config change)
- `LLMClient` interface → `OllamaClient` (local) | `AnthropicClient`/`OpenAIClient` (prod). Selected by env `LLM_PROVIDER`.
- `Enforcer` interface → `SimulatedEnforcer` (DB firewall table, safe for demo) | `IptablesEnforcer` | `CloudFirewallEnforcer` (prod). Selected by env `ENFORCER`.
- `DB` → SQLite URL (local) | Postgres URL (prod). Selected by env `DATABASE_URL`.
- `Queue` → in-process background tasks (local) | Redis+worker (prod). Selected by env `QUEUE_BACKEND`.

## 5. Sequence — high-risk DoS alert (approval mode)
```
Feed → Backend.ingest
Backend: preprocess → XGBoost.detect(DoS,0.94)
Backend: SHAP.explain → attribution{FlowBytes/s,...}
Backend: persist Alert
Backend: correlate → Incident
Backend: risk=0.87
Backend: XPE.select → BLOCK_IP; build JustificationObject; autonomy=approval → status=PENDING
Backend → WS → Frontend: "new pending action"
[async] Worker: LLM.narrate(attribution+ATT&CK) → narrative
Worker: EFM.compute → 0.91 (not flagged) → attach
Analyst: clicks Approve
Backend: Enforcer.apply(BLOCK_IP 10.0.0.5) → firewall row added
Backend: audit.log(approved+applied); store rollback inverse
Backend → WS → Frontend: "action applied"
```

## 6. Deployment views
- **Local (FYP/demo):** `docker compose up` → frontend (nginx static), backend (uvicorn), sqlite volume, ollama container. Optional: chroma, redis.
- **Production (future):** same images; swap env to Postgres + Redis + API LLM + real enforcer; front behind reverse proxy; backend replicas; move detection/LLM to separate services if load demands.

## 7. Security layers
- Edge: HTTPS/reverse proxy (prod).
- App: JWT auth, server-side RBAC on every endpoint, input validation (Pydantic).
- Data: secrets via env/secret store; audit log append-only (no update/delete route).
- AI: LLM output constrained to structured schema; RAG grounding; EFM gate before trusting a narrative.

## 8. Technology choices & why (put a short version in the paper)
| Concern | Choice | Why | Rejected alt |
|---|---|---|---|
| Backend | FastAPI | same language as ML; async; auto OpenAPI | Node (2nd language), Django (heavier) |
| Detection | XGBoost + MLP | XGBoost = fast+SHAP TreeExplainer (ms); MLP = baseline parity | pure DNN (slow SHAP, base paper already did MLP) |
| XAI | SHAP + LIME | continuity w/ baseline; SHAP fast on trees | only LIME (slower, less consistent) |
| LLM | pluggable Ollama/API | offline demo, quality option for prod | cloud-only (breaks local-first) |
| Vector store | Chroma | trivial local, embeddable | Pinecone (cloud), pgvector (needs PG early) |
| DB | SQLite→PG | zero-setup local | PG-only (setup friction for FYP) |
| Frontend | React (Firebase-generated) | your chosen workflow | hand-built (slower for you) |
