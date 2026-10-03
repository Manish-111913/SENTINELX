# Scientific Validity Audit — `publication_run_20260817_182057`

Every result produced by this run, classified honestly. **This is not a paper and makes no novelty claim.**

## Classification key

- **Publication-ready** — real data, adequate methodology and sample size for the specific claim it supports.
- **Preliminary** — real result, but sample size and/or methodology limits what can be claimed from it.
- **Software validation only** — confirms the implementation behaves as designed; not evidence about the world.
- **Not available** — could not be produced in this run.

---

## Detection (E1)

**Publication-ready**, with caveats. Real CICIDS2017 (1,547,819 rows), real 60/20/20 stratified split (seed=42), n_test=309,564 — a large, statistically solid test set. XGBoost: accuracy 0.9996, macro F1 0.9960, weighted F1 0.9996, macro/weighted ROC-AUC ≈1.0000. Keras MLP: accuracy 0.9948, macro F1 0.9745.

**Caveats to disclose:**
- Class imbalance is severe (BENIGN = 87.1% of retained data; PortScan = 0.13%). Near-perfect weighted metrics are expected under this imbalance and should not be read alone — the **macro** metrics (which weight all 7 classes equally) are the more informative number here, and even those are high (XGBoost macro F1 = 0.996), which is a genuinely strong result but should be reported alongside per-class numbers (`01_detection/detection_metrics.csv`), not just the aggregate.
- No external baseline exists (see Baselines section below) — this is an internal XGBoost-vs-MLP comparison only, not a comparison against another published IDS.
- Hyperparameters (XGBoost `n_estimators=300, max_depth=8`; MLP architecture) are the implementation's fixed defaults, not tuned for this dataset — reported as such, not as an optimized result.

## Explanation / perturbation (E2)

**Preliminary.** 100% flip rate across all 6 attack classes (n=8–10 per class, real) when the top-10 SHAP features are removed — a striking, genuine finding (the model's decisions are highly concentrated on a small feature set), but n=8–10 per class is small. Should be reported as "on this sample" rather than a general claim, and ideally re-run on the full 53-alert (or larger) pool before treating the 100%-flip-rate as a stable number.

## EFM (E3)

**Preliminary.** Real, n=53 narrated alerts, all held-out-test-only, zero train/test leakage. Mean EFM 0.678, median 0.70, substantial spread (std 0.285, range 0.15–1.0) and clear per-class variation (FTP-Patator mean 0.375 vs. SSH-Patator mean 0.881) — a genuine, interesting, reportable pattern. **Zero hallucination rate across all 53 real narratives** (the model never claimed a feature outside the supplied evidence) is a strong, clean finding for the "grounded narrative" claim specifically.

**Caveats:**
- n=53 is real but modest for a class-by-class breakdown (some classes have only 8–10 samples) — adequate to describe the observed distribution, not to claim it's the population EFM distribution for SENTILEX in general.
- α=0.5, λ=0.5, k=10 are the implementation's hardcoded defaults (verified: not read from any config, not overridden by this run) — the reported EFM values are specific to these parameter choices, not "the" EFM under any tuning.
- This is one replay session, one point in time, one LLM (`llama3.1:8b`, one specific quantization). Do not generalize to "LLMs" or "narrative generation" broadly.

## Justification/prevention integrity (E4)

**Software validation only.** 100% valid-justification rate (53/53) confirms the XPE pipeline's BR-1 invariant holds in practice, which is a real and useful correctness check — but it is evidence about the *software's internal consistency*, not about real-world prevention effectiveness. **Enforcement is simulated** (writes a `firewall_rules` database row; no real network/firewall was touched) — this must never be characterized as a measurement of real intrusion-prevention effectiveness. 0 rollbacks were attempted in this run (none of the 53 actions met rollback conditions), so rollback correctness is untested here (`NOT AVAILABLE`).

## Pipeline latency (E6)

**Software validation / descriptive only**, not a performance benchmark. Real, measured in-process timings: detect ≈21ms avg, explain (SHAP) ≈30ms avg, correlate ≈3ms, risk+XPE ≈12ms, narrate+EFM ≈50,306ms avg (p95 64,715ms). The non-LLM stages are genuinely fast and real. The `narrate_efm` number is **specific to this exact hardware** (CPU-only, 8-core laptop, Ollama, `llama3.1:8b` Q4_K_M, 15GB RAM, likely under some memory pressure) — it says nothing about latency on GPU-accelerated infrastructure or a cloud LLM API, and must be reported with that scope explicitly stated, not as "SENTILEX's latency."

## Adversarial / W1 (E7)

**Preliminary — small sample, real result.** n=2 alerts (8 attack runs, 4 successfully aggregated into the E7 metric per `compute_e7_metrics`'s own filtering). Attack success rate 100% without defense, 0% with defense enabled, EFM AUC=1.0 (perfect separation in this tiny sample). This is a real, genuine, and honestly striking result — but **n=4 is far too small to claim a general attack-success-rate or defense-effectiveness number.** A perfect 1.0 AUC on 4 points is exactly the kind of result that is trivially achievable by chance at this sample size and must not be reported as "SENTILEX's defense catches 100% of attacks" — it should be reported as "in this n=2/n=4 pilot, the defense caught every attack; a larger-sample run is needed to establish a real success rate." The full sampling infrastructure to run this at n=20 (API cap) or beyond (via direct function call, per the earlier execution reference) exists and works — it was not run at that scale in this session due to measured real per-call LLM cost (~40+ min for n=2 alone).

## Multi-agent / W2 (E8)

**Preliminary — small sample, real result, and a genuinely surprising direction.** n=5 real, paired alerts. Multi-agent EFM (0.32) was substantially *lower* than single-agent EFM (0.68) in this sample — the opposite of what the W2 design hypothesis (multi-agent reasoning improves faithfulness) anticipated. This is a real measurement, not an error, and should be reported honestly as such — a negative or contrary preliminary result is still a valid, useful finding, and this project's own docs explicitly frame W2 as "an experiment, not a claim" for exactly this reason. **Do not discard or explain away this result** without further investigation (e.g., reading the actual multi-agent narratives/traces to understand why — the per-alert trace CSV from this run is unfortunately empty due to the token-expiry incident noted in `REPRODUCIBILITY.md`, so a follow-up run should capture traces to explain this result before it's written up). Multi-agent latency (304s/alert, 3 LLM calls) vs. single-agent (111s/alert, 1 call) is a real, expected, and larger-than-3x-proportional cost (per-call latency itself seems to vary, not just call count) — worth noting as-is.

## W4 EFM validation — computational parts (E10-adjacent)

**Preliminary (computational), human validation NOT conducted.** Real ablation AUC on n=10 stimuli (5 planted via W1's real scaffolding attack, 5 faithful reusing real existing narratives): full EFM (AUC=0.92) outperforms ANA-only (0.90) and PC-only (0.70) at separating planted from faithful narratives — a genuine, encouraging, but very small-n (10) result. **`HUMAN STUDY NOT CONDUCTED`** — zero participants, zero responses, Spearman ρ and Fleiss' κ are correctly `null`. No claim about EFM tracking *human* judgment of faithfulness can be made from this run. The infrastructure (blind export, Likert collection, correlation/kappa analysis) is real and tested to work end-to-end computationally, but running it against actual human raters requires separate ethics/IRB approval this run explicitly did not seek, per instruction.

## RL / W5

**Exploratory / future work — not a main-paper result**, consistent with the prior audit's own maturity assessment. Real training (3 seeds × 4000 timesteps, the implementation's own defaults, unmodified). All 3 seeds show improvement in mean episode reward from the first 10 to the last 10 episodes — a genuine sign the DQN is learning something, but this is a toy-scale, synthetic-environment training run (not grounded in this run's own real replayed alert distribution), with hand-set reward weights and no claim of convergence. The policy is advisory-only in SENTINELX (never auto-enforced), so there is no real-world outcome data behind this number either way.

## Baselines

**Not available.** No external published-system comparison was run. The Gaspar 2024 ADFA-LD baseline comparison remains structurally empty (no ADFA-LD data, no reference file present in the repository — unchanged from the prior audit's finding). The only comparison performed is internal (XGBoost vs. Keras MLP, same data/split — see Detection above), which is real but is not an "external baseline" in the normal research sense.

## Cross-dataset generalization (W6)

**Not available.** UNSW-NB15 / CIC-IoT-2023 / ADFA-LD raw data are not present in this repository (confirmed absent, unchanged from the prior audit). No cross-dataset run was attempted or is possible without first obtaining that data.

---

## Explicit risk flags

- **Data leakage risk:** actively mitigated, not present. The replay/EFM/adversarial/multi-agent/W4 pools were built exclusively from the reconstructed held-out test split (index-verified against `train.py`'s own split), not from training data. This was a deliberate design choice in this run's Phase 5 script, verified by an assertion (`n_test` match) that passed.
- **Class imbalance:** real and severe in the source data (87% BENIGN) — correctly reflected in the detection metrics' macro-vs-weighted gap; the downstream replay/EFM/adversarial pools were deliberately stratified (not proportional) to avoid drowning small classes, which means those pools' class balance is **not representative of real-world traffic** and results should not be read as prevalence-weighted.
- **Synthetic-data contamination:** none. Confirmed at every phase — the synthetic 120-row fixture never entered any reported result; the pre-existing synthetic-fixture-trained artifacts were identified, backed up, and replaced before any experiment ran.
- **Small sample size:** the single biggest limitation across E7 (n=2/4), E8 (n=5), W4 (n=10 stimuli, 0 human responses) — all driven by real, measured LLM inference cost on CPU-only hardware (50–300+ seconds/call), not by convenience or neglect. Explicitly flagged per-section above.
- **Missing baseline / missing external validation:** no external system comparison; no human validation of EFM. Both are real, acknowledged gaps, not silently omitted.
- **Simulated enforcement:** every "prevention action" in this run wrote a database row, never touched a real network device. Any framing of E4/E7's results as "SENTILEX prevents attacks" in the real-world sense would misrepresent what was actually measured.
- **LLM evaluation limitations:** single provider (Ollama), single model (`llama3.1:8b`, one quantization), single hardware configuration, one session. EFM/hallucination/latency numbers are specific to this configuration and should not be generalized to "LLMs" or even to other Llama-family deployments without saying so.

## Results that must NOT be claimed as-is in a research paper

1. "SENTILEX's defense catches 100% of adversarial attacks" (n=4 aggregated runs — state the sample size every time this number is mentioned).
2. "SENTILEX reduces false positives via multi-agent reasoning" (this run found the *opposite* direction at n=5 — report the actual (negative) finding, don't cite a hoped-for direction).
3. Any claim that EFM is validated against human judgment (no human data was collected in this run).
4. Any claim of detection superiority over another published IDS system (no external baseline was run).
5. Any claim about real-world prevention/enforcement effectiveness (enforcement is simulated).
6. Any claim of RL policy quality, optimality, or production-readiness (exploratory, toy-scale, synthetic environment).
7. Any latency number presented without the CPU-only/Ollama/single-machine caveat attached.
8. Cross-dataset generalization claims of any kind (not attempted — no data available).
