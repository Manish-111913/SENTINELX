# SENTINELX — MASTER BUILD ORDER (follow this top to bottom)

> If you read only one doc while building, read this one. It is the single ordered checklist for the entire project. Each step says: what to do, which prompt to paste, and which docs to attach. Check the box when the "done when" condition is met. Do not skip ahead — each step depends on the previous.

Legend: 📄 = attach these docs to the AI prompt · ▶ = paste this prompt · ✅ = done when

---

## PHASE 0 — Understand & decide (no code)
- [ ] Read `00_README_START_HERE.md` (the novelty triangle C1/C2/C3).
- [ ] Read `01_research/LITERATURE_AND_GAP_ANALYSIS.md` and `RESEARCH_PAPER_BLUEPRINT.md`.
- [ ] Decide target venue (IEEE Access recommended).
- [ ] Register/download CICIDS2017 (see `07_ai/detail/AI_ENV_SETUP.md §6`).
- ✅ You can state your one-sentence paper claim from memory.

## PHASE 1 — Frontend (your chosen first step)
Build in Firebase Studio, then clone.
- [ ] ▶ Prompt 0 (foundation) · 📄 `05_frontend/FRONTEND_UI.md`
- [ ] ▶ Prompts 1–7 (screens), one at a time · 📄 same
- [ ] Export/clone the project into your repo under `frontend/`.
- [ ] ▶ Prompt 8 (wire to backend) — run AFTER backend exists (come back to this).
- ✅ Clickable UI exists with mock data; `api.ts` centralizes all calls.
(Prompts: `13_prompts/PROMPTS_FRONTEND_FIREBASE.md`)

## PHASE 2 — Backend scaffold + data + auth
- [ ] ▶ P0 scaffold · 📄 `00_README_START_HERE.md`, `04_backend/BACKEND.md`, `12_roadmap/DEVELOPMENT_ROADMAP.md`, `07_ai/detail/AI_ENV_SETUP.md`
- [ ] `pip install`, then `pip freeze > requirements.lock`, commit it.
- [ ] ▶ P1 database + auth + RBAC · 📄 `06_database/DATABASE.md`, `02_requirements/SRS.md`
- ✅ `docker compose up` (or uvicorn) runs; `/health` OK; you can log in; audit log append-only.

## PHASE 3 — Detection (E1)
- [ ] ▶ P2 detection + baseline · 📄 `07_ai/AI_MODELS.md`, `09_ids/IDS.md`, `01_research/RESEARCH_PAPER_BLUEPRINT.md`, `07_ai/detail/AI_ENV_SETUP.md`, `07_ai/detail/AI_CONTRACTS.md`
- [ ] Run `train.py`; confirm artifacts + model_versions row.
- [ ] Verify **GT-1** contract shape (`07_ai/detail/AI_GOLDEN_TESTS.md`).
- ✅ Replaying an attack file produces alerts; E1 metrics export; per-class P/R/F1 + confusion matrix.

## PHASE 4 — Explanation L1 (E2)
- [ ] ▶ P3 explain (SHAP/LIME/perturbation) · 📄 `08_xai/EXPLAINABLE_AI.md`, `07_ai/AI_MODELS.md`, `07_ai/detail/AI_CONTRACTS.md`, `07_ai/detail/AI_GOLDEN_TESTS.md`, `07_ai/detail/AI_ENV_SETUP.md`
- [ ] Verify **GT-1, GT-2**.
- ✅ Alert detail shows SHAP bars; perturbation reproduces base-paper-style table.

## PHASE 5 — Prevention / XPE (C1, E4)
- [ ] ▶ P4 XPE + enforcer + rollback + approval + safe mode · 📄 `10_ips/IPS.md`, `08_xai/EXPLAINABLE_AI.md`, `01_research/RESEARCH_PAPER_BLUEPRINT.md`, `07_ai/detail/AI_CONTRACTS.md`, `07_ai/detail/AI_GOLDEN_TESTS.md`
- [ ] Verify **GT-4** (justification completeness).
- ✅ High-risk alert → justified action → approve → firewall row → rollback restores; safe mode → suggestions.

## PHASE 6 — Threat-intel RAG (supports C2)
- [ ] ▶ P5 RAG · 📄 `11_threat_intel/THREAT_INTEL.md`, `07_ai/AI_MODELS.md`, `07_ai/detail/AI_CONTRACTS.md`, `07_ai/detail/AI_ENV_SETUP.md`
- ✅ Retrieval returns the mapped technique + neighbors for each class, offline.

## PHASE 7 — Narrative + EFM (C2, C3, E3) — THE NOVELTY
- [ ] ▶ P6 narrate + EFM + worker · 📄 `08_xai/EXPLAINABLE_AI.md`, `07_ai/AI_MODELS.md`, `07_ai/detail/AI_CONTRACTS.md`, `07_ai/detail/LLM_PROMPTS.md`, `07_ai/detail/AI_GOLDEN_TESTS.md`, `07_ai/detail/AI_ENV_SETUP.md`
- [ ] Verify **GT-3 (must give EFM≈0.583), GT-3b, GT-5, GT-6**.
- ✅ Actions get grounded narratives + EFM; low-EFM forces approval; LLM failure falls back without crashing.

## PHASE 8 — Full pipeline + streaming
- [ ] ▶ P7 wire pipeline + WS + latency · 📄 `03_architecture/SYSTEM_ARCHITECTURE.md`, `04_backend/BACKEND.md`, `07_ai/detail/AI_CONTRACTS.md`
- ✅ One attack file end-to-end: alert → justified action → narrative + EFM, all visible via API + pushed to UI.

## PHASE 9 — Connect frontend to real backend
- [ ] ▶ Frontend Prompt 8 (wire to backend).
- ✅ Full clickable console over REAL data; live feed updates over WS.

## PHASE 10 — Experiments + paper (v1 done)
- [ ] ▶ P8 compose + README + reproduce E1–E6 · 📄 `12_roadmap/DEVELOPMENT_ROADMAP.md`
- [ ] Verify SRS acceptance AC-1..AC-6 (`02_requirements/SRS.md`).
- [ ] Collect E1–E6 numbers; screenshots from S4/S6/S7/S10.
- [ ] Fill `RESEARCH_PAPER_BLUEPRINT.md` skeleton with real numbers.
- ✅ v1 paper draft with real results. **You can submit here.**

---

## PHASE 11+ — v2 (ONLY after v1 works and experiments pass)
Read `V2/00_overview/00_README_V2.md` and pick your path (§3):
- **Strengthen v1 paper:** do W4 → W6 → W3.
- **Second paper:** do W1 (adversarial) OR W5 (RL).

For each chosen workstream:
- [ ] ▶ v2 setup prompt · 📄 `V2/08_integration/V2_INTEGRATION.md`
- [ ] ▶ that workstream's prompt · 📄 its W-doc + `07_ai/detail/AI_CONTRACTS.md` (+ `LLM_PROMPTS.md` for W2)
- [ ] Build its frontend screen (`V2/10_prompts/PROMPTS_V2_FRONTEND.md`) if applicable.
- [ ] Run its experiment (E7–E12, `V2/09_experiments/V2_EXPERIMENTS.md`).
- ✅ Paired result vs v1 baseline recorded in `V2/01_research/V2_PAPER_BLUEPRINT.md`.
(v2 prompts: `V2/10_prompts/PROMPTS_V2_CLAUDECODE.md`)

---

## The complete document map (so nothing is a mystery)
```
v1 build docs:      00_README · 02_requirements/SRS · 03_architecture · 04_backend
                    · 05_frontend · 06_database · 07_ai/AI_MODELS · 08_xai
                    · 09_ids · 10_ips · 11_threat_intel · 12_roadmap
v1 research docs:   01_research/{LITERATURE_AND_GAP, RESEARCH_PAPER_BLUEPRINT}
v1 AI detail:       07_ai/detail/{AI_CONTRACTS, LLM_PROMPTS, AI_GOLDEN_TESTS, AI_ENV_SETUP}
v1 prompts:         13_prompts/{PROMPTS_FRONTEND_FIREBASE, PROMPTS_BACKEND_CLAUDECODE}
v2 everything:      V2/  (overview, research, W1–W6, integration, experiments, prompts)
this checklist:     BUILD_ORDER_MASTER.md  <-- you are here
```

## Three rules that keep you out of trouble
1. **Never skip the golden tests.** GT-3 (EFM=0.583) is the guardian of your novelty. If it fails, stop and fix before moving on.
2. **One prompt at a time; run its tests before the next.** Tag the commit (roadmap §3).
3. **If Claude Code invents a shape or a prompt, correct it against `AI_CONTRACTS.md` / `LLM_PROMPTS.md`.** Those two files are the source of truth.
