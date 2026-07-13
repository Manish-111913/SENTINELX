# SENTINELX — Software Requirements Specification (SRS)

> Document 3. Written to be handed directly to a dev team (or to Claude Code / Copilot as context).

---

## 1. Vision
A locally-runnable, explainable IDS+IPS platform where every detection is explained with SHAP/LIME, every automated prevention action carries an evidence-bound justification and natural-language narrative, and the narrative's honesty is measured (EFM). Runs on a laptop for the FYP/demo; the same codebase scales to production by config change only.

## 2. Objectives
- O1: Detect DoS, brute-force, and port-scan attacks from network flows in near real time.
- O2: Explain each detection (feature attribution) and each prevention (justification object).
- O3: Generate faithful NL narratives grounded in attribution + threat intel; measure faithfulness.
- O4: Automate response with rollback, approval workflow, and safe mode.
- O5: Provide a real-time analyst dashboard.
- O6: Be reproducible and offline-capable.

## 3. Stakeholders
- **SOC Analyst** (primary user): reviews alerts, approves/rejects actions, reads explanations.
- **Security Admin**: manages users/roles, policies, detection thresholds, autonomy level.
- **Researcher (you)**: runs experiments, exports metrics, reproduces baseline.
- **Auditor**: reads immutable audit log of every action + its justification.

## 4. User roles (RBAC)
| Role | Capabilities |
|---|---|
| Viewer | read dashboards, alerts, explanations |
| Analyst | + acknowledge alerts, approve/reject prevention actions, trigger manual actions |
| Admin | + manage users, policies, thresholds, autonomy, safe mode |
| Researcher | + run experiments, export datasets/metrics, replay traffic |

## 5. Functional requirements

### FR-Detection
- FR-D1: Ingest network flows (from CSV replay for demo; from a live/simulated feed in prod mode).
- FR-D2: Preprocess flows into the model feature vector (documented pipeline, versioned).
- FR-D3: Classify each flow (normal / attack-class) with confidence via XGBoost (primary) and MLP (baseline).
- FR-D4: Raise an **Alert** for any attack-class prediction above threshold; persist it.
- FR-D5: Correlate related alerts (same source, time window, technique) into **Incidents**.

### FR-Explainability
- FR-X1: For every alert, compute top-k SHAP values (and LIME on demand).
- FR-X2: Store the **attribution object** with the alert.
- FR-X3: Provide per-feature contribution visualization data to the frontend.
- FR-X4: Run perturbation-consistency on demand for an alert (E2/E3 support).

### FR-Prevention (XPE)
- FR-P1: Compute a **risk score** per alert (confidence × technique severity × asset value × correlation weight).
- FR-P2: Select an action from policy (block IP, rate-limit, isolate host, lock account, terminate session, quarantine, none).
- FR-P3: Build a **Justification Object** (schema in Blueprint) before executing.
- FR-P4: Respect **autonomy level**: `suggest` (analyst does it), `approval_required` (queued for approval), `autonomous` (executes, still logs + reversible).
- FR-P5: **Rollback**: every action stores its inverse; analyst can revert; auto-revert on TTL for reversible actions.
- FR-P6: **Safe mode**: global switch that forces all actions to `suggest` only.
- FR-P7: Enforcement is **pluggable**: a local demo enforcer (iptables/simulated firewall table in DB) vs a production connector interface.

### FR-NL-Explanation (C2)
- FR-N1: Generate a narrative from attribution object + retrieved ATT&CK context, via the configured LLM.
- FR-N2: The LLM must return structured output listing which features/techniques it used (for EFM).
- FR-N3: Compute EFM for the narrative; store it; flag if below threshold.
- FR-N4: Provide role-tailored explanations: analyst (technical), executive (impact summary).

### FR-Platform
- FR-A1: Auth (JWT), RBAC, user & policy management.
- FR-A2: Real-time push of new alerts/actions to dashboard (WebSocket/SSE).
- FR-A3: Immutable audit log of all actions, approvals, rollbacks, config changes.
- FR-A4: Reports/exports (CSV/PDF) for incidents and experiment metrics.
- FR-A5: Health checks, config endpoint, model version info.

## 6. Non-functional requirements
- NFR-1 **Performance**: detection+explanation < 500 ms/flow on a laptop; narrative generation async (not on the hot path).
- NFR-2 **Local-first**: full stack runs offline via Docker Compose; no cloud dependency required.
- NFR-3 **Reproducibility**: fixed seeds; pinned dependencies; dataset + model versions recorded.
- NFR-4 **Security**: no plaintext secrets; RBAC enforced server-side; audit immutability.
- NFR-5 **Observability**: structured logs, per-stage timing metrics, model-drift indicators.
- NFR-6 **Portability**: SQLite→PostgreSQL, Ollama→API via env vars only.
- NFR-7 **Maintainability**: modular services, typed APIs (OpenAPI), tests.

## 7. Constraints
- Must run on commodity hardware (8–16 GB RAM, CPU-only acceptable; small LLM).
- Frontend generated via Firebase Studio / Google AI Studio then cloned locally.
- Backend built with Python (shared language with ML) — FastAPI.

## 8. Business rules
- BR-1: No destructive action executes without a valid Justification Object.
- BR-2: Actions with EFM below threshold OR risk score in the "ambiguous" band always require human approval regardless of autonomy setting.
- BR-3: Safe mode overrides all autonomy.
- BR-4: Every action is reversible OR explicitly marked irreversible and then always requires approval.

## 9. Acceptance criteria (demo-ready definition of done)
- AC-1: Replaying a CICIDS2017 attack file produces alerts with correct classes and visible SHAP explanations.
- AC-2: A high-risk DoS alert produces a Justification Object, a narrative, an EFM score, and (in approval mode) an approval task.
- AC-3: Approving the action "blocks" the IP (visible in the firewall table); rollback restores it.
- AC-4: Safe mode converts all pending autonomous actions to suggestions.
- AC-5: Researcher can export E1–E4 metrics as CSV.
- AC-6: Whole system starts with `docker compose up` offline.
