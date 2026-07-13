# SENTINELX — Frontend UI Documentation

> Document 12. Screen-by-screen spec for generating the UI in Firebase Studio / Google AI Studio, then cloning locally. Every screen maps to real backend endpoints (BACKEND.md) — nothing here is mock.

---

## 1. Design direction (so it doesn't look AI-templated)
Subject: a security operations console whose distinctive job is **showing the reasoning behind every action**, not just numbers. The signature element is the **Justification Panel** — a single, consistent card that appears everywhere an action or detection is shown, containing: evidence (SHAP bars) → technique (ATT&CK) → decision → narrative → EFM badge. That card is the product's identity.

- **Palette (dark analyst console, not the AI-default cream):** deep slate `#0F1620` background, panel `#182230`, text `#E6EDF3`, muted `#7D8CA0`, positive `#3FB950`, warning `#D29922`, critical `#F85149`, accent `#4C8DFF` (evidence bars). One accent used only for evidence/trust visuals.
- **Type:** display/headers `Space Grotesk` (characterful, technical); body/UI `Inter`; data/monospace `JetBrains Mono` for IPs, feature values, IDs.
- **Structure:** left nav rail, top context bar (safe-mode indicator, LLM/model version, live status dot), main content. Density = SOC-appropriate (compact tables, not marketing whitespace).
- **Trust visuals:** EFM shown as a small labeled badge (green ≥τ, amber below) — never a bare number without the "explanation confidence" label.
- Quality floor: responsive to tablet, visible keyboard focus, reduced-motion respected, real empty/error states.

## 2. Global shell
- **Left nav:** Dashboard, Alerts, Incidents, Actions & Approvals, Explanations, Policies, Admin, Experiments (researcher), Audit.
- **Top bar:** live connection dot (WS), Safe Mode toggle indicator, current user + role, model/LLM version chip.
- **Auth gate:** login screen; role determines which nav items render.

## 3. Screens

### S1 — Login
- Email + password, error state ("Email or password is incorrect."), no self-signup (admin creates users).
- API: `POST /auth/login`.

### S2 — Dashboard (Analyst home)
- **Top row cards (all live):** Alerts (24h), Open Incidents, Pending Approvals, Flagged Explanations (EFM below τ). Numbers come from real queries.
- **Attack timeline:** stream/scroll of recent alerts with severity color + technique.
- **Severity distribution:** Low/Med/High/Critical bar (your abstract's severity feature).
- **Live feed panel:** WS-pushed new alerts/actions.
- Empty state: "No alerts yet. Start a replay from Experiments to see detections."
- API: `GET /alerts`, `GET /incidents`, `GET /actions?status=pending`, `WS /stream`.

### S3 — Alerts list
- Filterable table: time, src IP (mono), class, confidence, severity, status. Filters: time range, class, severity, status.
- Row click → S4.
- API: `GET /alerts?...`.

### S4 — Alert detail (**Justification Panel lives here**)
- Header: class, confidence, severity, timestamp, src/dst.
- **Evidence:** horizontal SHAP contribution bars (feature name + value + signed contribution). Toggle SHAP/LIME (`?method=`).
- **ATT&CK technique:** id, name, tactic, mitigation text.
- **Narrative:** analyst-audience text + **EFM badge** ("Explanation confidence 0.91"). If flagged, show amber "Low-confidence explanation — review before trusting."
- **Perturbation tool:** button "Test explanation" → runs perturbation, shows whether removing cited features flips the prediction (this is E2/PC made visible — great for the demo/paper screenshots).
- Actions spawned by this alert (link to S6).
- API: `GET /alerts/{id}`, `/explanation`, `/perturb`, `GET /narratives/{alert_id}`.

### S5 — Incident detail
- Correlated alerts, timeline, aggregated risk, technique, source. Link to actions.
- API: `GET /incidents/{id}`.

### S6 — Actions & Approvals (**core screen — C1**)
- Two tabs: **Pending approvals** and **All actions**.
- Each action card = the **Justification Panel**: action type + target, risk score + band, evidence (top SHAP features), technique, narrative, EFM badge, rollback info, policy, autonomy.
- Buttons: **Approve** / **Reject (with reason)** for pending; **Rollback** for applied; **Trigger manual action** (opens a form).
- Reject requires a reason (textarea). Approve shows a confirm with the exact effect ("This will block 10.0.0.5. Reversible for 1h.").
- API: `GET /actions`, `POST /actions/{id}/approve|reject|rollback`, `POST /actions/manual`.

### S7 — Explanations explorer (research/analyst)
- Table of narratives with EFM, ANA, PC columns; filter "flagged only."
- Detail view compares: numeric SHAP top-k vs features the narrative *claimed* (highlight matches/hallucinations). This visualizes C3 directly — put a screenshot in the paper.
- Feedback buttons: mark faithful/unfaithful.
- API: `GET /experiments/metrics?exp=E3`, `GET /narratives/...`, `POST /narratives/{id}/feedback`.

### S8 — Policies (admin)
- Table of policies: class, min risk, action, autonomy, reversible, enabled. Create/edit form.
- Clear copy: "When {class} with risk ≥ {x}, {action}, requiring {autonomy}."
- API: `GET/POST/PUT /policies`.

### S9 — Admin
- **Safe mode** master toggle (big, obvious, with current state).
- Detection thresholds per class (sliders + numeric).
- Users & roles CRUD.
- Model/drift panel: class distribution, confidence histogram, PSI drift flag.
- API: `/admin/safe-mode`, `/admin/thresholds`, `/admin/users`, `/admin/drift`.

### S10 — Experiments (researcher)
- Start CICIDS replay (choose attack file, rate). Live progress.
- Metrics dashboard: E1 (confusion matrix + per-class P/R/F1), E2 (perturbation table), E3 (EFM distribution), E4 (action validity, rollback success). Export CSV.
- This screen is basically your **paper figure generator**.
- API: `POST /experiments/replay`, `GET /experiments/metrics`.

### S11 — Audit (auditor/admin, read-only)
- Immutable log table: time, actor, event, entity, detail. Filter by type/actor/time.
- API: `GET /audit`.

## 4. Component library (reused)
- `JustificationPanel` (the signature) — used in S4, S6, S7.
- `ShapBars` — signed horizontal bars, mono values.
- `EfmBadge` — labeled trust badge with threshold coloring.
- `SeverityTag`, `StatusTag`, `TechniqueChip`.
- `LiveDot` (WS status), `SafeModeIndicator`.
- `DataTable` (sortable, filterable, paginated), `ConfirmDialog`, `EmptyState`, `ErrorState`.

## 5. States & rules (write real ones, not "Loading…")
- Loading: skeletons on tables/cards.
- Empty: actionable ("No pending approvals. High-risk detections will appear here for review.").
- Error: "Couldn't load alerts. Retry." + retry button; never a raw stack trace.
- Validation: reject-reason required; threshold inputs bounded 0–1.
- Role gating: hide nav + disable actions the role can't perform (server still enforces).

## 6. Data contract note for Firebase generation
The UI must call the real backend. When generating in Firebase Studio, build against the documented endpoints and shapes. If Firebase generates its own mock data, replace the data layer with `fetch` to `http://localhost:8000` (backend) after cloning. Keep all API paths in one `api.ts` client so swapping mock→real is one file.
