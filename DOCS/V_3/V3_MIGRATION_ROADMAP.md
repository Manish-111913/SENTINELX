# SENTINELX v3 — Migration Roadmap (v1 → production)

> The practical, staged path. Do these in order; each stage delivers value and de-risks the next. Stop whenever the deployment's needs are met — you rarely need all of it. Cost/effort flagged so you can decide.

---

## Guiding rule
**Adopt v3 pieces only when a real need appears.** A pilot/single-customer deployment runs the v1 monolith on managed data stores with one real enforcer + observability. The full microservice/Kafka/federated build is for scale you must actually have. Premature v3 is wasted money and complexity.

---

## Stage 0 — Baseline (you already have this)
v1 monolith, docker-compose, SQLite, Ollama, simulated enforcer. Good for demo/FYP.
✅ Done when v1 experiments pass.

## Stage 1 — "Real but small" (lowest effort, highest early value)
Goal: run for a real (single) org without rewriting.
- Swap SQLite → **managed PostgreSQL** (connection string only).
- Swap in-process queue → **managed queue/Redis** (env only).
- Add **one real enforcer** connector in **dry-run**, then approval-required.
- Add **basic observability** (metrics + structured logs + a couple of dashboards).
- Deploy the monolith as a container on a small managed host/cluster.
- Secrets → a secrets manager.
Effort: low–medium. Cost: low. **This alone is a credible pilot.**
✅ Done when it runs 24/7 for real traffic with monitoring and reversible real actions.

## Stage 2 — "Hardened single-tenant"
- SSO (OIDC/SAML) + MFA.
- Live flow capture (collector → the existing FlowSource interface).
- Live TAXII/STIX threat feeds + CVE enrichment.
- Audit log → WORM storage + hash-chaining.
- Backups + tested restore; DR basics; TLS everywhere.
- Alerting + on-call.
Effort: medium. Cost: low–medium.
✅ Done when it meets a basic SOC2-style operational bar.

## Stage 3 — "Multi-tenant SaaS"
- Add `org_id` everywhere + Postgres RLS; org-scoped RBAC + org_owner/platform_admin.
- Per-tenant config, quotas, feature flags, LLM budget caps.
- SCIM provisioning; data residency options; tenant offboarding/deletion.
- Public API + webhooks.
Effort: medium–high. Cost: medium.
✅ Done when a second org can be onboarded in isolation, self-serve.

## Stage 4 — "Scale-out"
- Split hot modules into services (detection, explanation, narration, enforcement) per `V3_ARCHITECTURE.md`.
- **Kafka** streaming pipeline; consumer-group autoscaling; HPA.
- Model registry + drift monitor + human-gated retraining; scaled LLM serving.
- Progressive delivery (canary/blue-green); GitOps.
- Full observability (traces, SLOs, error budgets), multi-region DR for enterprise tiers.
Effort: high. Cost: high. **Only when throughput/HA demands it.**
✅ Done when it meets defined SLOs under production load.

## Stage 5 — "Advanced (optional, mostly research-flavored)"
- Federated learning (needs ≥2 deployments + privacy requirement).
- GNN knowledge-graph correlation (needs scale + campaign data).
- RL prevention in production (if v2 W5 shipped; shadow + human-gated promotion).
Effort: very high. Cost: high. **Defer until there's a concrete reason; each could be its own project/paper.**

---

## Decision checklist (before starting any stage)
- Is there a real user/tenant/throughput need for this stage, or is it aspiration? (If aspiration → stop.)
- Does it change any research behavior (Justification Object, EFM, XPE)? (It must not.)
- Can it be done by swapping an interface implementation rather than editing core logic? (Prefer yes.)
- What's the ongoing cost and who operates it? (No orphaned infra.)

## What to tell people (portfolio/interview framing)
"SENTINELX is a research system (published) with a documented production roadmap. The core was built behind pluggable interfaces so productionization is staged config/connector work, not a rewrite. I've implemented through Stage N and specified the rest." — honest, and it shows senior-level judgment about *not* over-building.

## Cross-reference
- Architecture of the scaled system: `01_architecture/V3_ARCHITECTURE.md`
- Each stage's detail lives in the matching v3 doc (infra, multitenancy, integrations, data pipeline, advanced AI, security, observability).
- The interface-swap property that makes all this possible was established in v1 `03_architecture/SYSTEM_ARCHITECTURE.md §4`.
