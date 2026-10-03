# SENTILEX Publication Run -- Final Results

## Dataset

- Dataset: CICIDS2017 (RAW_INSCOPE subset, real data, not synthetic)
- Files: Benign-Monday-no-metadata.parquet, Bruteforce-Tuesday-no-metadata.parquet, DoS-Wednesday-no-metadata.parquet, Portscan-Friday-no-metadata.parquet
- Raw rows: 1,553,058
- Retained rows: 1,547,819
- Dropped rows: 5,239 (out-of-scope labels: ['DoS Slowhttptest', 'Heartbleed'])
- Classes: ['BENIGN', 'DoS-GoldenEye', 'DoS-Hulk', 'DoS-slowloris', 'FTP-Patator', 'PortScan', 'SSH-Patator']
- Split: 60/20/20 stratified, seed=42 (train.py, unmodified)

## Detection

| Model | Accuracy | Macro F1 | Weighted F1 | Macro ROC-AUC | Weighted ROC-AUC |
|---|---:|---:|---:|---:|---:|
| XGBoost | 0.9996 | 0.9960 | 0.9996 | 1.0000 | 1.0000 |
| Keras MLP | 0.9948 | 0.9745 | 0.9948 | 0.9997 | 0.9998 |

Test set size: 309564

## Explanation (E2 perturbation)

| Class | n | Flip rate | Avg confidence drop |
|---|---:|---:|---:|
| DoS-GoldenEye | 9 | 1.0000 | 0.00408 |
| DoS-Hulk | 9 | 1.0000 | 0.00002 |
| DoS-slowloris | 10 | 1.0000 | 0.00889 |
| FTP-Patator | 8 | 1.0000 | 0.00934 |
| PortScan | 9 | 1.0000 | 0.00338 |
| SSH-Patator | 8 | 1.0000 | -0.00175 |

## EFM

Overall (n=53): mean=0.6783, median=0.7000, std=0.2851, min=0.1500, max=1.0000, flagged=18.9%

| Class | Samples | Mean EFM | Median EFM | Std | Flagged % |
|---|---:|---:|---:|---:|---:|
| DoS-GoldenEye | 9 | 0.6944 | 0.6500 | 0.1210 | 0.0 |
| DoS-Hulk | 9 | 0.7500 | 0.7500 | 0.1061 | 0.0 |
| DoS-slowloris | 10 | 0.6750 | 0.7000 | 0.3111 | 20.0 |
| FTP-Patator | 8 | 0.3750 | 0.2000 | 0.3713 | 75.0 |
| PortScan | 9 | 0.6833 | 0.7000 | 0.3307 | 22.2 |
| SSH-Patator | 8 | 0.8812 | 1.0000 | 0.1668 | 0.0 |

## Justification (E4)

- Valid justification rate: 1.0000 (53/53 actions)
- Rollback attempts: 0; rollback success rate: NOT AVAILABLE (0 rollbacks attempted)

**Note:** this measures software correctness of the justification-gated prevention mechanism (BR-1 invariant). Enforcement is simulated (writes a `firewall_rules` DB row) -- this is NOT a real-world firewall effectiveness measurement.

## Adversarial (E7, W1)

| Metric | Value |
|---|---:|
| n (attack runs aggregated) | 4 |
| Attack success rate (no defense) | 1.0000 |
| Attack success rate (with defense) | 0.0000 |
| Avg EFM drop | 0.5250 |
| EFM ROC-AUC (attack detectability) | 1.0000 |

Sample size: 2 alerts (reduced from an initial plan of 5, after measuring real per-call LLM latency -- see EXPERIMENT_README.md)

## Multi-agent (E8, W2)

| Metric | Single Agent | Multi-Agent | Difference |
|---|---:|---:|---:|
| EFM | 0.6800 | 0.3200 | -0.3600 |
| Hallucination rate | 0.0000 | 0.0000 | 0.0000 |
| Latency (s) | 110.8 | 304.1 | 193.3 |

n=5 real, paired alerts (single- and multi-agent narratives generated fresh for the same alert in the same call, per app/v2/agents/service.py::compute_e8_metrics).

## W4 (EFM validation) -- computational parts only

**HUMAN STUDY NOT CONDUCTED -- no participants recruited, no ethics/IRB approval sought as part of this automated run, per explicit instruction. spearman_rho/fleiss_kappa below are null because zero real study_responses exist -- this is the honest, correct value, not a bug.**

Computational ablation AUC (planted vs. faithful stimuli, no human data):

- ANA only: 0.9000
- PC only: 0.7000
- Full EFM: 0.9200

n_stimuli=10, n_responses=0 (0 real human responses -- Spearman rho / Fleiss kappa are null, correctly so)

## RL (W5) -- EXPLORATORY, not a main result

Status: EXPLORATORY / FUTURE WORK -- NOT a main publication result

- Seed 0: first-10-episode mean reward=-2.6003, last-10-episode mean reward=0.0765, improved=True
- Seed 1: first-10-episode mean reward=-3.0420, last-10-episode mean reward=-0.0167, improved=True
- Seed 2: first-10-episode mean reward=-3.1843, last-10-episode mean reward=0.0497, improved=True

3/3 seeds showed improvement -- not a claim of convergence or optimality.

## Latency (E6)

| Stage | Count | Mean (ms) | p50 (ms) | p95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|
| detect | 62 | 20.9 | 2.1 | 3.1 | 1164.4 |
| explain | 53 | 29.9 | 30.0 | 37.5 | 43.0 |
| correlate | 53 | 3.2 | 3.1 | 4.6 | 5.0 |
| risk_xpe | 53 | 12.3 | 12.1 | 15.3 | 20.0 |
| narrate_efm | 53 | 50305.6 | 50181.8 | 64715.0 | 68124.5 |

**Note:** `narrate_efm` includes real, synchronous Ollama (CPU) LLM inference time -- not representative of a GPU-accelerated or cloud-API deployment.
