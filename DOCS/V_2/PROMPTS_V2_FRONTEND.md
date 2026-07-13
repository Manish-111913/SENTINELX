# SENTINELX v2 — Frontend Prompts (Firebase Studio / Google AI Studio)

> New/extended screens for the v2 workstreams. Build only the screens for the workstreams you picked. Same dark SOC console design system as v1 (attach v1 `05_frontend/FRONTEND_UI.md` for the tokens). Each screen calls the real v2 endpoints — no mock data.

**Global note for every prompt:** *"React + TypeScript + Tailwind, same SENTINELX dark console theme and component library as v1 (reuse JustificationPanel, ShapBars, EfmBadge, DataTable, EmptyState, ErrorState). Add new API functions to the existing src/api.ts. Do not fabricate data."*

---

## V2-S1 — Adversarial Lab (W1)
> Attach: v1 `FRONTEND_UI.md`, `02_adversarial_xai/W1_ADVERSARIAL_XAI.md`
```
Build an "Adversarial Lab" page (researcher role). Controls to launch an attack
(choose scaffolding or evasion, pick a target alert/model). Show, side by side:
the ORIGINAL explanation (ShapBars + narrative + EfmBadge) and the ATTACKED
explanation, so the manipulation is visible. Highlight the EFM DROP prominently
(before vs after, with the attack_suspected flag if raised). Add a "Defense"
toggle (DEFENSE_MODE) and re-run to show attack success falling. Include a small
results panel: attack success %, EFM-as-detector AUC, ensemble-vs-single. Wire:
runAdversarial(config), getDefenseReport().
```

## V2-S2 — Agent Trace (W2) — extends Alert detail
> Attach: v1 `FRONTEND_UI.md`, `03_multiagent/W2_MULTIAGENT.md`
```
Extend the Alert detail page with an "Investigation trace" section shown when a
narrative was produced in multi-agent mode. Render the three agent steps in
sequence: Evidence Agent (the evidence bundle it gathered), Reasoning Agent (the
proposed story + cited features), Coordinator (consistency check + final
narrative). Add a toggle to compare the single-LLM narrative vs the multi-agent
narrative for the same alert, showing both EFM scores. Wire: getNarrativeTrace(id),
getNarrative(alertId, mode).
```

## V2-S3 — Recourse panel (W3) — extends Alert/Action detail
> Attach: v1 `FRONTEND_UI.md`, `04_counterfactual/W3_COUNTERFACTUAL.md`
```
Add a "What would change this?" panel to the alert and action detail pages. Show
the counterfactual as a readable list ("Would be BENIGN if Flow Bytes/s < 50000
and SYN Flag Count were absent"), with each proposed change and whether it's
within a realistic range. If the action has a `recourse` block in its
Justification Object, surface it there too ("This BLOCK would not have triggered
if…"). Wire: getRecourse(alertId) and read recourse from the action's
justification.
```

## V2-S4 — Study Console (W4) — extends Explanations Explorer (S7)
> Attach: v1 `FRONTEND_UI.md`, `05_efm_validation/W4_EFM_VALIDATION.md`
```
Extend the Explanations Explorer with a "Faithfulness Study" tab (researcher).
Controls to build a stimulus set (sample alerts, mix in low-faithfulness
narratives) and export a survey pack. A results view showing: a scatter of
human faithfulness rating vs EFM with the Spearman ρ, Fleiss' κ, a sensitivity
heatmap over α/λ/k, and the ANA/PC/EFM ablation AUCs. Plain-language captions
under each ("Higher ρ means EFM tracks human judgment"). Wire:
buildStimuli(config), exportStudy(), getStudyResults().
```

## V2-S5 — RL Policy panel (W5) — extends Actions & Approvals (S6)
> Attach: v1 `FRONTEND_UI.md`, `06_rl_prevention/W5_RL_PREVENTION.md`
```
When an action was chosen by the RL policy (POLICY_SOURCE=rl), extend its
JustificationPanel with an "RL decision" section: the chosen action, a bar
breakdown of the reward components that drove it (containment vs disruption vs
false-block vs latency), and the agent's uncertainty (with a note if uncertainty
forced human approval). Add a compare view: RL vs static policy choice for the
same alert. Wire: read rl_reason + uncertainty from the justification;
getPolicyComparison(alertId).
```

## V2-S6 — Dataset switcher (W6) — extends Experiments (S10)
> Attach: v1 `FRONTEND_UI.md`, `07_cross_dataset/W6_CROSS_DATASET.md`
```
Add a dataset selector (CICIDS2017 / UNSW-NB15 / CIC-IoT / ADFA-LD) to the
Experiments page. All E1–E4 + EFM metric views re-query for the selected
dataset. Add a dedicated "Baseline comparison" card that renders the
SENTINELX-vs-Gaspar-2024 head-to-head table on ADFA-LD (accuracy, precision,
recall, specificity, F1) alongside a note of what SENTINELX adds beyond the
baseline. Wire: getMetrics(exp, dataset), getBaselineComparison().
```

---

## Notes
- Build these into the already-cloned v1 frontend repo, not a new project — reuse the component library and `api.ts`.
- Each screen is opt-in: if you didn't build that workstream's backend, don't build its screen.
- Keep the signature JustificationPanel central — W3 (recourse) and W5 (RL reason) both extend it, reinforcing the product identity.
