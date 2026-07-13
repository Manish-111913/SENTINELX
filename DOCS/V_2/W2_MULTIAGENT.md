# W2 — Multi-Agent Investigation for More Faithful Explanations

> Deepens v1's C2 (single-LLM grounded narrative). Anchored in CORTEX (2025), AI-Augmented SOC survey (2025). The novel angle: measure faithfulness, not just triage accuracy/speed.

---

## 1. Research question
Does decomposing explanation/investigation into **specialized cooperating agents** produce **more faithful** narratives (higher EFM) than v1's single grounded LLM — and at what latency/cost?

Existing multi-agent SOC work (CORTEX etc.) optimizes triage FP-rate and time. **None measure explanation faithfulness.** SENTINELX has EFM, so it can. That comparison is the contribution.

## 2. Agent design (kept minimal and local)
Reuse the pluggable local LLM (Ollama). Three roles, each a constrained prompt over the same grounded evidence:
- **Evidence Agent** — pulls the attribution object (SHAP/LIME), the ATT&CK RAG docs, correlated alerts; produces a structured evidence bundle (no prose).
- **Reasoning Agent** — from the bundle only, proposes the causal story + recommended action; must cite features/techniques (for EFM).
- **Coordinator Agent** — checks the reasoning against the evidence bundle (a cheap consistency pass), resolves contradictions, emits the final narrative + `claimed_features`/`claimed_techniques`.

All three are grounded exactly as in v1 (only provided facts). The Coordinator's consistency check is a lightweight faithfulness pre-filter *before* EFM is computed.

## 3. Why this could raise faithfulness (hypothesis to test, not assume)
- Separation of *gathering* from *reasoning* reduces the single model's tendency to invent causes.
- The Coordinator catches claims not backed by the evidence bundle → fewer hallucinated features → higher ANA → higher EFM.
- Risk: agents compound errors or add latency. **This is why it's an experiment, not a claim.**

## 4. What to build (on top of v1)
- `v2/agents/evidence_agent.py`, `reasoning_agent.py`, `coordinator_agent.py` — all via the v1 `LLMClient` interface.
- `v2/agents/orchestrator.py` — runs the pipeline, records each agent's I/O for the trace view.
- Config flag `EXPLAINER_MODE=single|multiagent` so v1 and v2 explainers are directly swappable → clean A/B.
- New endpoint `/v2/narratives/{id}/trace` returning the per-agent reasoning trace.

## 5. Experiments (E8)
- **E8a Faithfulness:** EFM (and ANA, PC) for `single` vs `multiagent` on the same alerts. Paired test.
- **E8b Hallucination:** rate of claimed-but-unsupported features, single vs multiagent.
- **E8c Cost:** added latency + LLM calls per explanation (ties to E6).
- **E8d Analyst preference (optional, folds into W4 study):** which narrative analysts trust more.

## 6. Metrics
Mean EFM (paired Δ), hallucination rate, latency, #LLM calls. Report whether the faithfulness gain (if any) justifies the cost — an honest cost-benefit, which reviewers respect.

## 7. Limitations
- More agents = more latency and more places to hallucinate; report honestly even if multi-agent loses.
- Local small models may not show the gains large models would — note model size as a variable.

## 8. Why publishable
First measurement (via EFM) of whether multi-agent decomposition improves *explanation faithfulness* in a security setting, with a clean single-vs-multi A/B on identical inputs.
