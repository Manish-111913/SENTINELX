# SENTINELX v2 — Research Depth Layer (Overview & Strategy)

> This is the **v2 document set**. v1 gave you a complete, publishable working system (three contributions: C1 Explainable Prevention, C2 grounded NL explanations, C3 the EFM). v2 does **not** re-do any of that. v2 takes each v1 contribution and pushes it to a research depth that turns "a good paper" into "a strong paper" — or into a **second paper**.

---

## 0. Read this first — what v2 is and is NOT

- v2 is **not** the enterprise/production layer (that is v3: Kubernetes, multi-tenant, SIEM, live feeds).
- v2 is **research depth**: harder experiments, adversarial pressure, new AI methods, rigorous evaluation.
- **You do not build all of v2.** It is a menu. Each workstream is 2–6 weeks and several are independently publishable. Pick based on your goal (see §3).

## 1. The v1 → v2 mapping (why each workstream exists)

| v1 contribution | v1 did | v2 deepens it into | Workstream |
|---|---|---|---|
| C1 Explainable Prevention | policy-driven action + justification + rollback | **learned, adaptive** response policy (RL) with an *explainable* reward | W5 |
| C2 grounded NL explanation | single-LLM grounded narrative | **multi-agent** investigation (evidence/reason/coordinate) + faithfulness comparison | W2 |
| C3 EFM (proposed metric) | defined + computed EFM | **validated** EFM (correlates with human judgment) + adversarial stress test | W4 |
| L1 SHAP/LIME attribution | attributions + perturbation | **adversarial robustness** of the explanations (Fooling-LIME/SHAP attacks + ensemble defense) | W1 |
| L1+ counterfactual (v1 stretch) | optional | **first-class counterfactual/contrastive recourse** layer + eval | W3 |
| E1–E6 on CICIDS | one primary dataset | **cross-dataset generalization** (UNSW-NB15, CIC-IoT, ADFA head-to-head) | W6 |

Every workstream is anchored in real 2025 literature (see `01_research/V2_LITERATURE_AND_GAPS.md`).

## 2. The v2 workstreams (the menu)

| # | Workstream | Core question | Publishable alone? | Effort | Doc |
|---|---|---|---|---|---|
| **W1** | Adversarial robustness of explanations | Can an attacker fool SENTINELX's SHAP/LIME into innocuous explanations, and does EFM/ensemble defense catch it? | **Yes** (strong) | high | `02_adversarial_xai/` |
| **W2** | Multi-agent investigation | Does a multi-agent explainer produce *more faithful* narratives than v1's single LLM? | **Yes** | high | `03_multiagent/` |
| **W3** | Counterfactual & contrastive recourse | Can we tell an analyst the *minimal change* that flips a decision, and is it more actionable than SHAP? | as a section, or small paper | medium | `04_counterfactual/` |
| **W4** | EFM validation + human study | Does EFM actually track human faithfulness judgments? | **Yes** (this legitimizes C3) | medium | `05_efm_validation/` |
| **W5** | RL-based adaptive prevention (explainable) | Can a learned response policy beat static policies while staying explainable/auditable? | **Yes** (strong) | high | `06_rl_prevention/` |
| **W6** | Cross-dataset generalization | Does everything hold on UNSW-NB15 / CIC-IoT and against the ADFA baseline? | as a section | medium | `07_cross_dataset/` |

Plus the shared docs:
- `08_integration/V2_INTEGRATION.md` — how these plug into the v1 codebase (what's new, what changes, still pluggable).
- `09_experiments/V2_EXPERIMENTS.md` — the v2 experiment matrix (E7–E14) extending v1's E1–E6.
- `01_research/V2_LITERATURE_AND_GAPS.md` — updated survey + evidenced gaps for v2.
- `01_research/V2_PAPER_BLUEPRINT.md` — how to package v2 as either an upgraded v1 paper or a distinct second paper.
- `10_prompts/PROMPTS_V2_CLAUDECODE.md` — build prompts per workstream.
- `10_prompts/PROMPTS_V2_FRONTEND.md` — the new UI screens v2 needs.

## 3. Which workstreams to pick (honest guidance)

**If your goal is: strengthen the v1 paper before first submission** → add **W3 + W4 + W6** as sections. They're lower-risk, they answer the reviewer questions v1 will get ("is EFM real?", "does it generalize?", "SHAP isn't actionable"), and they don't need new infrastructure. This is the safe, high-value path.

**If your goal is: a genuine second paper** → pick **one** of **W1** (adversarial) or **W5** (RL prevention). Both are strong, self-contained, and hot in 2025. W1 is the more natural sequel because it directly attacks the thing v1 built (the explanation layer) — a compelling narrative: "we built explainable prevention; now we show it can be attacked and hardened."

**If your goal is: a flagship/journal extension** → **W2 (multi-agent) + W1 (adversarial)** together tell the biggest story, but this is the most work. Only attempt if you have a full extra semester.

**Do not attempt all six.** That is the same over-scoping trap the v1 README warned about, one level up.

## 4. The v2 spine (one sentence to keep you honest)

> v1 asked *"can we make prevention explainable and measure the explanation's honesty?"* — v2 asks *"is that explanation robust when attacked, more faithful when reasoned about by multiple agents, actionable as recourse, validated against humans, learnable as a policy, and general across datasets?"*

## 5. Golden rules carried over from v1
- Nothing faked; every number from real computation.
- Never claim an AI capability you haven't evaluated. RL, multi-agent, adversarial defense — each ships **with** its experiment or not at all.
- Local-first still holds. Everything in v2 runs on your laptop (RL training is small-scale; multi-agent uses the same local/pluggable LLM).
