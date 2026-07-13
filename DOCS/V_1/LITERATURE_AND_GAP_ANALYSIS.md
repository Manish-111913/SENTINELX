# SENTINELX — Literature Survey & Research Gap Analysis

> Document 1 of the SENTINELX set. Purpose: establish, with evidence, exactly where the research gap is, so the IEEE paper's novelty is defensible against a reviewer who says "this is incremental."

---

## 1. Scope of the survey

We surveyed recent (2020–2026) work across five bands directly relevant to the baseline paper: (A) XAI for IDS, (B) XAI for IPS / automated response, (C) LLM & multi-agent SOC automation, (D) explanation faithfulness/robustness, (E) datasets & evaluation practice. Sources span IEEE, ACM, Springer, Elsevier, MDPI, Frontiers, and arXiv.

---

## 2. State of the art, by band

### A. XAI for Intrusion Detection (the crowded band)
The baseline paper sits here, alongside a very large body of work. Representative:
- **Wang et al. (IEEE Access 2020)** — first SHAP framework for IDS, local + global, NSL-KDD.
- **Barnard et al. (IEEE Netw. Lett. 2022)** — XGBoost + SHAP, then an autoencoder on the explanations to flag unseen attacks.
- **Neupane et al. (IEEE Access 2022)** — X-IDS survey; establishes transparency as a first-class requirement.
- **Sharma et al. (Expert Syst. Appl. 2024)** — DL + LIME/SHAP for IoT IDS.
- **2025 systematic reviews** (Frontiers Comp. Sci. 2025; Frontiers AI 2025; PMC systematic review of 129 studies 2018–2025; MDPI 2025 on 135 studies) — all conclude XAI-on-IDS is now **mature and saturated**; feature attribution with SHAP/LIME is standard practice, not a contribution.

**Consensus in this band:** applying SHAP/LIME to an IDS classifier and showing feature importances is **no longer novel.**

### B. XAI for Intrusion *Prevention* / automated response (the sparse band)
- **Survey on XAI for Cybersecurity (arXiv 2303.12942)** — has a dedicated IPS subsection and states explicitly that XAI *could* explain IPS decisions but that this is **largely unrealized**; work focuses on detection.
- **Frontiers 2026 (XAI for cyber-threat decision-making)** — notes automated-response systems remain opaque; the *action*, not just the *alert*, needs justification.
- No widely-cited work provides a **machine-readable justification object bound to each prevention action, with rollback tied to that justification.**

**Gap B (primary):** the explanation boundary stops at detection. Prevention decisions are unexplained.

### C. LLM & multi-agent SOC automation (the hot, immature band)
- **AI-Augmented SOC survey (MDPI, Nov 2025)** — taxonomy of LLM roles: triage, summarization, report generation; defines assistance levels L1–L2 with human approval.
- **CORTEX (arXiv 2510.00311)** — multi-agent triage cuts false-positive rate 24.9%→14.2%; flags **hallucination and prompt injection** as open problems.
- **AACT (arXiv 2505.09843)**, **autonomous agentic triage (IJSRCSEIT 2026)** — LLM triage works but is evaluated on *outcome* (time, F1), **not on explanation faithfulness.**
- **LLMs in the SOC (arXiv 2508.18947)** — analysts use LLMs as ad-hoc cognitive aids; trust is limited by unverifiable output.

**Gap C:** LLM explanations in security are **not verified for faithfulness** to the underlying model; hallucination is unmeasured.

### D. Explanation faithfulness & robustness (the methodological band)
- **Next-Gen Lightweight XAI review (ScienceDirect 2025)** — explanations are themselves an attack surface (explanation-guided evasion, model inversion); faithfulness and robustness are underdeveloped.
- Base paper's own **perturbation analysis** is a *faithfulness-of-detection* check — but it never checks faithfulness of a *language* explanation, because it has none.

**Gap D:** there is no standard metric linking a numeric attribution to a generated natural-language explanation.

### E. Datasets & evaluation
- Base paper uses a generated ADFA-LD (system calls, binary). Community standard for network IDS demos: **CICIDS2017, UNSW-NB15, CIC-IoT** (labeled flows, multi-class, contains DoS/brute-force/scan).
- 2025 reviews criticize over-reliance on stale KDD-family data and lack of **post-deployment / operational** evaluation (latency, analyst workload).

---

## 3. Comparison table (put a version of this in the paper)

| Work | Detection | Explains detection | Explains *prevention* | NL explanation | Faithfulness metric | Real-time pipeline | Automated response |
|---|---|---|---|---|---|---|---|
| Wang 2020 | ML | SHAP (L+G) | ✗ | ✗ | ✗ | ✗ | ✗ |
| Barnard 2022 | XGBoost | SHAP | ✗ | ✗ | ✗ | ✗ | ✗ |
| Sharma 2024 | DL | LIME+SHAP | ✗ | ✗ | ✗ | ✗ | ✗ |
| **Base: Gaspar 2024** | MLP | LIME+SHAP + perturbation | ✗ | ✗ | perturbation (detection only) | ✗ | ✗ |
| CORTEX 2025 | — | ✗ | ✗ | LLM (multi-agent) | ✗ | partial | triage only |
| MS Security Copilot | XDR | partial | ✗ | LLM | ✗ | ✓ | assist/auto |
| **SENTINELX (this)** | XGBoost+MLP | SHAP+LIME | **✓ (XPE)** | **✓ grounded** | **✓ (EFM)** | **✓** | **✓ w/ rollback+approval** |

The three ✓s in the last row that are ✗ everywhere else are your contributions.

---

## 4. Evidenced research gaps (do NOT invent beyond these)

- **G1 — Prevention is unexplained.** (Band B) → Contribution **C1: Explainable Prevention Engine.**
- **G2 — Attributions aren't analyst-actionable; NL layer is missing or ungrounded.** (Bands A, C) → Contribution **C2: faithfully-grounded NL explanation.**
- **G3 — LLM security explanations aren't verified for faithfulness.** (Bands C, D) → Contribution **C3: Explanation Faithfulness Metric.**
- **G4 (supporting) — Evaluation ignores operational cost.** (Band E) → we report latency + analyst-time, not just accuracy.

---

## 5. Problem statement (paper-ready)

> Machine-learning IDS achieve high accuracy but operate as black boxes; the XAI response (SHAP/LIME feature attribution) explains *detections* yet (i) never extends to the *prevention* actions an IPS takes, (ii) produces low-level attributions that analysts cannot directly act on, and (iii) when a language model is used to narrate those attributions, its output is not verified to be faithful to the model's actual reasoning. SENTINELX addresses all three: it attaches evidence-bound, human-readable justifications to every automated prevention action, grounds a natural-language explanation strictly in the numeric attribution and retrieved threat-intelligence, and introduces a quantitative Explanation Faithfulness Metric to certify that the narrative reflects the model.

---

## 6. Why this is publishable (reviewer-proofing)

- **Not incremental:** the contribution is a *new explanation boundary* (prevention) + a *new metric* (EFM), not a re-application of SHAP.
- **Falsifiable & measured:** every claim has an experiment (see Blueprint §Experiments).
- **Reproducible:** open datasets (CICIDS2017), open models, local runtime.
- **Honest limitations stated** (see Blueprint): single-host demo scale, LLM cost, EFM is a proposed—not yet community-standard—metric.
