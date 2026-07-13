# SENTINELX v3 — Advanced AI at Scale

> Production model serving, drift-triggered retraining, and the ambitious research-flavored items (federated learning, GNN) that only make sense with real multi-deployment scale. Be honest: the last two are "someday, if there's a reason," not near-term.

---

## 1. Model serving
- Serve detection models via a model server (BentoML / KServe / Triton) behind the detection service, decoupled from app deploys.
- **Model registry** (MLflow) holds versioned models + metrics; promotion (staging→prod) is a registry action, enabling instant rollback without a code deploy.
- GPU nodes only if you serve large LLMs or heavy DL detectors; XGBoost stays CPU (cheap, fast SHAP).
- Every prediction still records `model_version_id` (v1 contract) — now pointing at a registry version.

## 2. LLM serving at scale (C2 in production)
- Options: keep local (vLLM/Ollama on GPU nodes) for data-residency-sensitive tenants; or route to an API provider per-tenant (cost vs privacy trade-off, configurable).
- Narration is async (Kafka) so LLM latency never blocks detection.
- Cache narratives for recurring identical patterns; budget-cap per tenant (quota from multitenancy).
- EFM-gate still runs on every narrative — at scale it becomes a fleet-wide quality monitor ("what % of narratives are flagged this week?").

## 3. Drift detection → retraining loop
- v1's PSI drift indicator becomes a streaming monitor emitting `model.drift`.
- A retrain job (triggered by drift or schedule) trains on recent labeled data, evaluates against a held-out + the previous model, and — only if it beats the incumbent on agreed metrics — promotes it in the registry.
- **Human gate on promotion** for a security system (don't auto-promote a model that will take blocking actions). Log the decision.
- Shadow mode: run the candidate model alongside prod, compare, before promotion.

## 4. Federated learning (ADVANCED — only with real reason)
- **Motivation:** multiple tenants/sites want a better shared detector without sharing raw traffic (privacy/residency).
- **Approach:** train locally per site; aggregate model updates centrally (FedAvg); never move raw flows. Frameworks: Flower / NVFlare.
- **Reality check:** this is a research project in itself, needs multiple real deployments to be meaningful, and adds significant complexity (secure aggregation, poisoning defenses, non-IID data across sites). **Do not build until you have ≥2 real deployments and a concrete privacy requirement.** Until then it's a future-work bullet, exactly as in the v1 AI doc.
- If pursued, it can also become a *third paper* (federated + explainable IDS is publishable) — but that's v2-style research, tracked separately, not FYP work.

## 5. GNN-based correlation (ADVANCED — optional)
- **Motivation:** v1 correlation is window/rule-based; a graph of hosts/flows/techniques could reveal multi-hop attack campaigns.
- **Approach:** build a security knowledge graph (hosts, flows, alerts, techniques, IOCs); a GNN scores relationships / surfaces campaign-level incidents; feeds richer correlation weight into risk.
- **Reality check:** needs graph infra (Neo4j) + labeled campaign data to evaluate. High effort, unclear payoff until you have scale and campaign-level data. Future work; also potentially publishable on its own.

## 6. RL policy at scale (if v2 W5 shipped)
- Serve the RL policy as its own service; continue learning offline/shadow, promote via the same registry+human-gate discipline as detection models.
- Uncertainty gating (v2) becomes even more important at scale — uncertain actions defer to humans; never let a still-learning policy auto-block in prod.

## 7. Guardrails carried from v1/v2
- Nothing auto-acts without a Justification Object + EFM check.
- Model/policy promotions are human-gated for anything that can take a blocking action.
- Everything versioned + reproducible (registry, seeds, data snapshots).

## 8. Honest priority order
1. Model registry + drift monitor + human-gated retraining — **worth doing** in production.
2. Scaled LLM serving with budget caps — **worth doing** if narration volume is high.
3. Federated learning — **defer** until multi-deployment + privacy requirement exists.
4. GNN correlation — **defer** until scale + campaign data justify it.
