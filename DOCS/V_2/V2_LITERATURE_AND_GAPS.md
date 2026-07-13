# SENTINELX v2 — Literature Update & Research Gaps

> Extends v1's `LITERATURE_AND_GAP_ANALYSIS.md`. Each v2 workstream is grounded here in real 2020–2026 sources so the follow-up work is defensible.

---

## W1 — Adversarial robustness of explanations
**Foundational:** Slack, Hilgard, Jia, Singh, Lakkaraju, *"Fooling LIME and SHAP: Adversarial Attacks on Post hoc Explanation Methods"* (AAAI/ACM AIES 2020). Shows a **scaffolding attack**: a biased/malicious model can be crafted so that LIME/SHAP produce innocuous explanations that hide the real decision logic — because both rely on input perturbation and can be detected probing them.
**Recent:**
- *SHLIME* (arXiv 2508.11053, 2025) — LIME and SHAP have **complementary** vulnerabilities to out-of-distribution classifiers; an **ensemble of the two** is more robust. Directly usable as our defense.
- *Explanation-Guided Diagnosis of ML Evasion Attacks* (arXiv 2106.15820) — explanations are unstable/robustness-coupled in security tasks; ~1% Shapley variance across runs.
- *Next-Gen Lightweight XAI review* (ScienceDirect 2025, from v1 search) — explicitly names explanation as an **attack surface** (explanation-guided evasion, model inversion) and calls defense underdeveloped.

**Gap V1-adv:** No IDS/IPS work tests whether its *own* explanation layer can be fooled, nor whether a faithfulness metric (our EFM) *detects* the manipulation. SENTINELX is uniquely positioned because it already has EFM and both explainers.

## W2 — Multi-agent investigation for faithful explanation
- *CORTEX* (arXiv 2510.00311, 2025) — multi-agent triage (behavior/evidence/reasoning agents) cuts FP 24.9%→14.2%; flags **hallucination** as open.
- *AI-Augmented SOC survey* (MDPI, Nov 2025) — taxonomy of agent roles; human-approval levels.
- *Autonomous agentic triage* (IJSRCSEIT 2026), *AACT* (arXiv 2505.09843) — agents work but evaluated on outcome, **not explanation faithfulness**.

**Gap V2-agent:** multi-agent SOC papers optimize triage accuracy/time; **none measure whether decomposition improves faithfulness** of the explanation. We can, because we have EFM as the yardstick — that comparison (single-LLM v1 vs multi-agent v2, measured by EFM) is novel.

## W3 — Counterfactual & contrastive recourse
- Wachter, Mittelstadt, Russell, *"Counterfactual Explanations without Opening the Black Box"* (2017) — the recourse framing ("what minimal change flips the outcome").
- Dhurandhar et al., Contrastive Explanations Method (CEM, 2018) — pertinent negatives.
- 2025 XAI-IDS reviews note a shift from **passive feature attribution toward "actionable recourse"** (SCADA/ICS review, from W1 search) — counterfactuals are the recourse form.

**Gap V3-cf:** XAI-IDS overwhelmingly reports attribution (SHAP/LIME) — the base paper included. Actionable counterfactual recourse tied to a *prevention* decision (and to the Justification Object) is rare.

## W4 — EFM validation + rigorous human study
- Base paper's own survey (24 participants) is the only human eval in the lineage; small and detection-only.
- *Survey Perspective: XAI in Threat Intelligence* (arXiv 2503.02065, 2025) — analysts want explanations tailored to expertise; trust is the bottleneck; calls for **standardized faithfulness evaluation**.
- Faithfulness-metric literature (Warnecke et al.; Tan & Tian ICML 2023 on robustness-vs-faithfulness) — metrics exist for attribution, **none binding a generated narrative to attribution + model sensitivity** (that's EFM).

**Gap V4-efm:** EFM is *proposed* in v1. It becomes a *contribution* only once shown to correlate with human faithfulness judgments. This workstream provides that validation — and answers the #1 reviewer question about C3.

## W5 — RL-based adaptive, explainable prevention
- Hammar & Stadler, *"Intrusion Prevention through Optimal Stopping"* / *"Learning Intrusion Prevention Policies"* (CNSM 2021) — the canonical RL-IPS line; treats prevention as a learned stopping policy.
- *ARCS* (MDPI Appl. Sci. 2025) — DRL incident response, 27% faster resolution, 31% higher effectiveness vs rule-based.
- *Evaluation of Autonomous Intrusion Response Agents* (ESORICS 2025) — DRL IRS in adversarial + normal scenarios; disruption-minimizing objective.
- *awesome-rl-for-cybersecurity* (2025) — active field; also lists **"inherently interpretable and uncertainty-aware"** RL for cyber (2024) — the exact gap we target.

**Gap V5-rl:** RL response policies are typically **black boxes** — ironic in a system whose thesis is explainable prevention. The gap: an RL policy whose action choices are **explainable and auditable** (reward decomposition + per-action justification), directly extending C1.

## W6 — Cross-dataset generalization
- 2025 systematic reviews (Frontiers, MDPI, PMC — v1 search) criticize single-dataset / stale-KDD evaluation and lack of generalization evidence.
- Standard modern benchmarks: UNSW-NB15, CIC-IoT-2023, plus ADFA-LD for the direct base-paper comparison.

**Gap V6-gen:** claims from one dataset (CICIDS2017) are weak externally. Reproducing C1/C2/C3 across ≥2 more datasets is expected due diligence and a clean paper section.

---

## Consolidated v2 gap statement (paper-ready)
> Explainable IDS/IPS research has not asked whether its explanation layer survives adversarial manipulation, whether multi-agent reasoning yields *more faithful* (not merely faster) explanations, whether faithfulness metrics track human judgment, whether learned response policies can remain explainable, or whether any of it generalizes across datasets. SENTINELX v2 addresses these directly, using the EFM introduced in v1 as the common measuring stick.
