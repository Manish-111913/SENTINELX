# SENTINELX — Frontend Build Prompts (Firebase Studio / Google AI Studio)

> Document 14. Paste these prompts, in order, into Firebase Studio (or Google AI Studio's app builder). Each prompt is self-contained. **Attach `FRONTEND_UI.md` to the first prompt** so the tool has the full design system and screen list as context.

**How to use:** Firebase Studio builds a React/TypeScript app from natural-language prompts. Start with Prompt 0 (foundation + design system), then add screens one prompt at a time so each generation stays focused. After all screens exist, run the "wire to real backend" prompt to replace any mock data.

**Global note to include in every prompt:** *"Use TypeScript + React + Tailwind. Keep all API calls in a single `src/api.ts` client. Do not invent a backend; call the documented endpoints. Dark SOC console theme per the attached design system."*

---

## Prompt 0 — Foundation & design system
> Attach: `FRONTEND_UI.md`

```
Build the foundation of a security operations console called SENTINELX in React + TypeScript + Tailwind.

Design system (dark analyst console — do NOT use a light/cream theme):
- Background #0F1620, panels #182230, text #E6EDF3, muted #7D8CA0.
- Semantic: positive #3FB950, warning #D29922, critical #F85149, evidence accent #4C8DFF.
- Fonts: headers "Space Grotesk", body "Inter", data/monospace "JetBrains Mono" (use mono for IPs, IDs, feature values).
- Density: compact, SOC-appropriate. Visible keyboard focus. Respect reduced motion.

Build the app shell:
- Left nav rail: Dashboard, Alerts, Incidents, Actions & Approvals, Explanations, Policies, Admin, Experiments, Audit.
- Top bar: live connection dot, a Safe Mode indicator, current user + role chip, a model/LLM version chip.
- A login screen (email + password, error state, no self-signup).
- Role-based nav: given a user role (viewer/analyst/admin/researcher), show only permitted nav items.

Create a single API client at src/api.ts with a configurable base URL (default http://localhost:8000) and typed functions (stub the returns for now). Create reusable components: DataTable (sortable/filterable/paginated), ConfirmDialog, EmptyState, ErrorState, SeverityTag, StatusTag, TechniqueChip, LiveDot, SafeModeIndicator, EfmBadge, ShapBars, JustificationPanel (leave JustificationPanel's inner layout as a labeled placeholder for now).

Use sensible mock data now; it will be replaced with real API calls later. Route each nav item to a stub page.
```

---

## Prompt 1 — Dashboard (S2)
```
Build the Dashboard page for SENTINELX.
- Top row of four live stat cards: Alerts (last 24h), Open Incidents, Pending Approvals, Flagged Explanations (explanations with low confidence). Each card links to its relevant page.
- An "Attack timeline" panel: a scrollable list of recent alerts, each showing timestamp, source IP (mono), attack class, and a colored SeverityTag.
- A "Severity distribution" bar showing counts of Low/Medium/High/Critical.
- A "Live feed" panel that will receive pushed events over a WebSocket at ws://localhost:8000/stream (append new alerts/actions as they arrive).
- Empty state when there are no alerts: "No alerts yet. Start a replay from Experiments to see detections."
Wire to src/api.ts: getAlerts(), getIncidents(), getPendingActions(). Add a getStream() WebSocket subscription helper.
```

---

## Prompt 2 — Alerts list + Alert detail (S3, S4) — the signature screen
```
Build the Alerts list and Alert detail pages.

Alerts list:
- A filterable DataTable: columns time, source IP (mono), attack class, confidence, SeverityTag, StatusTag.
- Filters: time range, class, severity, status. Row click opens Alert detail.

Alert detail — this contains the signature JustificationPanel. Build JustificationPanel fully here:
- Header: attack class, confidence, SeverityTag, timestamp, source/destination IPs (mono).
- Evidence section: ShapBars — horizontal signed bars, one per top feature, showing feature name, its value (mono), and signed contribution; positive contributions in the evidence accent, negative in muted. A toggle switches between SHAP and LIME (call the explanation endpoint with ?method=).
- ATT&CK technique block: technique id, name, tactic, mitigation text (from TechniqueChip + detail).
- Narrative block: the analyst-audience explanation text, with an EfmBadge labeled "Explanation confidence 0.xx" (green if >= threshold, amber if below). If flagged, show an amber banner: "Low-confidence explanation — review before trusting."
- A "Test explanation" button that calls the perturbation endpoint and shows whether removing the cited features changes the prediction (show old vs new prediction).
- A list of prevention actions spawned by this alert, linking to Actions.

Wire to src/api.ts: getAlert(id), getExplanation(id, method), postPerturb(id), getNarrative(alertId, audience).
```

---

## Prompt 3 — Actions & Approvals (S6) — core of the novelty
```
Build the Actions & Approvals page.
- Two tabs: "Pending approvals" and "All actions".
- Each action renders as a JustificationPanel variant showing: action type + target (mono), risk score with its band (Low/Medium/High/Critical), the evidence (top SHAP features via ShapBars), the ATT&CK technique, the grounded narrative + EfmBadge, rollback info (reversible? TTL?), the matched policy, and the autonomy level.
- Pending actions have Approve and Reject buttons. Approve opens a ConfirmDialog stating the exact effect ("This will block 10.0.0.5. Reversible for 1 hour."). Reject requires a reason (textarea, required).
- Applied actions have a Rollback button (with confirm).
- A "Trigger manual action" button opens a form (choose action type + target); on submit it still produces a JustificationPanel.
Wire: getActions(status), approveAction(id), rejectAction(id, reason), rollbackAction(id), createManualAction(payload).
```

---

## Prompt 4 — Explanations explorer (S7) — visualizes C3/EFM
```
Build the Explanations explorer page (for analysts and researchers).
- A DataTable of narratives with columns: alert/action, EFM, ANA, PC, flagged. A "Flagged only" filter.
- Row detail: a side-by-side comparison of (a) the numeric top-k SHAP features and (b) the features the narrative CLAIMED it used — highlight matches in positive color and any claimed-but-not-real feature (hallucination) in critical color. Show the ANA, PC, and EFM values with short plain-language labels ("How well the words match the real drivers", "Whether those drivers actually move the model").
- Feedback buttons: "Mark faithful" / "Mark unfaithful".
Wire: getExplanationMetrics(), getNarrative(id), postNarrativeFeedback(id, verdict).
```

---

## Prompt 5 — Incidents (S5)
```
Build the Incident detail page: show the correlated alerts in a timeline (ordered by time, each with technique + SeverityTag), the aggregated risk score, the technique, and the source. Link each alert to its detail page and show any actions taken for the incident. Wire: getIncident(id).
```

---

## Prompt 6 — Policies (S8) + Admin (S9)
```
Build two admin pages (only visible to admin role).

Policies page:
- DataTable of policies: attack class, minimum risk, action type, autonomy, reversible, enabled.
- Create/edit form with a human-readable preview sentence: "When {class} with risk >= {x}, {action}, requiring {autonomy}."
Wire: getPolicies(), createPolicy(p), updatePolicy(id, p).

Admin page:
- A large, obvious Safe Mode master toggle showing current state, with a confirm ("Safe mode forces all actions to suggestions only.").
- Detection thresholds per attack class (slider 0–1 + numeric input).
- Users & roles table with create/edit (role select).
- A model/drift panel: attack-class distribution, a confidence histogram, and a drift indicator (PSI) with a plain-language status.
Wire: toggleSafeMode(on), getThresholds()/setThresholds(), getUsers()/createUser()/updateUser(), getDrift().
```

---

## Prompt 7 — Experiments (S10) + Audit (S11)
```
Build the Experiments page (researcher role) and the Audit page (auditor/admin, read-only).

Experiments:
- A "Start replay" control: choose an attack dataset file and a replay rate; show live progress.
- A metrics dashboard with four sections: E1 (confusion matrix + per-class precision/recall/F1 table), E2 (perturbation results table), E3 (EFM distribution histogram + averages), E4 (percent of actions with a valid justification + rollback success rate). An "Export CSV" button per section.
Wire: startReplay(file, rate), getMetrics(exp).

Audit:
- A read-only DataTable of the immutable audit log: time, actor, event type, entity type, entity id, and an expandable detail JSON. Filters by event type, actor, time range. No edit/delete controls.
Wire: getAudit(filters).
```

---

## Prompt 8 — Wire everything to the real backend (run after cloning locally)
```
Replace all mock data with real API calls. In src/api.ts, set the base URL to the SENTINELX backend (http://localhost:8000) and implement every function as a fetch call to the documented FastAPI endpoints, attaching the JWT from login as a Bearer token. Implement the WebSocket subscription to ws://localhost:8000/stream and dispatch incoming events to the Dashboard live feed, Alerts list, and Actions page. Ensure loading skeletons, empty states, and error states (with retry) are shown for every data fetch. Do not fabricate any data — if an endpoint returns empty, show the empty state.
```

---

## After Firebase: cloning locally
1. In Firebase Studio, export/download the project (or connect the GitHub repo it created and clone it).
2. `npm install`, create `.env` with `VITE_API_URL=http://localhost:8000`.
3. `npm run dev` — it should talk to your local backend.
4. Commit into your SENTINELX repo under `frontend/`.
