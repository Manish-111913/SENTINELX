# SENTINELX — COMPLETE BUILD WALKTHROUGH (v1 + v2 + v3, from scratch)

> Keep this open beside you while you build. Do everything **top to bottom, one step at a time.** Finish each ✅ check and `git commit` before moving on. You WILL hit errors — that's normal building; copy the exact error and ask for help with the phase number.
>
> **Mental model:** v1 = build + publish (do this). v2 = strengthen the paper / 2nd paper (optional). v3 = production someday (roadmap, not FYP work). If you only have time for one thing: **finish v1.**
>
> In this doc, `@docs/...` means "attach this file to the AI prompt so it reads it first." Always keep `@docs/00_README_START_HERE.md` attached.

---

# PART 0 — SETUP (install everything once)

**0.1 Install Python 3.11** — python.org → Python 3.11.x (NOT 3.13). On Windows tick "Add Python to PATH."
Check: `python --version` → `Python 3.11.x` (Mac: `python3 --version`).

**0.2 Install Git** — git-scm.com, default options. Check: `git --version`.

**0.3 Install VS Code** — code.visualstudio.com.

**0.4 Install Node.js** — nodejs.org (LTS). Check: `node --version` and `npm --version`.

**0.5 Install Ollama (local AI)** — ollama.com. Then in a terminal:
```
ollama pull llama3.1:8b
```
(If <16GB RAM: `ollama pull mistral` instead.)

**0.6 Get the dataset** — make a free kaggle.com account, download dataset **`dhoogla/cicids2017`** (cleaned version, easiest). Keep the files handy.

**0.7 Install Claude Code** — in a terminal:
```
npm install -g @anthropic-ai/claude-code
```

✅ **Check:** `python --version`, `git --version`, `node --version`, `ollama --version` all work; dataset downloaded.

---

# PART 1 — CREATE THE PROJECT

**1.1** Make a folder called `sentinelx`. Open it in VS Code (`File → Open Folder`).

**1.2** Open the terminal in VS Code (`Terminal → New Terminal`). All commands go here.

**1.3** Inside `sentinelx`, create a folder `docs` and copy the ENTIRE `SENTINELX` documentation folder (all v1/v2/v3 files) into it.

**1.4** Create folders so you have: `data/cicids2017/raw` and move the Kaggle CSV files into `raw`.

**1.5** Create a virtual environment:
```
python -m venv venv
```
Activate it — Windows: `venv\Scripts\activate` · Mac/Linux: `source venv/bin/activate`
You should see `(venv)` at the start of the terminal line.

**1.6** Start Git:
```
git init
```

**1.7** Start Claude Code (sign in when asked):
```
claude
```

✅ **Check:** you see `(venv)`; `docs/` and `data/cicids2017/raw/` exist; `claude` is running.

---

# PART 2 — BUILD v1 (the real system + your paper)

> Backend prompts live in `docs/13_prompts/PROMPTS_BACKEND_CLAUDECODE.md`.
> Frontend prompts live in `docs/13_prompts/PROMPTS_FRONTEND_FIREBASE.md`.
> After each phase: `git add -A && git commit -m "phase X"`.

## Phase 1 — Frontend screens (in the browser)
1. Go to **firebase.studio** → sign in with Google → new app.
2. Paste **Prompt 0** (paste the contents of `docs/05_frontend/FRONTEND_UI.md` as context).
3. Paste **Prompts 1–7**, one at a time. **Skip Prompt 8** for now.
4. Export/download the project → unzip into `sentinelx/frontend`.

✅ You can click through a dark dashboard/alerts/actions with fake data.

## Phase 2 — Backend scaffold + DB + login (in VS Code / Claude Code)
**P0** · attach `@docs/00_README_START_HERE.md @docs/04_backend/BACKEND.md @docs/12_roadmap/DEVELOPMENT_ROADMAP.md @docs/07_ai/detail/AI_ENV_SETUP.md`
- Run what it says (usually `uvicorn app.main:app --reload`). Open `http://localhost:8000/health`.
- `pip freeze > requirements.lock`

**P1** · attach `@docs/00_README_START_HERE.md @docs/06_database/DATABASE.md @docs/02_requirements/SRS.md`

✅ `/health` OK; you can log in as the admin user.

## Phase 3 — Detection (first real result, E1)
**P2** · attach `@docs/07_ai/AI_MODELS.md @docs/09_ids/IDS.md @docs/01_research/RESEARCH_PAPER_BLUEPRINT.md @docs/07_ai/detail/AI_ENV_SETUP.md @docs/07_ai/detail/AI_CONTRACTS.md`
- Run the `train.py` it writes (uses your dataset).

✅ Replaying an attack file makes alerts; per-class accuracy/precision/recall/F1 visible. Verify **GT-1**.
⚠️ Most errors happen here (dataset columns/NaN/inf). If it breaks, bring the error + open `AI_ENV_SETUP.md §6`.

## Phase 4 — Explanations (SHAP/LIME, E2)
**P3** · attach `@docs/08_xai/EXPLAINABLE_AI.md @docs/07_ai/AI_MODELS.md @docs/07_ai/detail/AI_CONTRACTS.md @docs/07_ai/detail/AI_GOLDEN_TESTS.md @docs/07_ai/detail/AI_ENV_SETUP.md`

✅ Alert shows SHAP bars; perturbation test works. Verify **GT-1, GT-2**.

## Phase 5 — Prevention (novelty C1, E4)
**P4** · attach `@docs/10_ips/IPS.md @docs/08_xai/EXPLAINABLE_AI.md @docs/01_research/RESEARCH_PAPER_BLUEPRINT.md @docs/07_ai/detail/AI_CONTRACTS.md @docs/07_ai/detail/AI_GOLDEN_TESTS.md`

✅ High-risk alert → justified action → approve → IP "blocked" → rollback undoes it → safe mode = suggestions. Verify **GT-4**.

## Phase 6 — Threat intel (feeds the AI)
**P5** · attach `@docs/11_threat_intel/THREAT_INTEL.md @docs/07_ai/AI_MODELS.md @docs/07_ai/detail/AI_CONTRACTS.md @docs/07_ai/detail/AI_ENV_SETUP.md`

✅ Each attack class retrieves the right MITRE technique, offline.

## Phase 7 — AI narrative + EFM (biggest novelty C2+C3, E3)
Make sure Ollama is running. 
**P6** · attach `@docs/08_xai/EXPLAINABLE_AI.md @docs/07_ai/AI_MODELS.md @docs/07_ai/detail/AI_CONTRACTS.md @docs/07_ai/detail/LLM_PROMPTS.md @docs/07_ai/detail/AI_GOLDEN_TESTS.md @docs/07_ai/detail/AI_ENV_SETUP.md`

✅ **The important one.** Actions get plain-English explanation + EFM score; low-EFM flagged + forced to approval; AI failure falls back without crashing. Verify **GT-3 (EFM ≈ 0.583), GT-3b, GT-5, GT-6**. If GT-3 passes, your core contribution is correct.

## Phase 8 — Connect everything + live updates
**P7** · attach `@docs/03_architecture/SYSTEM_ARCHITECTURE.md @docs/04_backend/BACKEND.md @docs/07_ai/detail/AI_CONTRACTS.md`

✅ One attack file end-to-end → alert → justified action → narrative + EFM, visible via API + pushed live.

## Phase 9 — Hook up the frontend
Run **Frontend Prompt 8** (set API URL to `http://localhost:8000`) in Firebase or the cloned `frontend/`.

✅ Dashboard shows REAL data, updating live.


## This is the Prompt 8 — Wire everything to the real backend (run after cloning locally)
```
Replace all mock data with real API calls. In src/api.ts, set the base URL to the SENTINELX backend (http://localhost:8000) and implement every function as a fetch call to the documented FastAPI endpoints, attaching the JWT from login as a Bearer token. Implement the WebSocket subscription to ws://localhost:8000/stream and dispatch incoming events to the Dashboard live feed, Alerts list, and Actions page. Ensure loading skeletons, empty states, and error states (with retry) are shown for every data fetch. Do not fabricate any data — if an endpoint returns empty, show the empty state.
```


## Phase 10 — Experiments + paper (v1 DONE)
**P8** · attach `@docs/12_roadmap/DEVELOPMENT_ROADMAP.md`
- Export E1–E6 numbers from the Experiments screen. Screenshot the key screens.
- Fill `docs/01_research/RESEARCH_PAPER_BLUEPRINT.md` with real numbers.
- Check acceptance criteria AC-1..AC-6 in `docs/02_requirements/SRS.md`.

✅ **Full app runs with `docker compose up`; you have real numbers + screenshots. This is a complete, publishable v1. You can stop and submit here.**

## 1. v1 — Single narrative generator (C2)

### System prompt (constant)
```
You are SENTINELX's security explanation engine. Your job is to explain, in
clear language, why a network flow was classified as an attack and why a
prevention action was chosen.

STRICT RULES:
- You may ONLY reference the features, values, technique, and action provided
  in the input. Do NOT introduce any cause, feature, or technique that is not
  in the input.
- Do NOT speculate about attacker identity, motivation, or events not in the data.
- Be concise and factual. No marketing language.
- You MUST respond with ONLY a valid JSON object, no preamble, no markdown
  fences, in exactly this schema:
  {
    "narrative": "<your explanation as a string>",
    "claimed_features": ["<exact feature names you actually used>"],
    "claimed_techniques": ["<exact technique ids you actually used>"]
  }
- Every name in claimed_features MUST be copied exactly from the provided
  top_features. Every id in claimed_techniques MUST be a provided technique id.
```

### User prompt (templated per alert)
```
DETECTION:
- predicted_class: {predicted_class}
- confidence: {confidence}

TOP CONTRIBUTING FEATURES (name | value | contribution toward the classification):
{for f in top_features}
- {f.feature} | {f.value} | {f.contribution}
{end}

ATT&CK TECHNIQUE:
- id: {technique_id}
- name: {technique_name}
- tactic: {tactic}
- mitigation: {mitigation}

PREVENTION ACTION CHOSEN:
- action_type: {action_type}
- target: {target}
- policy autonomy: {autonomy}

AUDIENCE: {audience}
- If audience is "analyst": be technical; reference the specific features and
  technique; end with the recommended next step.
- If audience is "exec": no jargon; 2-3 sentences; focus on what was detected,
  the business risk level ({risk_band}), and what action was taken.

Produce the JSON now.
```

### Post-processing (in code, not the LLM)
1. Parse JSON. If it fails: strip ```json fences, retry parse. If still fails: retry the call ONCE with appended text "Return ONLY the JSON object." If still fails: use the fallback template below, set flagged=true.
2. Validate every `claimed_features` entry is in the provided top_features feature names; drop invalid ones but record them (they raise EFM hallucination_rate).
3. Pass to efm.compute.

### Fallback template narrative (deterministic, no LLM)
```
"Flow classified as {predicted_class} (confidence {confidence:.2f}). Primary
drivers: {top 3 feature names}. Mapped to {technique_id} {technique_name}.
Action: {action_type} on {target}. [Auto-generated fallback — LLM explanation
unavailable.]"
claimed_features = top 3 feature names; claimed_techniques = [technique_id]
```



---

# PART 3 — BUILD v2 (optional: strengthen the paper / 2nd paper)

> ONLY start after v1 works and its experiments pass. v2 is a **menu** — do NOT build all of it.
> Prompts: `docs/V2/10_prompts/PROMPTS_V2_CLAUDECODE.md` and `.../PROMPTS_V2_FRONTEND.md`.
> Full detail: `docs/V2/BUILD_ORDER_V2.md`.

## v2 Phase A — Pick ONE path (read `docs/V2/00_overview/00_README_V2.md`)
- **Path 1 (recommended: strengthen v1 paper):** do W4 → W6 → W3.
- **Path 2 (second paper, adversarial):** do W1 (+ W6).
- **Path 3 (second paper, RL):** do W5 (+ W6).
If unsure: **Path 1**, and if you do only ONE thing, do **W4** (it validates your EFM metric — the biggest paper-strengthener).

## v2 Phase B — Setup (all paths)
**v2-setup prompt** · attach `@docs/V2/08_integration/V2_INTEGRATION.md @docs/V2/11_detail/V2_AI_CONTRACTS.md @docs/V2/11_detail/V2_ENV_SETUP.md`
- Installs v2 config flags (all default to v1 behavior), the v2 package skeleton, and the DB additions.
- Install any extra deps your path needs; `pip freeze > requirements.lock`.

✅ v1 still works with all v2 flags off.

## Now do ONLY your path's workstreams. For each: prompt → verify golden tests → build its screen → run its experiment → commit.

### W4 — Validate EFM (Path 1; the single highest-value v2 item)
Prompt **W4** · attach `@docs/V2/05_efm_validation/W4_EFM_VALIDATION.md @docs/08_xai/EXPLAINABLE_AI.md @docs/V2/11_detail/V2_AI_CONTRACTS.md @docs/V2/11_detail/V2_GOLDEN_TESTS.md @docs/V2/11_detail/V2_ENV_SETUP.md`
Frontend: build screen **V2-S4** (from `PROMPTS_V2_FRONTEND.md`).
Experiment: **E10** (human study + sensitivity + ablation).
✅ Verify **GT-W4a, GT-W4b, GT-W4c**. You now show EFM tracks human judgment.

### W6 — Cross-dataset (all paths)
Prompt **W6** · attach `@docs/V2/07_cross_dataset/W6_CROSS_DATASET.md @docs/07_ai/AI_MODELS.md @docs/V2/11_detail/V2_AI_CONTRACTS.md @docs/V2/11_detail/V2_ENV_SETUP.md @docs/V2/11_detail/V2_GOLDEN_TESTS.md`
Frontend: build screen **V2-S6**. Experiment: **E12** + the ADFA head-to-head vs the base paper.
✅ Verify **GT-W6a, GT-W6b, GT-W6c**.

### W3 — Counterfactual recourse (Path 1)
Prompt **W3** · attach `@docs/V2/04_counterfactual/W3_COUNTERFACTUAL.md @docs/08_xai/EXPLAINABLE_AI.md @docs/10_ips/IPS.md @docs/V2/11_detail/V2_AI_CONTRACTS.md @docs/V2/11_detail/V2_GOLDEN_TESTS.md`
Frontend: screen **V2-S3**. Experiment: **E9**.
✅ Verify **GT-W3a, GT-W3b**.

### W1 — Adversarial XAI + defense (Path 2 spine)
Prompt **W1** · attach `@docs/V2/02_adversarial_xai/W1_ADVERSARIAL_XAI.md @docs/08_xai/EXPLAINABLE_AI.md @docs/V2/11_detail/V2_AI_CONTRACTS.md @docs/V2/11_detail/V2_GOLDEN_TESTS.md @docs/V2/11_detail/V2_ENV_SETUP.md`
Frontend: screen **V2-S1**. Experiment: **E7**.
✅ Verify **GT-W1a (attack lowers EFM — core result), GT-W1b, GT-W1c**.

### W2 — Multi-agent explanation (flagship option)
Prompt **W2** · attach `@docs/V2/03_multiagent/W2_MULTIAGENT.md @docs/07_ai/AI_MODELS.md @docs/07_ai/detail/LLM_PROMPTS.md @docs/V2/11_detail/V2_AI_CONTRACTS.md @docs/V2/11_detail/V2_GOLDEN_TESTS.md`
Frontend: screen **V2-S2**. Experiment: **E8**.
✅ Verify **GT-W2a, GT-W2b, GT-W2c**.

### W5 — Explainable RL prevention (Path 3 spine)
Prompt **W5** · attach `@docs/V2/06_rl_prevention/W5_RL_PREVENTION.md @docs/10_ips/IPS.md @docs/V2/11_detail/V2_AI_CONTRACTS.md @docs/V2/11_detail/V2_GOLDEN_TESTS.md @docs/V2/11_detail/V2_ENV_SETUP.md`
Frontend: screen **V2-S5**. Experiment: **E11**.
✅ Verify **GT-W5a..d**.

## v2 Phase Z — Write it up
Put E7–E12 numbers into `docs/V2/01_research/V2_PAPER_BLUEPRINT.md`. Choose Route A (strengthen v1 paper) or Route B (second paper). Add screenshots.

✅ **Strengthened v1 paper, or a second paper draft, with real paired-comparison results.**

---

# PART 4 — v3 (production, ONLY if this becomes a real product)

> **Skip this during your FYP.** v3 has no paper value. It's a staged roadmap for later. Full detail: `docs/V3/09_migration/V3_MIGRATION_ROADMAP.md`. Do stages IN ORDER and STOP when the deployment's needs are met — you rarely need all of it.

## v3 Stage 0 — Baseline (you already have it)
Your working v1 (docker-compose, SQLite, Ollama, simulated enforcer). Fine for demo.

## v3 Stage 1 — "Real but small" (lowest effort, do this first if going live)
Read `docs/V3/09_migration/V3_MIGRATION_ROADMAP.md` (Stage 1) + `docs/V3/02_infrastructure/V3_INFRASTRUCTURE.md`.
- Swap SQLite → managed **PostgreSQL** (change `DATABASE_URL` only).
- Swap in-process queue → managed **Redis/queue** (env only).
- Add **one real enforcer** connector in **dry-run**, then approval-required (`docs/V3/04_integrations/V3_INTEGRATIONS.md §4`).
- Add basic **observability** (metrics + logs) (`docs/V3/08_observability/V3_OBSERVABILITY.md`).
- Store secrets in a secrets manager.
✅ Runs 24/7 for real traffic, monitored, with reversible real actions. **This is a credible pilot.**

## v3 Stage 2 — "Hardened single-tenant"
Read `V3_SECURITY_COMPLIANCE.md` + `V3_INTEGRATIONS.md` + `V3_DATA_PIPELINE.md`.
- SSO (OIDC/SAML) + MFA · live flow capture · live TAXII/STIX feeds · WORM audit log · backups + DR · TLS everywhere · alerting/on-call.
✅ Meets a basic SOC2-style operational bar.

## v3 Stage 3 — "Multi-tenant SaaS"
Read `docs/V3/03_multitenancy/V3_MULTITENANCY.md`.
- Add `org_id` everywhere + Postgres RLS · org-scoped RBAC + org_owner/platform_admin · per-tenant config/quotas/feature-flags/LLM budget · SCIM · data residency · offboarding · public API + webhooks.
✅ A second org can be onboarded in isolation.

## v3 Stage 4 — "Scale-out"
Read `docs/V3/01_architecture/V3_ARCHITECTURE.md` + `V3_INFRASTRUCTURE.md` + `V3_DATA_PIPELINE.md` + `V3_OBSERVABILITY.md`.
- Split hot modules into services (detection/explanation/narration/enforcement) · **Kafka** streaming + autoscaling/HPA · model registry + drift monitor + human-gated retraining · scaled LLM serving · canary/blue-green + GitOps · traces/SLOs · multi-region DR.
✅ Meets defined SLOs under production load. **Only when throughput/HA actually demands it.**

## v3 Stage 5 — "Advanced" (defer until there's a concrete reason)
Read `docs/V3/06_advanced_ai/V3_ADVANCED_AI.md`.
- Federated learning (needs ≥2 deployments + privacy requirement) · GNN knowledge-graph correlation (needs scale + campaign data) · RL prevention in prod (shadow + human-gated promotion).
✅ Each is its own project/possible paper. Don't build speculatively.

Before ANY v3 stage, run the decision checklist in `V3_MIGRATION_ROADMAP.md` ("is there a real need, or is it aspiration? if aspiration → stop").

---

# THE RULES THAT KEEP YOU SANE (all versions)
1. **One phase at a time.** Finish the ✅ check and `git commit` before the next.
2. **Golden tests are non-negotiable.** Especially **GT-3 (Phase 7)** for v1 and **GT-W1a / GT-W4a** for v2 — they guard your novelty.
3. **v2 is a menu, v3 is a roadmap.** Don't build all of them. Finish v1 first.
4. **When it breaks, don't panic.** Copy the exact error + name the phase, and get help. That build→break→fix→verify loop IS how real apps get made.
5. **Nothing faked.** If the AI hardcodes a number or fakes data, stop it and point at `00_README_START_HERE.md` and `AI_CONTRACTS.md`.

# THE ONE-LINE PLAN
Setup → build v1 Phases 1–10 (that's your paper + working app) → optionally v2 W4 (validate EFM) → v3 only if it becomes a product.
