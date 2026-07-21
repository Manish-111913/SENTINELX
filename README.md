# SENTINELX

**An explainable, self-defending network security platform.** SENTINELX watches
network traffic, detects attacks with machine learning, takes (or suggests)
preventive action automatically, and — unlike almost every other intrusion
detection product — *explains itself* in plain English, in a way that can be
mathematically checked for honesty.

If you've never worked on a security or ML project before, keep reading —
this README assumes no prior background and explains every acronym the first
time it shows up.

---

## Table of contents

1. [The problem this project solves](#1-the-problem-this-project-solves)
2. [What SENTINELX actually does (in plain English)](#2-what-sentinelx-actually-does-in-plain-english)
3. [The three research ideas (C1 / C2 / C3)](#3-the-three-research-ideas-c1--c2--c3)
4. [Project layout](#4-project-layout)
5. [Tech stack](#5-tech-stack)
6. [How a single request flows through the system](#6-how-a-single-request-flows-through-the-system)
7. [User roles](#7-user-roles)
8. [Screens (the frontend, screen by screen)](#8-screens-the-frontend-screen-by-screen)
9. [Quick start (Docker — recommended)](#9-quick-start-docker--recommended)
10. [Local development (no Docker)](#10-local-development-no-docker)
11. [Getting the dataset](#11-getting-the-dataset)
12. [Training the detection model](#12-training-the-detection-model)
13. [Reproducing the research experiments (E1–E12)](#13-reproducing-the-research-experiments-e1e12)
14. [Running the full pipeline live](#14-running-the-full-pipeline-live)
15. [API overview](#15-api-overview)
16. [Testing](#16-testing)
17. [V2 — the research extensions](#17-v2--the-research-extensions)
18. [Production checklist](#18-production-checklist)
19. [Known limitations](#19-known-limitations)
20. [Documentation map](#20-documentation-map)

---

## 1. The problem this project solves

Every company runs an **IDS** (Intrusion Detection System — software that
watches network traffic and flags attacks) and often an **IPS** (Intrusion
*Prevention* System — the same thing, but it also automatically blocks the
attacker). Modern IDS/IPS products increasingly use machine learning to spot
attacks, because ML can catch patterns a human analyst or a hand-written rule
would miss.

The problem: machine learning models are usually **black boxes**. A model
says "this is an attack, block it" and gives no reason. That's a serious
problem in security, because:

- An analyst can't tell if the model is right or hallucinating.
- Nobody can audit *why* a firewall rule was applied after the fact.
- A biased or compromised model could quietly do the wrong thing forever,
  because nothing forces it to justify itself.

SENTINELX is a full IDS **and** IPS built from the ground up so that every
single decision — "this is an attack," "block this IP," "here's why" — comes
with real, checkable evidence attached. Nothing is decided silently.

## 2. What SENTINELX actually does (in plain English)

1. **Watches traffic.** Network flows (a "flow" = one connection between two
   IP addresses, summarized as ~70 statistics like duration, byte counts,
   packet timing) are fed into the system, either live or replayed from a
   recorded attack dataset.
2. **Detects attacks.** A trained ML model (XGBoost, a fast decision-tree
   ensemble) classifies each flow into one of 7 categories: normal traffic, or
   one of 6 real attack types (DoS Hulk, DoS GoldenEye, DoS slowloris,
   FTP brute-force, SSH brute-force, port scanning).
3. **Explains the detection.** For every flagged flow, the system computes
   **SHAP** values — an exact, mathematically-grounded method for saying
   "these are the 5 numbers that made the model call this an attack, and by
   how much." This is not a guess; it's derived directly from the trained
   model's internal structure.
4. **Decides what to do.** A policy engine looks at the risk score and either
   auto-blocks the source IP, queues the action for a human analyst to
   approve, or (in "safe mode") only ever suggests — never acts alone. Every
   action is reversible with a rollback, and expires automatically (TTL) if
   nobody confirms it.
5. **Writes it up in plain English.** A local LLM (large language model,
   running via **Ollama** — no cloud API key needed) turns the SHAP numbers
   into a short human-readable paragraph: *"Blocked 10.0.0.5 — Hulk-style DoS
   flood, driven by abnormal packet timing and byte-rate, high confidence."*
   The LLM is put on a short leash: it's only allowed to mention facts it was
   actually given, never allowed to invent a cause.
6. **Checks whether the explanation is honest.** This is the part almost no
   other project does. A custom metric — **EFM** (Explanation Faithfulness
   Metric) — automatically re-perturbs the real model to verify that the
   features the narrative *claims* to be citing actually do move the model's
   decision. If the LLM's story doesn't match reality, EFM drops, the
   narrative gets flagged, and the action is forced back to a human for
   approval instead of being trusted blindly.

## 3. The three research ideas (C1 / C2 / C3)

The whole project centers on three linked contributions (referred to as C1/C2/C3 throughout the code and docs):

| | Name | Plain-English meaning |
|---|---|---|
| **C1** | Explainable Prevention Engine | Every automated action (block IP, rate-limit, isolate host, etc.) carries a **Justification Object** — a structured record of the evidence, the risk score, the policy that fired, and a rollback path — *before* the action ever takes effect. Nothing acts on a whim. |
| **C2** | Grounded natural-language narrative | The plain-English explanation is generated from real evidence only, using a strict prompt contract, with a deterministic fallback if the LLM fails — it never crashes the pipeline and never silently makes something up. |
| **C3** | Explanation Faithfulness Metric (EFM) | A number from 0–1 that measures whether the narrative's claims are actually true of the model, computed from two parts: **ANA** (did it cite real evidence, or hallucinate?) and **PC** (does perturbing the cited evidence actually change the model's decision?). Below a threshold, the system automatically distrusts its own explanation. |

## 4. Project layout

```
IPS AND IDS/
├── BACKEND/          FastAPI backend — detection, XAI, prevention, narration, RAG
│   ├── app/
│   │   ├── routers/       HTTP endpoints (one file per resource: alerts, actions, ...)
│   │   ├── services/      Business logic (detection, explain, xpe, narrate, efm, enforcer, ...)
│   │   ├── models/        SQLAlchemy database tables
│   │   ├── v2/            Research-extension code (adversarial, agents, rl, data, study, explain)
│   │   ├── ml/artifacts/  Trained model files (xgboost.pkl, shap_explainer.pkl, ...) — generated, not committed
│   │   └── main.py        App entrypoint, registers every router
│   ├── alembic/           Database migrations (version history for the schema)
│   ├── tests/             Full pytest suite (~220 tests)
│   └── train.py           Trains the detection model from a CICIDS2017-shaped CSV/parquet folder
├── FRONTEND/         React + TypeScript dashboard (Vite)
│   └── src/
│       ├── components/pages/   One file per screen (Dashboard, Alerts, Actions, ...)
│       └── api.ts              Every backend call the UI makes, in one place
├── DATASETS/         Real attack-traffic data (not committed — see §11)
├── DOCS/
│   ├── V_1/          Every design doc for the base platform (read this first)
│   └── V_2/          Design docs for the six research extensions (W1–W6)
└── docker-compose.yml   backend + frontend + ollama, one command to run everything
```

## 5. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Backend framework | FastAPI (Python), SQLAlchemy + Alembic | Async-friendly, automatic OpenAPI docs at `/docs`, typed |
| Database | SQLite (dev) / Postgres (`DATABASE_URL`, production) | Zero-setup locally, drop-in swap for production |
| Detection model | XGBoost (primary) + a Keras MLP (baseline comparison) | XGBoost is fast and accurate; the MLP mirrors the original research paper this project extends |
| Explainability | SHAP (`TreeExplainer` — exact, deterministic) + LIME (perturbation-based, used for research comparisons) | SHAP can't be fooled by out-of-distribution probing the way LIME can — a fact this project's own adversarial-robustness research (W1) directly demonstrates |
| LLM | Ollama running `llama3.1:8b` locally by default; pluggable to Anthropic/OpenAI via config | No API key required for local dev; same interface swaps in a cloud provider for production |
| Retrieval (RAG) | ChromaDB (embedded, no separate server) + `sentence-transformers` | Grounds narratives in real MITRE ATT&CK technique descriptions, not just numbers |
| Research extensions | Gymnasium + Stable-Baselines3 (reinforcement learning), scikit-learn (chi²/TF-IDF/MLP baselines) | Used only by the optional W5 (RL prevention) and W6 (cross-dataset) research workstreams |
| Frontend | React 19 + TypeScript + Vite + Tailwind CSS | Fast dev server, typed API contract shared with the backend's OpenAPI shapes |
| Deployment | Docker Compose (backend, frontend/nginx, Ollama) | One command (`docker compose up`) runs the entire stack |

## 6. How a single request flows through the system

This is the "system architecture" in one paragraph. A network flow (real or
replayed from a file) enters at `POST /experiments/replay` or the live
ingestion path:

```
Flow  →  Detect (XGBoost)  →  Explain (SHAP top-k features)
      →  Correlate (group related alerts into an Incident)
      →  Risk-score (confidence + severity + correlation + asset value)
      →  Policy match (which action_type, how autonomous)
      →  Build Justification Object (BEFORE any real effect — C1)
      →  Gate (safe mode? ambiguous risk? → human approval queue)
      →  [background] Retrieve ATT&CK context (RAG) → Narrate (LLM, C2)
      →  [background] Compute EFM (C3) → flag if faithfulness is low
      →  Push live updates to the UI over WebSocket
```

Every stage is a real, independently-testable Python module under
`BACKEND/app/services/` — nothing above is a simplification for this README;
it's literally the call order in `app/services/ingestion.py`.

## 7. User roles

The system has four roles, checked on every protected endpoint:

| Role | Can do |
|---|---|
| **viewer** | Read-only: alerts, incidents, narratives, dashboards |
| **analyst** | Everything viewer can, plus approve/reject/rollback actions, submit faithfulness feedback |
| **admin** | Everything analyst can, plus manage policies, thresholds, safe mode, audit log |
| **researcher** | Everything viewer can, plus every V2 research endpoint (Adversarial Lab, Faithfulness Study, RL panel, dataset switcher, experiment metrics) |

Demo login (seeded automatically on first backend startup):
`admin@sentinelx.local` / `ChangeMe123!` — **change this before any use beyond
local demoing.**

## 8. Screens (the frontend, screen by screen)

| Screen | What it shows |
|---|---|
| **Dashboard** | Live counts (recent alerts, open incidents, pending approvals, flagged explanations), an attack timeline, and a real-time event feed over WebSocket |
| **Alerts** | Every detected flow, its SHAP explanation, its narrative, and (for researchers) the agent trace / recourse panels |
| **Incidents** | Correlated clusters of related alerts |
| **Actions & Approvals** | The queue of automated prevention actions awaiting human sign-off, with full Justification Object detail and one-click rollback |
| **Explanations** | Every generated narrative with its EFM/ANA/PC scores, filterable by "flagged only"; researchers also get the Faithfulness Study tab (W4) |
| **Policies** *(admin)* | Rules mapping attack class + risk band → action type + autonomy level |
| **Admin** *(admin)* | Alert thresholds, safe-mode toggle |
| **Experiments** *(researcher)* | Replay attack files through the live pipeline, export E1–E4 metrics, switch between datasets (CICIDS2017 live, others show "Not Installed" honestly until real files are added) |
| **Adversarial Lab** *(researcher)* | Run the W1 attack-vs-defense experiments against a real alert live |
| **Audit** *(admin)* | Full append-only system audit log |

## 9. Quick start (Docker — recommended)

```bash
cp .env.example .env
docker compose up -d
docker compose exec ollama ollama pull llama3.1:8b   # once, ~4.7GB
```

- Backend: http://localhost:8000 (`/health` for a liveness check, `/docs` for
  the interactive OpenAPI UI — you can try every endpoint from your browser)
- Frontend: http://localhost:3000
- Ollama: http://localhost:11434

The backend container runs database migrations and seeds the admin user
automatically on startup. It does **not** auto-train a detection model — see
[§12](#12-training-the-detection-model); until that's done, the alert
pipeline returns a clear "not ready" error instead of crashing.

## 10. Local development (no Docker)

```bash
# Backend
cd BACKEND
python -m venv .venv && source .venv/Scripts/activate   # Windows Git Bash
pip install -r requirements.txt
cp .env.example .env
python -m alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload

# Frontend (separate terminal)
cd FRONTEND
npm install
npm run dev
```

Ollama must be installed and running natively (`ollama serve`, then
`ollama pull llama3.1:8b`) — see `DOCS/V_1/AI_ENV_SETUP.md` §4.

## 11. Getting the dataset

This project is trained and evaluated on **CICIDS2017**, a well-known public
network-intrusion research dataset. It requires free registration with the
Canadian Institute for Cybersecurity and can't be fetched automatically — see
`DOCS/V_1/AI_ENV_SETUP.md` §6. Put the per-day files under `DATASETS/RAW/`
(`.csv` or `.parquet`, both supported).

The platform's detection scope is frozen to 7 classes: BENIGN, DoS-Hulk,
DoS-GoldenEye, DoS-slowloris, FTP-Patator, SSH-Patator, PortScan. Only 4 of
the standard CICIDS2017 per-day files contain these classes — copy just those
into a smaller directory so training doesn't waste time loading files you
don't need:

```bash
mkdir -p DATASETS/RAW_INSCOPE
cp DATASETS/RAW/{Benign-Monday,Bruteforce-Tuesday,DoS-Wednesday,Portscan-Friday}*.* DATASETS/RAW_INSCOPE/
```
(adjust the filenames to whatever your CICIDS2017 distribution actually calls
Monday/Tuesday/Wednesday/Friday-Portscan.)

## 12. Training the detection model

```bash
# Docker:
docker compose exec backend python train.py --data-dir /data/RAW_INSCOPE --benign-train-cap 150000

# Local dev:
cd BACKEND
python train.py --data-dir "../DATASETS/RAW_INSCOPE" --benign-train-cap 150000
```

`--benign-train-cap` undersamples the BENIGN class in the **training split
only** (validation/test keep the real, natural imbalance) so a ~1.5M-row real
run trains in under two minutes instead of tens of minutes. Omit the flag to
train on the full dataset unmodified.

This writes the trained model, scaler, label encoder, SHAP explainer, and
metrics to `BACKEND/app/ml/artifacts/`, and registers a `model_versions`
database row. Re-run it any time — everything is reproducible from a fixed
random seed.

For quick pipeline smoke-testing without the real dataset, a small synthetic
CICIDS2017-shaped fixture exists at
`BACKEND/tests/fixtures/synthetic_cicids_sample.csv` — it is **not real
data**; use it only to confirm the pipeline runs end to end, never as a real
research result.

## 13. Reproducing the research experiments (E1–E12)

All examples assume an admin token:
```bash
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@sentinelx.local","password":"ChangeMe123!"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
AUTH="Authorization: Bearer $TOKEN"
```

| Experiment | What it measures | How to get it |
|---|---|---|
| **E1** Detection | Per-class precision/recall/F1, confusion matrix | Produced by `train.py`; `GET /experiments/metrics?exp=E1` |
| **E2** Perturbation fidelity | Does removing a "top feature" actually flip the prediction? | Replay an attack file first, then `?exp=E2` |
| **E3** Narrative faithfulness (EFM) | The C3 metric across all narrated alerts | Populated automatically by the same replay; `?exp=E3` |
| **E4** Prevention correctness | Justification completeness, rollback success rate | Also from replay; approve/reject a few actions first for a non-null rollback rate; `?exp=E4` |
| **E5** Operational | Human time-to-decision | Manual user study — no endpoint (see `RESEARCH_PAPER_BLUEPRINT.md`) |
| **E6** Latency | Real per-stage pipeline timing | Collected automatically; `?exp=E6` |
| **E7–E12** | The six V2 research extensions (adversarial robustness, multi-agent, counterfactuals, EFM human-validation, RL prevention, cross-dataset) | See [§17](#17-v2--the-research-extensions) |

Every `/experiments/metrics` call also accepts `&format=csv` for a
downloadable export.

## 14. Running the full pipeline live

```bash
curl -s -X POST http://localhost:8000/experiments/replay -H "$AUTH" -H "Content-Type: application/json" \
  -d '{"csv_path": "/data/RAW_INSCOPE/DoS-Wednesday-no-metadata.parquet", "model": "xgboost"}'
curl -s "http://localhost:8000/alerts?limit=5" -H "$AUTH"
curl -s "http://localhost:8000/actions?status=pending&limit=5" -H "$AUTH"
curl -s "http://localhost:8000/incidents" -H "$AUTH"
```

Or connect a WebSocket client to `ws://localhost:8000/stream?token=$TOKEN` to
watch `new_alert` / `new_pending_action` / `action_applied` /
`action_rolled_back` / `narrative_ready` events as they happen — this is what
powers the Dashboard's live feed.

## 15. API overview

The full, always-current contract is the interactive OpenAPI docs at
`http://localhost:8000/docs` once the backend is running. The main resource
groups:

| Prefix | Covers |
|---|---|
| `/auth` | Login, refresh, current user |
| `/alerts`, `/incidents` | Detected attacks and their correlated clusters |
| `/actions` | Prevention actions — approve, reject, rollback, manual trigger |
| `/narratives` | Generated explanations + faithfulness feedback |
| `/policies`, `/admin` | Rule configuration, thresholds, safe mode (admin only) |
| `/experiments` | Replay attack files, export E1–E6 metrics |
| `/threat-techniques` | MITRE ATT&CK reference data |
| `/audit` | Append-only system audit log (admin only) |
| `/v2/adversarial`, `/v2/defense` | W1 — attack/defense research lab |
| `/v2/narratives/{id}/multiagent`, `/trace`, `/e8-metrics` | W2 — multi-agent explanation comparison |
| `/v2/recourse` | W3 — counterfactual "what would change this" |
| `/v2/study` | W4 — EFM human-validation study |
| `/v2/rl` | W5 — reinforcement-learning prevention policy |
| `/v2/datasets` | W6 — cross-dataset switcher + baseline comparison |
| `/stream` | WebSocket live event feed |

## 16. Testing

```bash
cd BACKEND
python -m pytest -q
```

~220 tests, run against a tiny synthetic fixture (fast, no external services
required except a local Ollama for the narration-related suites, which fall
back to a fake LLM client where genuine reproducibility matters). This will
retrain the model on that fixture and overwrite `app/ml/artifacts/`, so
re-run `train.py` on the real dataset afterward before using the live API for
anything you care about.

Frontend:
```bash
cd FRONTEND
npx tsc --noEmit   # typecheck
npm run build
```

## 17. V2 — the research extensions

Everything above is "V1" — a complete, working explainable IDS/IPS. V2 adds
six optional, independently-flagged research workstreams on top, each
answering its own research question without changing V1's default behavior
(every V2 feature defaults to off/static and is reachable only via its own
on-demand endpoint or an explicit config flag):

| Workstream | Research question | Key screen/endpoint |
|---|---|---|
| **W1 — Adversarial XAI** | Can an attacker fool SHAP/LIME into showing an innocuous explanation for a real attack — and can EFM catch it? | Adversarial Lab |
| **W2 — Multi-agent explanation** | Does splitting explanation-writing across three cooperating LLM agents (Evidence → Reasoning → Coordinator) produce a *more faithful* narrative than one single LLM call? | Agent Trace panel, `e8-metrics` |
| **W3 — Counterfactual recourse** | "What would need to change about this flow for it to be classified as benign?" — a real, model-verified answer, not a template | Recourse panel |
| **W4 — EFM human validation** | Does EFM actually track what human raters perceive as faithful? (Spearman correlation, inter-rater agreement, sensitivity analysis) | Faithfulness Study tab |
| **W5 — Explainable RL prevention** | Can a reinforcement-learning policy choose prevention actions better than the static rule table — while still fully explaining *why*, and still honoring every human-approval safety gate? | RL panel |
| **W6 — Cross-dataset generalization** | Do the platform's three contributions (C1/C2/C3) hold up on other public datasets (UNSW-NB15, CIC-IoT-2023, ADFA-LD), or are the results specific to CICIDS2017? | Experiments page dataset switcher |

All six workstreams are fully built, tested (real computation throughout —
never fabricated numbers), and documented under `DOCS/V_2/`. Datasets other
than CICIDS2017 aren't bundled with this repo (same registration
restrictions as CICIDS2017 itself) — the switcher honestly shows "Not
Installed" for them and activates automatically the moment real files are
placed in the expected folder, with no code changes required.

## 18. Production checklist

Every axis below is a **config change**, not a rewrite:

| Axis | Local (this repo, as shipped) | Production |
|---|---|---|
| Database | SQLite | Postgres via `DATABASE_URL` |
| LLM | Ollama (local, free) | `LLM_PROVIDER=anthropic\|openai` + API key |
| Enforcer | Simulated (writes a DB row, no real firewall) | `ENFORCER=iptables\|cloud` |
| Queue | In-process (synchronous) | `QUEUE_BACKEND=redis` + a real worker |

See `DOCS/V_1/DEVELOPMENT_ROADMAP.md` §7 for the full table.

## 19. Known limitations

Honesty is a core design value of this project, so these are stated plainly
rather than hidden:

- **E5** (human time-to-decision) has no automated endpoint — it's a manual
  user study by design.
- **W6's E12b/E12c** (cross-dataset generalization for the perturbation/EFM/
  justification experiments specifically) require swapping the live
  detection model per request — the current architecture deliberately
  doesn't do this automatically, because the model registry is a single
  shared, live-serving singleton and swapping it unsafely risks
  misclassifying a real concurrent alert. Detection-level generalization
  (E12a) and the ADFA-vs-Gaspar-2024 head-to-head (E12d) work today; E12b/c
  are a scoped-out follow-up.
- Only CICIDS2017 ships with real data in this repository; the other three
  W6 datasets require your own (free, registration-gated) download.

## 20. Documentation map

```
DOCS/V_1/BUILD_ORDER_MASTER.md    The complete v1 build checklist, top to bottom
DOCS/V_1/00_README_START_HERE.md  The research framing (the novelty triangle)
DOCS/V_1/AI_CONTRACTS.md          Source of truth for every data shape
DOCS/V_1/AI_GOLDEN_TESTS.md       The worked-example tests (GT-1..GT-6) that guard the core novelty
DOCS/V_1/LLM_PROMPTS.md           The exact prompt strings the app sends to the LLM
DOCS/V_2/BUILD_ORDER_V2.md        The v2 build checklist (pick-your-path menu)
DOCS/V_2/00_README_V2.md          Which v2 path to choose and why
DOCS/V_2/W1..W6_*.md              One design doc per research workstream
DOCS/V_2/V2_GOLDEN_TESTS.md       The v2 worked-example tests (GT-W1..GT-W6)
```

If you read only one doc besides this README, read
`DOCS/V_1/BUILD_ORDER_MASTER.md` — it's the single ordered checklist the
entire platform was built against.
