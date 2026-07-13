# SENTINELX v2 — Paper Blueprint (Upgrade vs Second Paper)

> How to package v2. Two routes; pick based on §3 of the v2 README.

---

## Route A — Strengthen the v1 paper (add W3 + W4 + W6 as sections)
Keep the v1 paper's title/thesis; add:
- A **counterfactual recourse** subsection to the XAI section (W3) + one experiment.
- An **EFM validation** subsection to Results (W4): correlation with human judgments — this converts C3 from "proposed" to "validated," the single biggest strengthening move.
- A **generalization** subsection (W6): C1/C2/C3 replicated on UNSW-NB15 (+ ADFA head-to-head table vs Gaspar 2024).
Result: the same paper, now reviewer-proof on its three most likely criticisms. Best first move.

## Route B — A distinct second paper (W1 or W5 as the spine)

### Option B1 — Adversarial (W1) — recommended sequel
**Working title:** *"Attacking and Hardening Explainable Prevention: Adversarial Manipulation of SHAP/LIME in an XAI-driven IDS/IPS and a Faithfulness-Based Defense."*
- **Thesis:** the explanation layer that v1 relied on can be fooled; EFM + explainer-ensemble can detect and blunt the attack.
- **Contributions:** (1) apply the Fooling-LIME/SHAP scaffolding attack to a *live IDS/IPS* (not just COMPAS); (2) show it corrupts the Justification Object and the NL narrative; (3) show **EFM drops** under attack → EFM doubles as an attack detector; (4) an ensemble (SHLIME-style) + EFM-gating defense; measure recovery.
- **Why strong:** directly attacks your own v1 system → coherent narrative; hot topic; falsifiable; reuses your infra.

### Option B2 — RL prevention (W5)
**Working title:** *"Explainable Reinforcement Learning for Adaptive Intrusion Prevention with Auditable Response Policies."*
- **Thesis:** a learned response policy beats static policies on disruption-vs-containment trade-off **while remaining explainable** (reward decomposition + per-action justification).
- **Contributions:** (1) RL response policy over the SENTINELX action space; (2) reward that encodes containment − collateral disruption − false-block cost; (3) **explainability of the RL choice** (which reward component drove it) folded into the Justification Object; (4) comparison vs v1 static policies.
- **Why strong:** extends C1 into learning; addresses the "RL is a black box" gap explicitly.

---

## Common section plan (either route)
- **I. Intro** — recap v1 in a paragraph; state the v2 question(s) and contributions.
- **II. Related Work** — from `V2_LITERATURE_AND_GAPS.md` (add the adversarial-XAI or RL-IPS band depending on route).
- **III. Background** — attack model (W1) or MDP formulation (W5); recap EFM.
- **IV. Method** — the chosen workstream(s).
- **V. Setup** — datasets (add UNSW-NB15 if doing W6), models, LLM, hardware (still commodity/local — a feature).
- **VI. Results** — the v2 experiments (E7–E14, see `V2_EXPERIMENTS.md`).
- **VII. Limitations & Threats to Validity.**
- **VIII. Conclusion & Future Work** — point to v3 (enterprise) and unpicked workstreams.

## Venue guidance
- Route A: same venue as v1 (IEEE Access).
- Route B1 (adversarial): security-leaning venue (IEEE CSR, TrustCom, ESORICS workshops) reads well; IEEE Access also fine.
- Route B2 (RL): CNSM, IEEE Access, or a network-security venue.

## Reviewer-proofing (state these)
- Attack realism (W1): note assumptions (attacker access to explanation endpoint) — mirror Slack et al.'s threat model; cite it.
- RL validity (W5): small-scale, simulated environment; report seeds, convergence, variance; do not over-claim real-world optimality.
- Human study (W4): sample size, participant background, IRB/consent if applicable; report inter-rater agreement (Cohen's/Fleiss' κ).
- Generalization (W6): dataset biases named per dataset.
