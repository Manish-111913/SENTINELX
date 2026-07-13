# SENTINELX v3 — Infrastructure

> Kubernetes, HA data stores, IaC, CI/CD, autoscaling. Environment-specific by nature — treat as a reference architecture, adapt to your cloud/budget.

---

## 1. Compute / orchestration
- **Kubernetes** (managed: EKS / GKE / AKS). Namespaces per environment (dev/staging/prod) and optionally per tenant tier.
- **Deployments** for each service (API, detection, explanation, narration, enforcement, workers).
- **HPA** on CPU + custom metrics (Kafka lag for narration workers; flows/sec for detection).
- **Resource requests/limits** per service; detection/LLM get the most; API stays light.
- **Node pools:** a general pool + an optional GPU pool for LLM/RL inference (only if you serve large models).

## 2. Data stores (all managed in prod)
| Store | Purpose | Managed option | HA |
|---|---|---|---|
| PostgreSQL | primary DB (v1 schema) | RDS / Cloud SQL | multi-AZ, read replicas |
| Redis | cache, rate limit, WS pub/sub | ElastiCache / MemoryStore | replication |
| Kafka | async events | MSK / Confluent / PubSub | multi-broker |
| Object storage | model artifacts, exports, backups | S3 / GCS | versioned buckets |
| Vector DB | RAG corpus | Chroma server or pgvector on the Postgres | replicated |
| Model registry | versioned models | MLflow / S3 + metadata | — |

SQLite → Postgres is a connection-string change (v1 used SQLAlchemy); run Alembic against Postgres, re-seed. No code change.

## 3. Infrastructure as Code
- **Terraform** for cloud resources (cluster, DB, Kafka, buckets, IAM, networking).
- **Helm** charts (or Kustomize) for the app services.
- Everything versioned in git; no click-ops. Separate state per environment.

## 4. CI/CD
- **CI:** lint, type-check, unit + golden tests (v1 GT-1..6, v2 GT-W*), build + scan images (Trivy), push to registry on merge to main.
- **CD:** GitOps (Argo CD / Flux) — cluster state = git. Progressive delivery (canary/blue-green) for the API and detection services.
- **Migrations:** run Alembic as a pre-deploy Job; gate deploy on success.
- **Model deploys** are separate from code deploys (model registry promotion), so you can roll a model back without redeploying the app.

## 5. Networking & ingress
- API gateway / ingress (NGINX / cloud LB) with TLS termination, WAF, rate limiting, and SSO enforcement at the edge.
- Internal services not exposed publicly; mTLS between services (service mesh optional: Istio/Linkerd).
- Enforcement service in a locked-down segment with egress only to the specific security devices it controls.

## 6. Autoscaling & capacity
- Detection scales with flows/sec; explanation with alerts/sec; narration workers with Kafka consumer lag.
- Set SLO-driven HPA targets (e.g., keep hot-path p95 < 500ms).
- Load-test with replayed high-rate traffic before claiming a throughput number.

## 7. Cost awareness (be honest in a portfolio)
- Managed Kafka + multi-AZ Postgres + GPU nodes are the big line items. For a demo/pilot, a single managed Postgres + a managed queue + CPU-only nodes running the v1 monolith is dramatically cheaper and adequate. Only adopt the full split when throughput demands it.

## 8. Environments
- **dev:** the v1 docker-compose (laptop) — unchanged.
- **staging:** small cluster, managed stores, synthetic traffic.
- **prod:** full HA, real feeds, real enforcers, on-call.
