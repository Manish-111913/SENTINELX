# W4 — EFM Validation & Rigorous Human Study

> Deepens v1's C3 (EFM was *proposed*). This turns EFM into a *validated* metric — the single highest-value move for the paper's credibility. Anchored in the base paper's own survey (extended), and arXiv 2503.02065 (call for standardized faithfulness evaluation).

---

## 1. Research question
Does EFM actually measure what it claims — i.e., does a higher EFM correspond to explanations humans judge as more faithful/trustworthy? And how do its parameters (α, λ, k) behave?

Without this, a reviewer says *"EFM is an arbitrary number you invented."* With this, EFM is a contribution.

## 2. Two validation tracks

### 2.1 Human validation (the core)
Extend the base paper's survey design (they used 24 participants; aim for ≥25, mixed expertise).
- **Stimuli:** a set of alerts, each with its SHAP attribution + generated narrative + an EFM score (hidden from participants).
- **Include planted low-faithfulness narratives** (generated with grounding deliberately relaxed, or from W1 attacks) so there's variance to detect.
- **Task:** participants rate each narrative's faithfulness ("does the explanation reflect the highlighted evidence?") and trust, on a Likert scale, without seeing EFM.
- **Analysis:** correlate human faithfulness ratings with EFM (Spearman/Pearson). Report inter-rater agreement (Fleiss' κ). **Hypothesis:** EFM correlates positively and significantly with human judgment.

### 2.2 Automated sensitivity analysis
- Sweep α (ANA vs PC weight), λ (hallucination penalty), k (top-features). Show EFM's ranking of explanations is stable across reasonable ranges → not cherry-picked.
- Ablations: ANA-only vs PC-only vs full EFM — show both terms contribute (e.g., PC catches "plausible but hollow" that ANA misses).

## 3. What to build
- `v2/study/stimulus_builder.py` — sample alerts, generate a mix of high/low-faithfulness narratives (some via W1 attacks), export a survey pack (anonymized).
- `v2/study/analysis.py` — correlation, κ, sensitivity sweeps, ablation.
- A lightweight survey form (Google Forms is fine; or a v2 UI screen) — the Explanations Explorer (S7) already visualizes ANA/PC and can host the study internally.
- `/v2/study/export`, `/v2/study/analyze` endpoints.

## 4. Experiments (E10)
- **E10a Human–EFM correlation:** Spearman ρ between mean human faithfulness rating and EFM; significance; κ.
- **E10b Sensitivity:** EFM ranking stability across α/λ/k.
- **E10c Ablation:** ANA-only vs PC-only vs EFM at separating faithful/unfaithful (planted) narratives — AUC.

## 5. Metrics
ρ (human vs EFM), Fleiss' κ, ranking-stability (Kendall's τ across parameter settings), separation AUC.

## 6. Ethics / rigor
- Consent + anonymization; IRB if your institution requires it for human subjects.
- Report participant demographics/expertise (like the base paper did).
- Pre-register the hypothesis if possible (strengthens the claim).

## 7. Limitations
- Faithfulness is partly subjective; κ quantifies that.
- Small-sample study — report CIs, don't overclaim.
- EFM validated *for this system/data*; generalization to other setups is future work.

## 8. Why publishable / why it matters most
It's the difference between "we propose a metric" and "we propose and **validate** a metric." Reviewers of C3 will ask for exactly this; delivering it pre-empts the main objection to the v1 paper. Do this even if you do nothing else in v2.
