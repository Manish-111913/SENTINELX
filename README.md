# SENTINELX

An explainable intrusion detection *and prevention* system. Every automated
prevention action carries a machine-readable, evidence-linked justification
(C1); every generated explanation is grounded in the numeric SHAP evidence
and MITRE ATT&CK context (C2); and a novel metric (EFM) measures whether the
generated explanation actually reflects that evidence (C3). See
`DOCS/V_1/00_README_START_HERE.md` for the full research framing.

```
FRONTEND/   React dashboard (built in Firebase Studio, cloned locally)
BACKEND/    FastAPI backend — detection, XAI, prevention, narration, RAG
DATASETS/   CICIDS2017 (not committed — see "Dataset" below)
DOCS/V_1/   Design docs (read 00_README_START_HERE.md and BUILD_ORDER_MASTER.md first)
```

## Quick start (Docker — recommended)

```bash
cp .env.example .env
docker compose up -d
docker compose exec ollama ollama pull llama3.1:8b   # once, ~4.7GB
```

- Backend: http://localhost:8000 (`/health`, `/docs` for the OpenAPI UI)
- Frontend: http://localhost:3000
- Ollama: http://localhost:11434

The backend container runs `alembic upgrade head` + the seed script
automatically on startup (admin login: `admin@sentinelx.local` /
`ChangeMe123!` — change this before anything but local demo use). It does
**not** auto-train a detection model — see "Train the detection model" below;
until that's done, `/experiments/replay` and the alert pipeline return a
clear `ArtifactsNotReady` error instead of crashing.

No separate Chroma service: `rag.py` uses Chroma's embedded
`PersistentClient` (data lives in the `backend_chroma` volume), not a Chroma
server — matches `DEVELOPMENT_ROADMAP.md` §7 (a Chroma *server* is a
production-only swap).

## Local dev (no Docker)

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

## Dataset

CICIDS2017 requires registration with the Canadian Institute for
Cybersecurity and can't be fetched automatically — see
`DOCS/V_1/AI_ENV_SETUP.md` §6. This project was built and its real E1–E6
numbers were produced against a cleaned, re-extracted parquet distribution of
CICIDS2017 (metadata already stripped — no source IP/port columns). Whichever
variant you use, put the per-day files under `DATASETS/RAW/` (`.csv` or
`.parquet`, both supported).

The platform's detection scope is frozen to 7 classes (`AI_MODELS.md` §1.1:
BENIGN, DoS-Hulk, DoS-GoldenEye, DoS-slowloris, FTP-Patator, SSH-Patator,
PortScan — see `preprocess.py`'s `RAW_LABEL_MAP`). Only 4 of the standard
CICIDS2017 per-day files contain these classes; copy just those into a
smaller directory so training doesn't waste time loading files you don't
need:

```bash
mkdir -p DATASETS/RAW_INSCOPE
cp DATASETS/RAW/{Benign-Monday,Bruteforce-Tuesday,DoS-Wednesday,Portscan-Friday}*.* DATASETS/RAW_INSCOPE/
```
(adjust the filenames to whatever your CICIDS2017 distribution actually calls
Monday/Tuesday/Wednesday/Friday-Portscan).

## Train the detection model

```bash
# Docker:
docker compose exec backend python train.py --data-dir /data/RAW_INSCOPE --benign-train-cap 150000

# Local dev:
cd BACKEND
python train.py --data-dir "../DATASETS/RAW_INSCOPE" --benign-train-cap 150000
```

`--benign-train-cap` undersamples the BENIGN class in the **training split
only** (val/test keep the real, natural imbalance — `AI_ENV_SETUP.md` §6)
so a ~1.5M-row real run trains in under two minutes instead of tens of
minutes. Omit the flag to train on the full dataset unmodified.

This writes `xgboost.pkl`, `mlp.keras`, `scaler.pkl`, `label_encoder.pkl`,
`shap_explainer.pkl`, `lime_background.pkl`, `feature_names.json`, and
`metrics.json` to `app/ml/artifacts/`, and registers `model_versions` rows.
Re-run it any time (e.g. after downloading more data) — everything is
reproducible from a fixed seed (`SEED = 42` in `train.py`).

For quick pipeline smoke-testing without the real dataset, a small synthetic
CICIDS2017-shaped fixture exists at `BACKEND/tests/fixtures/synthetic_cicids_sample.csv`
(regenerate via `python tests/fixtures/generate_synthetic_fixture.py`) — it
is **not real data** and any metrics trained on it are not meaningful
research results; use it only to confirm the pipeline runs end to end.

## Reproducing the experiments (E1–E6)

All examples assume the admin token:
```bash
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@sentinelx.local","password":"ChangeMe123!"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
AUTH="Authorization: Bearer $TOKEN"
```

**E1 — Detection.** Produced by `train.py` (above); export:
```bash
curl -s "http://localhost:8000/experiments/metrics?exp=E1" -H "$AUTH"
curl -s "http://localhost:8000/experiments/metrics?exp=E1&format=csv" -H "$AUTH" -o E1.csv
```

**E2 — Perturbation / attribution fidelity.** Needs alerts with persisted
SHAP attributions first — replay an attack file, then export:
```bash
curl -s -X POST http://localhost:8000/experiments/replay -H "$AUTH" -H "Content-Type: application/json" \
  -d '{"csv_path": "/data/RAW_INSCOPE/DoS-Wednesday-no-metadata.parquet", "model": "xgboost"}'
curl -s "http://localhost:8000/experiments/metrics?exp=E2" -H "$AUTH"
```

**E3 — Narrative faithfulness (EFM).** Populated automatically by the same
replay above (every alert gets narrated + scored):
```bash
curl -s "http://localhost:8000/experiments/metrics?exp=E3" -H "$AUTH"
```

**E4 — Prevention correctness.** Also populated by the replay; approve/
reject/rollback a few actions first to get a non-null rollback rate:
```bash
curl -s "http://localhost:8000/experiments/metrics?exp=E4" -H "$AUTH"
```

**E5 — Operational (human study / time-to-decision).** Not automated —
`RESEARCH_PAPER_BLUEPRINT.md` describes this as a small user study or manual
time-to-triage measurement; no endpoint produces it.

**E6 — Latency.** Real per-stage timing, collected automatically by every
flow that goes through the pipeline (resets on backend restart):
```bash
curl -s "http://localhost:8000/experiments/metrics?exp=E6" -H "$AUTH"
```

Every `/experiments/metrics` call above also accepts `&format=csv` for a
downloadable export (SRS AC-5).

## Running the full pipeline live

```bash
curl -s -X POST http://localhost:8000/experiments/replay -H "$AUTH" -H "Content-Type: application/json" \
  -d '{"csv_path": "/data/RAW_INSCOPE/DoS-Wednesday-no-metadata.parquet", "model": "xgboost"}'
curl -s "http://localhost:8000/alerts?limit=5" -H "$AUTH"
curl -s "http://localhost:8000/actions?status=pending&limit=5" -H "$AUTH"
curl -s "http://localhost:8000/incidents" -H "$AUTH"
```

Or connect a WebSocket client to `ws://localhost:8000/stream?token=$TOKEN`
to watch `new_alert` / `new_pending_action` / `action_applied` /
`action_rolled_back` / `narrative_ready` events as they happen.

## Tests

```bash
cd BACKEND
python -m pytest -q
```

Runs against a tiny synthetic fixture (fast, no external services) — this
will retrain the model on that fixture and overwrite `app/ml/artifacts/`, so
re-run `train.py` on the real dataset afterward before using the live API
for anything you care about.

## Production (config change, not a rewrite)

| Axis | Local (this repo, as shipped) | Production |
|---|---|---|
| DB | SQLite | Postgres via `DATABASE_URL` |
| LLM | Ollama | `LLM_PROVIDER=anthropic\|openai` + API key |
| Enforcer | Simulated (DB table) | `ENFORCER=iptables\|cloud` |
| Queue | in-process (synchronous) | `QUEUE_BACKEND=redis` + a real worker |

See `DOCS/V_1/DEVELOPMENT_ROADMAP.md` §7 for the full table.
