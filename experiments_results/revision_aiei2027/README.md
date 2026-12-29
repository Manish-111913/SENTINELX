# AIEI 2027 camera-ready revision checks (Paper ID 776)

Read-only checks run on 2026-11-17 to answer the reviewers. They reuse the
original publication run (`../publication_run_20260817_182057/`: its SQLite
database and the backed-up real CICIDS2017 artifacts) and write only into this
folder. Nothing in the original run folder or in `BACKEND/app/ml/artifacts/`
is modified.

Run from this folder with the project venv:

```
..\..\BACKEND\.venv\Scripts\python.exe r1_dataset_split_and_leakage.py
..\..\BACKEND\.venv\Scripts\python.exe r2_perturbation_baseline.py
..\..\BACKEND\.venv\Scripts\python.exe r3_gating_scenarios.py
..\..\BACKEND\.venv\Scripts\python.exe r4_figures.py
..\..\BACKEND\.venv\Scripts\python.exe r5_duplicate_aware_detection.py
```

| Script | Answers | Outputs (`outputs/`, `figures/`) |
|---|---|---|
| `r1_dataset_split_and_leakage.py` | R2: train/test ratio, sample data, number of classes. R3: source files, 77-feature schema, duplicates across partitions, Fig. 1 showing all data | `dataset_split_counts.csv`, `dataset_and_leakage.json`, `test_train_overlap_by_class.csv`, `sample_rows_compact.csv`, `sample_rows_all_77_features.csv` |
| `r2_perturbation_baseline.py` | R3 point 2: replacement rule, the confidence-change calculation, and a matched random-feature baseline | `perturbation_baseline_per_alert.csv`, `perturbation_baseline_by_class.csv`, `perturbation_baseline_summary.json` |
| `r3_gating_scenarios.py` | R3 point 3: hold behavior, whether a flagged EFM changes the response, and missing/incomplete justifications (G12-G14) | `gating_scenarios.csv/.json`, plus `*_BEFORE_FIX.*` (see below) |
| `r4_figures.py` | Confusion matrix without embedded title (no longer used in the paper; kept for reference) | `figures/confusion_matrix_xgboost.pdf/.png` |
| `r5_duplicate_aware_detection.py` | Does train/test duplication inflate detection? Original model on unseen test rows, plus retraining on a duplicate-free split | `duplicate_aware_detection.json` |

## Key results

- **Split:** 928,691 / 309,564 / 309,564 (60/20/20, stratified, seed 42), 7 classes, 77 features. `r1` asserts it matches `train.py`.
- **Duplicates:** zero within each day file; 23,803 duplicate rows across files; 84 feature vectors with conflicting labels. 5,792 test rows (1.87%) have an identical feature vector in train: 5,784 BENIGN, 8 DoS-Hulk, 0 for the other five attack classes.
- **Perturbation (53 alerts, 200 random draws each):**
  - SHAP top-10 set to 0 → 100% class change (also 100% when replaced by the background mean).
  - Random 10 non-zero features → 45.5%; random 10 of all 77 → 18.8%; random 10 outside the top-10 → 3.9%.
  - Narrative-cited features (EFM's P) → 81.1%, versus 8.0% for random sets of the same size.
  - Every flip goes to BENIGN, and P(original class) drops by 0.999 on average.
  - The paper's original "confidence change" (0.0041 overall, −0.0017 for SSH) is reproduced exactly. It compares the max-probability of two *different* classes after the flip, so it is not meaningful.
- **Duplicate-aware detection:**
  - Original model on the 303,772 test rows never seen in training: 99.97% accuracy, 99.60% macro F1 (full test set: 99.96% / 99.60%).
  - XGBoost retrained identically on a duplicate-free split (23,971 duplicate and conflicting-label rows removed before splitting; 0 test rows seen in training): 99.97% / 99.51%. Duplication does not inflate the reported scores.
- **Gating (14 scenarios):** see `outputs/gating_scenarios.csv`.
  - Only an autonomous policy with a faithful narrative reaches the simulated enforcer.
  - Flagged, out-of-evidence, and unparseable narratives keep it pending.
  - Medium risk, irreversible actions, and safe mode always defer.
  - G12-G14 damage the justification after creation (emptied / evidence removed / evidence removed during narration). Analyst approval and autonomous release are refused, no rule is written, and an `action_blocked` audit event is logged.

## Bugs found and fixed

### 1. Irreversible action auto-applied (BR-4)

`r3` scenario G10 (an irreversible TERMINATE_SESSION under an autonomous policy,
with a faithful narrative) was auto-**applied** on the original code
(`outputs/gating_scenarios_BEFORE_FIX.csv`). That violates BR-4 ("irreversible
actions always require approval").

- **Fix:** `BACKEND/app/services/xpe.py::reconcile_after_narration` now also requires `rollback.reversible` before releasing a pending autonomous action.
- **Regression test:** `test_irreversible_autonomous_action_is_never_auto_applied_even_with_faithful_efm` in `BACKEND/tests/test_narration_worker.py`. It fails on the old code and passes on the fix.
- **Impact on the publication run:** none. That run had no autonomous policy.

### 2. No justification check at enforcement time (BR-1)

Completeness was only guaranteed when the justification was built. An action whose justification later went missing or was truncated could still be approved and enforced.

- **Fix:** `xpe._require_complete_justification` now runs in `approve`, `autonomous_apply`, and `_apply`. `reconcile_after_narration` never releases or re-routes an action with an incomplete justification. A refused action keeps its status and an `action_blocked` audit event is logged. `InvalidJustificationError` is a `ValueError`, so the API returns HTTP 400.
- **Tests** in `BACKEND/tests/test_xpe.py`:
  - `test_approve_refuses_action_without_complete_justification` (3 cases);
  - `test_reconcile_never_releases_autonomous_action_with_incomplete_justification`;
  - `test_approve_endpoint_returns_400_for_incomplete_justification`.

### 3. Safe mode crashed on an incomplete justification

Enabling safe mode raised `KeyError` if a pending action's justification lacked `policy`. It now tolerates this, and the action still becomes an effect-free suggestion. Test: `test_safe_mode_never_fails_on_pending_action_with_incomplete_justification`.

## Notes

- `r3` stubs the LLM (deterministic faithful / unfaithful / out-of-list / unparseable replies) and replaces RAG retrieval with a direct lookup of the technique row. Everything else is the real pipeline and the real model.
- `BACKEND/app/ml/artifacts/` currently holds the 72-row synthetic test-fixture model (pytest overwrites it). The scripts load the real model from the publication run's `artifacts_backup/` instead.
- The EFM sensitivity sweep in the original run (`03_efm/efm_sensitivity.csv`, from `app/v2/study/analysis.py::_kendall_tau_vs_baseline`) computes Kendall's tau between two argsort permutations with arbitrary tie order. That is not a valid rank correlation, so it was left out of the revised paper.
