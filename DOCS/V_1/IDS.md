# SENTINELX — IDS Documentation

> Document 8. The detection half of the platform.

---

## 1. Detection pipeline (concrete)
```
flow → preprocess(feature_transform_v1) → XGBoost.predict
     → (class, confidence, proba)
     → if class≠BENIGN and confidence≥threshold[class]: raise Alert
     → SHAP.explain → attribution
     → persist(Alert + attribution + model_version)
     → correlation.update(Alert)
     → emit event
```

## 2. Data sources / ingestion modes
- **Replay mode (demo/experiments):** read CICIDS2017 CSV rows at a configurable rate → simulates a live feed. Deterministic, reproducible, perfect for the paper and demo. This is the default.
- **Simulated live mode:** a generator that mixes benign + injected attack flows for a live demo.
- **Real capture (future/prod):** a flow exporter (e.g., CICFlowMeter-style) feeds the same interface. The pipeline doesn't care about the source — it takes flow dicts.

Keep the ingestion behind an `FlowSource` interface: `ReplaySource | GeneratorSource | LiveSource`.

## 3. Detection models
XGBoost (primary) + MLP (baseline). See AI_MODELS. Both score every flow; XGBoost drives the platform, MLP is logged for E1 comparison.

## 4. Alert engine
- Per-class thresholds (admin-tunable) to control FP/FN trade-off explicitly.
- Alert severity = technique_severity(class) bucketed to Low/Medium/High/Critical (matches your abstract's severity levels — this is where "Attack Severity Prediction" from your abstract lives, now grounded in ATT&CK severity, not a separate guess).
- Deduplication: identical (src, class) within a short window increments a counter instead of spamming.

## 5. Correlation engine
- Group alerts into **Incidents** by (src_ip, technique, time-window).
- Correlation weight feeds the risk score (a burst of scan alerts from one host → higher risk than one isolated alert).
- Keep it rule-based and transparent in v1 (windowed grouping). Graph-based correlation is future work.

## 6. Detection metrics (E1)
Report on CICIDS2017 test set, per class and macro: Accuracy, Precision, Recall (Sensitivity), Specificity, F1 — the same metrics the base paper used (so tables are directly comparable). Include the confusion matrix (base paper Fig. 9 analog).

## 7. False-positive handling
- Analyst can mark an alert false-positive → logged as feedback (E5 signal).
- Repeated FP on a benign pattern can be added to an allowlist (transparent, admin-approved) — not silent model change.

## 8. Historical analysis & reporting
- Time-range queries over alerts/incidents; export CSV/PDF.
- "Attack timeline" view data = alerts ordered by ts with technique + severity.

## 9. What the IDS deliberately does NOT do
- It does not take actions. Detection and prevention are separated so the *prevention* explanation (C1) is a clean, isolated contribution. The IDS raises alerts; the IPS/XPE decides responses.
