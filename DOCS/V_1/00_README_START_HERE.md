# SENTINELX — Master Documentation Index

**Project:** SENTINELX — An Explainable Intrusion Detection *and Prevention* System with Faithfully-Grounded Natural-Language Explanations
**Type:** Final Year Project + IEEE Research Paper
**Baseline paper:** Gaspar, Silva & Silva, *"Explainable AI for Intrusion Detection Systems: LIME and SHAP Applicability on Multi-Layer Perceptron"*, IEEE Access, 2024.

---

## 0. Read this first — what this project actually is

The baseline paper is a **narrow study**: it explains one pre-trained MLP with LIME/SHAP and validates the explanations. It has **no IPS, no dashboard, no real-time pipeline, no automation**.

SENTINELX is a **complete platform** in which that study is one small module. But the platform is *not* the research novelty — reviewers see "LIME/SHAP on IDS" as saturated. **The publishable novelty of this project is the triangle below.** Everything else is engineering scaffolding: needed for the FYP demo, documented as such, not claimed as contribution.

### The Novelty Triangle (memorize this — it is the spine of your paper)

| # | Contribution | Why it's novel (evidence) |
|---|---|---|
| **C1** | **Explainable Prevention Engine (XPE)** — every automated IPS action (block, rate-limit, isolate, lock) carries a machine-readable, evidence-linked justification; rollback is bound to that justification. | XAI literature explains *why an alert fired*, almost never *why a response was taken*. arXiv 2303.12942 explicitly flags IPS decision explainability as underexplored. |
| **C2** | **Faithfully-Grounded NL Explanation Layer** — an LLM converts SHAP/LIME attributions + retrieved MITRE ATT&CK context into an analyst-readable narrative, **constrained to only speak from the numeric evidence** (RAG-grounded, no free hallucination). | Frontiers 2026 & arXiv 2503.02065 surveys: feature-attribution output is not analyst-actionable; LLM copilots hallucinate and are not evaluated for faithfulness. |
| **C3** | **Explanation Faithfulness Metric (EFM)** — a quantitative score measuring agreement between the numeric XAI output and the generated narrative, plus a perturbation-consistency test (extends the base paper's perturbation idea from detection to the *explanation-to-language* boundary). | No standard metric exists linking numeric attribution to generated text; CORTEX (arXiv 2510.00311) lists faithfulness as an open problem. |

**Your one-sentence paper claim:** *"We move explainability from detection to prevention, ground it in a faithfulness-verified natural-language layer, and quantify that faithfulness — evaluated on CICIDS2017 with a direct comparison to the MLP/LIME/SHAP baseline."*

---

## 1. Document set (build/read order)

| Order | Folder | Document | Purpose |
|---|---|---|---|
| 1 | `01_research/` | `LITERATURE_AND_GAP_ANALYSIS.md` | Survey + comparison table + evidenced gaps. Lock the paper angle. |
| 2 | `01_research/` | `RESEARCH_PAPER_BLUEPRINT.md` | Section-by-section paper skeleton, experiments, metrics, datasets. |
| 3 | `02_requirements/` | `SRS.md` | Vision, functional + non-functional requirements, acceptance criteria. |
| 4 | `03_architecture/` | `SYSTEM_ARCHITECTURE.md` | Components, data flow, sequence diagrams, local→prod path. |
| 5 | `06_database/` | `DATABASE.md` | Schema, ER, indexes, retention. |
| 6 | `07_ai/` | `AI_MODELS.md` | Detection models, training, inference, LLM integration, RAG. |
| 7 | `08_xai/` | `EXPLAINABLE_AI.md` | SHAP/LIME pipeline, C1/C2/C3 mechanics, faithfulness metric. |
| 8 | `09_ids/` | `IDS.md` | Detection pipeline, alert engine, correlation. |
| 9 | `10_ips/` | `IPS.md` | Decision engine, XPE, rollback, approval, safe mode. |
| 10 | `11_threat_intel/` | `THREAT_INTEL.md` | MITRE ATT&CK, IOC, Sigma mapping, knowledge base for RAG. |
| 11 | `04_backend/` | `BACKEND.md` | API spec, services, auth/RBAC, queues, streaming. |
| 12 | `05_frontend/` | `FRONTEND_UI.md` | Every screen/widget, for Firebase/Google AI Studio generation. |
| 13 | `12_roadmap/` | `DEVELOPMENT_ROADMAP.md` | Sprints, folder structure, git, CI/CD, local→prod. |
| 14 | `13_prompts/` | `PROMPTS_FRONTEND_FIREBASE.md` | Copy-paste prompts for building UI in Firebase Studio. |
| 15 | `13_prompts/` | `PROMPTS_BACKEND_CLAUDECODE.md` | Copy-paste prompts for Claude Code / Copilot to build backend + AI. |

---

## 2. How you will actually build this (your workflow)

1. **Lock the paper** — read docs 1 & 2. Confirm the novelty triangle. Register/download datasets.
2. **Build the UI first** (your plan) — open `13_prompts/PROMPTS_FRONTEND_FIREBASE.md`, paste prompts into Firebase Studio / Google AI Studio screen by screen. You get a clickable React frontend.
3. **Clone the project locally.**
4. **Build the backend + AI** — open `13_prompts/PROMPTS_BACKEND_CLAUDECODE.md`, paste prompts into Claude Code / Copilot in order. Each prompt says **which docs to attach** as context.
5. **Wire frontend ↔ backend**, run locally with Docker Compose.
6. **Run experiments** (doc 2 + doc 8), collect numbers, write the paper.
7. **Production later** — follow the local→prod section in each doc; nothing needs rewriting, only config swaps (SQLite→Postgres, Ollama→API, single-node→Docker/Cloud).

---

## 3. Golden rules (so it stays real, not a toy)

- **Nothing hardcoded, nothing faked.** Every dashboard number comes from a real DB row produced by a real detection.
- **The MLP baseline is sacred.** Keep it identical in spirit to the base paper so your comparison table is defensible.
- **Faithfulness before fluency.** The LLM narrative must never state a cause the SHAP values don't support. If it does, EFM catches it and the narrative is flagged.
- **Human-in-the-loop for destructive IPS actions** by default (approval workflow); full autonomy is a toggle you evaluate separately.
