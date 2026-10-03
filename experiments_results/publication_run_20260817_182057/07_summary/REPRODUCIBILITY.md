# Reproducibility — `publication_run_20260817_182057`

## Identity

| Field | Value |
|---|---|
| Git commit | `c41c7a570d000aeada5d8411b07daa7442c7f960` (branch `master`) |
| Repository working-tree state at run start | Clean except 2 untracked additions (`Sentilex-Technical-Audit.md`, `experiments_results/`) — **no tracked application file was modified** |
| Run started | 2026-08-17T12:50:57Z |
| Run finished (E7, last phase) | 2026-08-17T15:06:xxZ (see `logs/phase12_retry_start.txt` + log timestamps) |
| Total wall-clock | ≈ 2h15m, dominated by real CPU-only Ollama LLM inference |

## Environment

See `logs/environment.txt` and `logs/package_versions.txt` for the complete, machine-generated record. Summary: Windows 11 Home, AMD Ryzen 7 5825U (8C/16T), 15.35 GB RAM, no GPU used (`tensorflow-cpu` installed; Ollama ran CPU-only), Python 3.11.9, `xgboost==2.1.3`, `tensorflow==2.18.1`/`tf-keras==2.18.0`, `shap==0.46.0`, `lime==0.2.0.1`, `pandas==2.2.3`, `scikit-learn==1.5.2`, `chromadb==0.5.23`, `sentence-transformers==3.3.1`, `gymnasium==1.0.0`, `stable-baselines3==2.4.0`.

## LLM

| Field | Value |
|---|---|
| Provider | Ollama (`LLM_PROVIDER=ollama`, the project's own default) |
| Model | `llama3.1:8b`, Q4_K_M quantization, 4.92 GB — confirmed present via `ollama list` before this run |
| Endpoint | `http://localhost:11434` (local, started this session) |
| Measured latency | Pilot: 53.8s/alert avg (n=5). Full pipeline `narrate_efm` stage over the whole run (n=53): mean 50.3s, p50 50.2s, p95 64.7s, max 68.1s. Multi-agent single-call latency (E8): mean 110.8s (single-agent) / 304.1s (3-agent). |

## Dataset

`DATASETS/RAW_INSCOPE/` — 4 real CICIDS2017 parquet files (Benign-Monday, Bruteforce-Tuesday, DoS-Wednesday, Portscan-Friday). **The synthetic 120-row fixture (`BACKEND/tests/fixtures/`) was never used for any reported result.** Exact row/label breakdown: `01_detection/dataset_summary.json`.

## Exact commands, in order

```bash
# 0. Environment + Ollama
"C:\Users\...\Ollama\ollama.exe" serve
# (confirms llama3.1:8b already pulled: `ollama list`)

# 1. Dataset audit
BACKEND> .venv\Scripts\python.exe ..\experiments_results\publication_run_20260817_182057\publication_experiments\phase1_dataset_audit.py

# 2. Real training (backs up pre-existing synthetic-fixture artifacts FIRST)
BACKEND> .venv\Scripts\python.exe train.py --data-dir ..\DATASETS\RAW_INSCOPE
# -> backed up to artifacts_backup/real_cicids2017_trained_artifacts/ immediately after

# 3-4. Extended detection metrics + XGBoost vs MLP
BACKEND> .venv\Scripts\python.exe ..\experiments_results\publication_run_20260817_182057\publication_experiments\phase3_4_detection_metrics.py

# 5. Held-out-test-only replay subsample (index-tracked, see script docstring)
BACKEND> .venv\Scripts\python.exe ..\experiments_results\publication_run_20260817_182057\publication_experiments\phase5_build_replay_subsample.py

# Fresh dedicated DB + server
$env:DATABASE_URL = "sqlite:///../experiments_results/publication_run_20260817_182057/logs/publication_run.db"
$env:JWT_SECRET = "publication-run-secret-not-for-prod"
$env:LLM_PROVIDER = "ollama"; $env:OLLAMA_URL = "http://localhost:11434"; $env:OLLAMA_MODEL = "llama3.1:8b"
$env:ENFORCER = "simulated"; $env:QUEUE_BACKEND = "inprocess"; $env:EFM_THRESHOLD = "0.6"
$env:ENABLE_COUNTERFACTUALS = "true"; $env:DATASETS_ROOT = "D:/IPS AND IDS/DATASETS"
BACKEND> .venv\Scripts\python.exe -m app.seed
BACKEND> .venv\Scripts\python.exe -c "import train as t, json; t._register_model_versions(json.load(open('app/ml/artifacts/metrics.json')))"
BACKEND> .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Auth
POST /auth/login  {"email":"admin@sentinelx.local","password":"ChangeMe123!"}

# 6. Real replay, real Ollama narration (56 held-out-test rows: 8/class x 6 attack classes + 8 BENIGN)
POST /experiments/replay  {"csv_path":".../replay_input_reduced_batch.parquet","model":"xgboost","rate_per_sec":0}
# result: {"flows_processed":56,"alerts_raised":48}   (+ 5 more from the earlier 5-row pilot, both real; n=53 total narrated alerts)

# 7-11. E2/E3/E4/E6 (read-only against the now-populated DB, no new LLM calls)
.venv\Scripts\python.exe publication_experiments\phase7_perturbation.py
.venv\Scripts\python.exe publication_experiments\phase8_efm.py
.venv\Scripts\python.exe publication_experiments\phase10_11_justification_latency.py

# 9/16. W4 stimuli (n=10, planted_fraction=0.5, seed=42) + computational-only ablation/sensitivity
POST /v2/study/build {"n":10,"planted_fraction":0.5,"seed":42}
GET  /v2/study/results

# 13. E8 multi-agent, sample_size=5 (real LLM calls: 1 single + 3 multi-agent per alert x 5 alerts)
GET /v2/narratives/e8-metrics?sample_size=5

# 12. E7 adversarial, sample_size=2 (reduced from 5 after measuring real per-call latency)
#     8 real LLM calls/alert: {scaffolding,evasion} x {defense off,on} x {clean,attacked} narrate calls
POST /v2/adversarial/run  (x8 per sampled alert)
GET  /v2/adversarial/metrics?sample_size=2

# 15. RL (exploratory), real, unmodified app.v2.rl.train.train(), its own defaults
#     backs up the pre-existing checkpoint FIRST
.venv\Scripts\python.exe -c "from app.v2.rl import train; train.train()"   # seeds=[0,1,2], total_timesteps=4000

# 17-18. Final consolidation (read-only over the above outputs)
.venv\Scripts\python.exe publication_experiments\phase17_21_final_consolidation.py
```

## Seeds

| Purpose | Value |
|---|---|
| `train.py` (`SEED`, train/val/test split, XGBoost `random_state`, `tf.random.set_seed`) | 42 |
| Phase 5 replay-subsample sampling (`numpy.random.default_rng`) + shuffle | 42 |
| Phase 5 reduced-batch selection | deterministic head(8)-per-class of the seed-42 stratified sample, then `sample(frac=1.0, random_state=42)` shuffle |
| W4 `POST /v2/study/build` | `seed=42` |
| RL training | `seeds=[0,1,2]` (the implementation's own `DEFAULT_SEEDS`) |
| LIME (all attributions) | `LIME_SEED=42` (code constant, `app/services/explain.py`) |

## Sample sizes actually achieved (see `EXPERIMENT_README.md` for the reasoning)

| Experiment | Target | Achieved | Note |
|---|---|---|---|
| Detection (E1) | Full real dataset | 1,547,819 rows (928,691 / 309,564 / 309,564 split) | Full real CICIDS2017, unmodified |
| E2 perturbation | All narrated alerts | 53 | All real alerts in the run's DB |
| E3 EFM | ≫5 | 53 | Real, held-out-test-only |
| E4 justification | All actions | 53 | 100% valid, 0 rollbacks attempted |
| E6 latency | All pipeline stages | 53–62 samples/stage | In-process, this run only |
| E7 adversarial | 5 → **2** (reduced) | 2 alerts × 2 attack types × 2 defense settings = 8 runs (4 successfully aggregated by `compute_e7_metrics`, others excluded per its own internal filtering logic) | Reduced after measuring real per-call latency |
| E8 multi-agent | 5 | 5 | Per-alert agent-trace CSV is empty — JWT expired mid-run (30-min TTL vs. ~35-min E8 call); the **aggregate** E8 metric itself is unaffected and valid |
| W4 stimuli | 10 | 10 (5 planted / 5 faithful) | Real |
| Human study | N/A | 0 | Not conducted — see `SCIENTIFIC_VALIDITY_AUDIT.md` |
| RL | 3 seeds × 4000 timesteps | 3 seeds × 4000 timesteps | Implementation's own defaults, unmodified |

## Known deviations / incidents during this run (full transparency)

1. **Two false "task completed" signals** during long native-Windows background process launches (Phase 2 training, initial server start) — the process itself kept running correctly in both cases; verified directly via `tasklist`/log growth/artifact timestamps before proceeding. No data was lost or corrupted by this.
2. **JWT access tokens expire after 30 minutes** (`ACCESS_TOKEN_EXPIRE_MINUTES=30`, `app/config.py`) — re-authenticated before/during phases exceeding that window. One phase (E8's supplementary per-alert trace loop, not the core aggregate metric) silently returned an empty result set due to an expired token; documented above rather than silently discarded.
3. **Two script bugs in this run's own standalone analysis code** (not in SENTILEX itself): (a) an initial 120s HTTP timeout too short for LLM-bound GET calls, (b) `/alerts` returns `{"total":N,"items":[...]}`, not a bare list — both fixed in the scripts under `publication_experiments/` before producing any reported result; neither bug affected data already captured.
4. **Sample sizes for E7/E8 were reduced from the original plan** after measuring real per-call LLM latency on this CPU-only host — documented in `EXPERIMENT_README.md`, not hidden.

## To reproduce from scratch

1. Restore `BACKEND/app/ml/artifacts/` from `artifacts_backup/pre_training_synthetic_fixture_artifacts/` if you want the exact starting state this run began from (optional — `train.py` will overwrite it regardless).
2. Run the commands above in order, using the same seeds and the same 4 files in `DATASETS/RAW_INSCOPE/`.
3. Expect ≈5 minutes for training, and expect the LLM-dependent phases (6, 8/9, 12, 13) to be **the dominant cost** — budget roughly 45–90+ minutes total depending on your hardware's Ollama throughput; this run measured ~50–300 seconds per real LLM call on an 8-core CPU-only laptop with 15 GB RAM.
