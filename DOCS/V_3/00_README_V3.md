# SENTINELX v3 — Production / Enterprise Layer (Overview)

> Read this before anything else in v3. v3 is **engineering, not research.** Nothing here goes in your IEEE paper or is required for your FYP. It is the roadmap for turning the v1/v2 research system into a deployable enterprise product — useful as a portfolio artifact and as a real build-later plan, but **do not spend FYP time here** unless the degree is already done and you're taking this to production.

---

## 0. The honest scope statement

| | v1 | v2 | v3 |
|---|---|---|---|
| Purpose | working system + paper | research depth + 2nd paper | production hardening |
| Runs on | laptop | laptop | cluster / cloud |
| Publication value | high (the novelty) | high | **none** |
| FYP-required | yes | optional strengthening | **no** |
| Effort | weeks | weeks | months (with real infra + cost) |

If you are still doing your FYP: bookmark v3, build v1 (+ maybe one v2 workstream), and stop. Come back to v3 only if SENTINELX becomes a product.

## 1. What v3 actually adds (all engineering)
1. **Cloud-native architecture** — service split, containers, orchestration, autoscaling.
2. **Infrastructure** — Kubernetes/managed services, HA PostgreSQL, Redis, object storage, IaC.
3. **Multi-tenancy** — org isolation, SSO, org-scoped RBAC, per-tenant config/limits.
4. **Enterprise integrations** — SIEM/SOAR, live flow capture, TAXII/STIX feeds, ticketing, notifications.
5. **Production data pipeline** — streaming ingestion (Kafka), real enforcers (firewall/EDR/cloud), retention/partitioning.
6. **Advanced AI at scale** — model serving, GPU inference, drift-triggered retraining, federated learning, GNN correlation.
7. **Security & compliance** — secrets management, encryption, audit immutability at scale, SOC2/GDPR posture.
8. **Observability & reliability** — metrics/logs/traces, SLOs, alerting, DR/backup.

## 2. The core principle that makes v3 possible without a rewrite
v1 was deliberately built as a **modular monolith with pluggable interfaces** (LLM, Enforcer, DB, Queue all swap by env var). v3 is mostly:
- **swapping implementations** behind those interfaces (SimulatedEnforcer → real firewall connector; in-process queue → Kafka; SQLite → HA Postgres; Ollama → served model), and
- **splitting hot modules** (detection, LLM, RL) into their own deployable services.

Business logic — the pipeline, the Justification Object, EFM, XPE — **does not change.** That is the payoff of the v1 design discipline. v3 wraps and scales it; it does not rebuild it.

## 3. v3 document set
| Folder | Doc | Covers |
|---|---|---|
| `01_architecture/` | `V3_ARCHITECTURE.md` | service decomposition, communication, deployment topology |
| `02_infrastructure/` | `V3_INFRASTRUCTURE.md` | Kubernetes, HA data stores, IaC, CI/CD, autoscaling |
| `03_multitenancy/` | `V3_MULTITENANCY.md` | org isolation, SSO, org-scoped RBAC, quotas |
| `04_integrations/` | `V3_INTEGRATIONS.md` | SIEM/SOAR, TAXII/STIX, ticketing, notifications |
| `05_data_pipeline/` | `V3_DATA_PIPELINE.md` | Kafka streaming, live capture, real enforcers, retention |
| `06_advanced_ai/` | `V3_ADVANCED_AI.md` | model serving, drift retraining, federated learning, GNN |
| `07_security_compliance/` | `V3_SECURITY_COMPLIANCE.md` | secrets, encryption, audit, SOC2/GDPR, threat model |
| `08_observability/` | `V3_OBSERVABILITY.md` | metrics/logs/traces, SLOs, alerting, DR |
| `09_migration/` | `V3_MIGRATION_ROADMAP.md` | staged path v1 → v3, cost, what's worth doing |

## 4. What to do if you DO go to production
Follow `09_migration/V3_MIGRATION_ROADMAP.md` — it stages the work so you get value early (managed Postgres + real enforcer + observability first) and defer the expensive/optional pieces (federated learning, GNN) until there's a real reason. Do not attempt all of v3 at once; that's the same over-scoping trap, at enterprise scale.

## 5. What NOT to expect from v3
- No build-prompts to "paste and get a production system." Production is environment-specific (your cloud, your security policies, your budget); a generic prompt would be misleading. v3 docs are architecture + decisions + migration, which is what's genuinely reusable.
- No claim that any of this strengthens the paper. It doesn't. Keep research and production mentally separate.
