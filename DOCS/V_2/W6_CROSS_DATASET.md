# W6 — Cross-Dataset Generalization

> Deepens v1's evaluation (single dataset, CICIDS2017). Low-risk, high-credibility. Answers the "does it generalize?" reviewer question and gives you the ADFA head-to-head with the base paper.

---

## 1. Research question
Do C1 (explainable prevention), C2 (grounded NL), and C3 (EFM) hold across multiple datasets and against the base paper's exact setup — or are the v1 results dataset-specific?

## 2. Datasets to add
- **UNSW-NB15** — modern network flows, richer attack taxonomy; standard modern benchmark.
- **CIC-IoT-2023** (optional) — IoT flows; ties back to the base paper's IoT framing.
- **ADFA-LD** — reproduce the base paper's exact pipeline (TF-IDF bigrams + chi²→~150 features, binary MLP) for a **direct head-to-head table vs Gaspar 2024**. This is the money comparison.

## 3. Method (mostly reuse — the pipeline is dataset-agnostic by design)
- The v1 `preprocess` is versioned per dataset (`feature_transform_cicids`, `_unsw`, `_adfa`). Train separate model_versions per dataset.
- Everything downstream (SHAP, XPE, narrative, EFM) is dataset-agnostic — it consumes attribution objects, not raw features. So W6 is mostly training + re-running experiments, not new logic.
- Keep the ATT&CK class→technique mapping per dataset (attack classes differ).

## 4. What to build
- `v2/data/loaders/` — one loader+cleaner per dataset (UNSW, CIC-IoT, ADFA).
- Per-dataset training configs and model_versions rows.
- `/experiments/metrics?exp=E1&dataset=unsw` style parameterization (extend v1 endpoints with a `dataset` filter).

## 5. Experiments (E12)
- **E12a Detection generalization:** E1 metrics per dataset (per-class P/R/F1, confusion).
- **E12b XAI/EFM generalization:** E2 (perturbation) and E3 (EFM) per dataset — does EFM behave consistently?
- **E12c XPE generalization:** E4 (justification validity, rollback) per dataset.
- **E12d ADFA head-to-head:** reproduce base paper metrics on ADFA-LD; table SENTINELX vs Gaspar 2024 side by side (accuracy, precision, recall, specificity, F1) + note what SENTINELX adds (prevention, NL, EFM) that the baseline lacks.

## 6. Metrics
Same as v1's E1–E4, reported per dataset; plus cross-dataset variance (do the contributions' benefits hold everywhere?).

## 7. Limitations
- Each dataset has known biases (CICIDS label noise, UNSW distribution, ADFA age) — name them per dataset.
- Class mismatches across datasets mean the ATT&CK mapping is redone per dataset — document it.

## 8. Why it matters
Cheap to do (reuses the pipeline), pre-empts the generalization objection, and the ADFA head-to-head is the cleanest possible demonstration that you *extended* the base paper rather than merely re-ran it.
