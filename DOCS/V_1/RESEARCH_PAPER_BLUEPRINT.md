# SENTINELX — IEEE Research Paper Blueprint

> Document 2. This is the skeleton you will fill with real numbers after running the system. Every section maps to something the platform produces.

---

## Target venue
IEEE Access (open, fast, matches the baseline — the reviewers there know this exact topic) or a security conference (e.g., IEEE CSR, TrustCom). IEEE Access is the safest first target because it published the baseline.

## Title (candidates)
1. *SENTINELX: From Explaining Detections to Explaining Preventions — Faithfully-Grounded Natural-Language Explanations for Intrusion Detection and Prevention*
2. *Explainable Prevention: Evidence-Bound Justification and a Faithfulness Metric for AI-Driven IDS/IPS*

## Abstract structure (150–250 words)
Context (black-box IDS) → problem (explanation stops at detection, attributions not actionable, LLM narratives unverified) → what we do (C1 XPE, C2 grounded NL, C3 EFM) → how (CICIDS2017 + MLP baseline, SHAP/LIME, RAG over MITRE ATT&CK, local LLM) → results (fill: detection F1, EFM score, analyst-time reduction, rollback correctness) → significance.

---

## Section plan

### I. Introduction
- Motivation: alert fatigue, black-box distrust, the *action* being unexplained.
- Contributions bulleted as C1/C2/C3 + operational evaluation.
- Position explicitly against Gaspar 2024: "we extend the explanation boundary from detection to prevention."

### II. Related Work
Reuse the comparison table from `LITERATURE_AND_GAP_ANALYSIS.md`. Four subsections: XAI-IDS, XAI-IPS (thin), LLM-SOC, faithfulness/robustness.

### III. Background
- LIME (local surrogate) and SHAP (Shapley additive) — cite the same primary sources as the baseline (Ribeiro 2016, Lundberg 2017) so continuity is clear.
- MITRE ATT&CK, Sigma, IOC basics (1 paragraph).
- RAG in one paragraph (retrieval-grounded generation to bound the LLM).

### IV. Proposed System (SENTINELX)
- **IV-A Detection layer:** feature pipeline (CICIDS2017 flows), XGBoost (primary) + MLP (baseline-equivalent).
- **IV-B Explanation layer:** SHAP TreeExplainer / KernelExplainer + LIME; produces the *attribution object*.
- **IV-C Explainable Prevention Engine (C1):** risk scoring → action selection → **Justification Object** (see schema below) → action → rollback binding. This is your figure-of-merit diagram.
- **IV-D Grounded NL explanation (C2):** attribution object + retrieved ATT&CK context → constrained LLM prompt → narrative. Show the grounding constraint explicitly.
- **IV-E Faithfulness metric (C3):** definition of EFM (below).

### V. Experimental Setup
- Datasets: CICIDS2017 (primary), ADFA-LD (secondary, for direct baseline comparison).
- Models, hyperparameters, hardware (a laptop — state it; it's a feature: "runs on commodity hardware").
- LLM: local Ollama model name + size; API fallback noted.

### VI. Results & Discussion
Six experiments below.

### VII. Limitations
- Demo-scale, single host; LLM latency/cost; EFM is proposed not standardized; CICIDS2017 known biases.

### VIII. Conclusion & Future Work
- Multi-agent extension, federated training, adversarial-robust explanations, larger deployment.

---

## The Justification Object (central artifact — put its schema in the paper)

```json
{
  "action_id": "act_7f3",
  "alert_id": "alr_221",
  "action_type": "BLOCK_IP",
  "target": "10.0.0.5",
  "risk_score": 0.87,
  "trigger": {
    "detection_model": "xgboost_v3",
    "predicted_class": "DoS-Hulk",
    "confidence": 0.94
  },
  "evidence": {
    "top_features": [
      {"feature": "Flow Bytes/s", "shap": 0.31, "value": 918273},
      {"feature": "Fwd Packet Length Std", "shap": 0.22, "value": 412}
    ],
    "attack_technique": "T1498 Network Denial of Service",
    "iocs": ["10.0.0.5"]
  },
  "policy": {"rule_id": "pol_dos_high", "autonomy": "approval_required"},
  "narrative": "Blocked 10.0.0.5 because flow byte-rate and forward packet-length variance...",
  "faithfulness": {"efm": 0.91, "flagged": false},
  "rollback": {"reversible": true, "restore_action": "UNBLOCK_IP", "ttl_seconds": 3600},
  "human": {"required": true, "decided_by": null, "decided_at": null}
}
```
Every prevention action in the system produces exactly this. **This object is the paper's core artifact and the platform's core data structure.**

---

## Explanation Faithfulness Metric (EFM) — C3, the novel metric

Goal: measure how well the **generated narrative** reflects the **numeric attribution**. Two components:

1. **Attribution–Narrative Agreement (ANA).** Extract the features/techniques the narrative *claims* are important (via constrained JSON output from the LLM: it must list the feature names it used). Compare to the true top-k SHAP features.
   - `ANA = |claimed ∩ true_topk| / |true_topk|` (a recall over the real drivers), penalized by any *claimed feature not in the attribution set* (hallucinated causes):
   - `ANA_penalized = ANA − λ · (hallucinated_claims / total_claims)`
2. **Perturbation Consistency (PC).** Remove/zero the top-k SHAP features (reuse the base paper's perturbation idea). Re-run detection. If prediction flips, the narrative that cited those features was faithful → high PC; if prediction is unchanged, the cited features weren't actually load-bearing → low PC.
   - `PC = fraction of narratives whose cited features, when perturbed, change the prediction`

`EFM = α·ANA_penalized + (1−α)·PC`, with α≈0.5 (report sensitivity to α).

**Why this is a real contribution:** it operationalizes "the explanation is honest" as a number, ties directly to the base paper's perturbation method, and is model-agnostic. Flag any action with `EFM < threshold` for human review.

---

## Six experiments (this is your Results section)

| Exp | Question | Setup | Metric | Baseline compare |
|---|---|---|---|---|
| **E1 Detection** | Does detection work? | XGBoost + MLP on CICIDS2017 (and ADFA-LD) | Acc, Precision, Recall, F1, per-class | vs base paper's MLP scores (ADFA) |
| **E2 XAI fidelity** | Are SHAP/LIME attributions faithful (detection)? | Perturbation analysis (base paper method) | % prediction change on top-k removal | reproduce base paper's Tables 2–5 |
| **E3 EFM** | Are NL narratives faithful? | Generate narratives, compute EFM | ANA, PC, EFM distribution | none exists — this is new |
| **E4 XPE correctness** | Are prevention actions justified & reversible? | Inject attacks, trigger actions | % actions with valid Justification Object; rollback success rate | none exists — new |
| **E5 Operational** | Does it reduce analyst effort? | Small user study (like base paper's survey, 15–25 participants) OR time-to-decision measurement | time-to-triage, self-reported trust | extends base paper's survey to prevention |
| **E6 Latency** | Is it real-time-viable? | End-to-end timing per stage | ms per flow: detect / explain / narrate / act | base paper only noted SHAP cost |

**Minimum viable paper** = E1 + E2 + E3 + E4. E5/E6 make it strong.

---

## Datasets — exact instructions
- **CICIDS2017**: download from the Canadian Institute for Cybersecurity (registration/redirect required). Use the labeled CSV flow files (GeneratedLabelledFlows). Attacks used: DoS Hulk/GoldenEye/slowloris, FTP/SSH-Patator (brute force), PortScan. Balance classes (SMOTE or class weights — document which).
- **ADFA-LD (secondary)**: for the direct baseline comparison, follow the base paper preprocessing (TF-IDF bigrams + chi-squared → ~150 features, MLP binary). Only needed if you want the head-to-head table.

---

## Threats to validity (write this — reviewers love it)
- **Construct:** EFM is a proposed metric; we justify it and report sensitivity, but it is not yet community-validated.
- **Internal:** CICIDS2017 label/flow biases; we mitigate with per-class reporting.
- **External:** single-host demo scale; production behavior projected, not measured.
- **LLM variance:** we fix temperature=0 and report EFM across N runs.
