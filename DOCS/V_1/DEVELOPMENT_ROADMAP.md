# SENTINELX — Development Roadmap

> Document 13. Sprints, folder structure, git, CI/CD, local→prod. Sequenced so you always have something runnable.

---

## 1. Build order (dependency-driven, not feature-driven)
Build the **thin vertical slice** first: one attack flows all the way from detection → explanation → action → narrative → EFM → UI. Then widen. This guarantees a demo at every step and de-risks the novelty early.

## 2. Sprints (each ~1 week; adjust to your term)

**Sprint 0 — Setup**
- Repo, folder structure (BACKEND.md §1), Docker Compose skeleton, env config, Alembic + seed (admin, policies, ATT&CK subset).
- Download CICIDS2017; write the cleaning notebook. Register model_versions table.

**Sprint 1 — Detection + baseline (E1)**
- Preprocess pipeline (versioned), train XGBoost + MLP, persist artifacts.
- `detection.py`, `/alerts` endpoints, replay ingestion.
- ✅ Milestone: replay an attack file → alerts in DB, per-class metrics exportable. **E1 done.**

**Sprint 2 — Explanation L1 (E2)**
- `explain.py`: SHAP TreeExplainer + LIME + perturbation.
- `/explanation`, `/perturb`. Attribution stored per alert.
- ✅ Milestone: alert detail shows SHAP bars; perturbation reproduces base-paper-style table. **E2 done.**

**Sprint 3 — Prevention / XPE (C1, E4)**
- `risk.py`, `xpe.py`, `enforcer/SimulatedEnforcer`, Justification Object, approval + rollback, safe mode.
- `/actions`, approvals, policies.
- ✅ Milestone: high-risk alert → justified action → approve → firewall row → rollback restores. **C1 + E4 done.**

**Sprint 4 — Narrative + EFM (C2, C3, E3)**
- `rag.py` (Chroma + ATT&CK), `llm/OllamaClient`, `narrate.py`, `efm.py`, narration worker.
- `/narratives`, EFM gate wired into XPE (BR-2).
- ✅ Milestone: actions get grounded narratives + EFM; flagged ones force approval. **C2 + C3 + E3 done.**

**Sprint 5 — Frontend integration**
- Generate screens in Firebase (PROMPTS_FRONTEND), clone, point `api.ts` at backend, wire WS.
- ✅ Milestone: full clickable console over real data.

**Sprint 6 — Experiments + paper**
- E5 (mini user study / time-to-decision), E6 (latency instrumentation), export all metrics.
- Write results into the Blueprint skeleton. Screenshots from S4/S6/S7/S10.
- ✅ Milestone: paper draft with real numbers.

**Sprint 7 (optional) — polish / stretch**
- Counterfactuals, Sigma export, drift panel, ADFA-LD head-to-head table.

## 3. Git strategy
- `main` (protected) ← PRs from `feat/*`, `fix/*`.
- Conventional commits. Tag `v0.1` at each milestone (great for FYP evidence + reproducibility).
- Keep `ml/artifacts/` out of git (gitignore) or use Git LFS; commit a `train.py` + seed so artifacts are reproducible.

## 4. Testing strategy
- Per-sprint tests (BACKEND.md §8). CI runs them on PR.
- Golden test: fixed small attack file → asserted alerts/action/rollback (regression guard for the whole pipeline).

## 5. CI/CD
- CI (GitHub Actions): lint, type-check, tests, build Docker images on PR.
- CD (later): push images to a registry; deploy via compose/k8s in prod.

## 6. Local run (the FYP target)
```
cp .env.example .env        # defaults: sqlite, ollama, simulated enforcer
docker compose up           # frontend, backend, ollama, (chroma)
# or dev: uvicorn app.main:app --reload  +  npm run dev
```
Everything works offline once the Ollama model is pulled and datasets are local.

## 7. Local → production (config, not rewrite)
| Axis | Local | Production |
|---|---|---|
| DB | SQLite | Postgres (`DATABASE_URL`) |
| LLM | Ollama | API (`LLM_PROVIDER`, key) |
| Enforcer | Simulated (DB) | iptables/cloud (`ENFORCER`) |
| Queue | in-process | Redis + worker (`QUEUE_BACKEND`) |
| Vector | Chroma local | Chroma server / pgvector |
| Serving | uvicorn | gunicorn+uvicorn workers behind proxy, replicas |
| Ingestion | CSV replay | live flow exporter |
No business logic changes — the pluggable interfaces (Architecture §4) absorb all of it.

## 8. Risk register
| Risk | Mitigation |
|---|---|
| Scope creep (the 26-module wishlist) | Freeze scope to C1/C2/C3 + baseline platform; everything else = future work |
| LLM too slow on hot path | Narration is async; detection+SHAP stay <500ms |
| CICIDS quirks (NaN/inf, column names) | Documented cleaning step in Sprint 0 |
| EFM seen as arbitrary | Report sensitivity to α/λ/k; frame as proposed metric |
| Can't finish frontend by hand | Use Firebase generation (your plan) + component reuse |
| Reproducibility questioned | Fixed seeds, pinned deps, model_versions rows, tagged releases |
