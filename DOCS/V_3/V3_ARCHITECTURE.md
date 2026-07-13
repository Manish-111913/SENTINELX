# SENTINELX v3 — Production Architecture

> How the v1 modular monolith becomes a cloud-native, horizontally-scalable system — by splitting hot modules and swapping interface implementations, not by rewriting logic.

---

## 1. Service decomposition (what splits out, and why)
Split only modules that (a) scale independently or (b) have different resource profiles. Everything else stays in the API service.

| Service | From v1 module | Why separate | Scale driver |
|---|---|---|---|
| **API / BFF** | routers, auth, xpe, correlation | stateless, user-facing | request volume |
| **Detection service** | detection.py + preprocess | CPU/GPU heavy; scales with flow rate | flows/sec |
| **Explanation service** | explain.py (SHAP/LIME) | CPU-bursty per alert | alerts/sec |
| **LLM/Narration service** | narrate.py + llm client + RAG | latency-heavy, GPU-optional, async | narration backlog |
| **Enforcement service** | enforcer connectors | touches real network devices; isolate blast radius | actions/sec |
| **RL policy service** (if v2 W5) | rl policy_service | model inference | decisions/sec |
| **Workers** | narration worker, retrain jobs | background | queue depth |

The **Justification Object, EFM, risk scoring, and the pipeline orchestration stay in the API service** — they're light and central. Detection/explanation/narration become internal services the API calls (gRPC or internal REST).

## 2. Communication
- **Synchronous hot path** (must be <500ms): API → Detection → Explanation, in-cluster gRPC/REST.
- **Asynchronous** (narration, EFM, retraining): via **Kafka** topics. API publishes `alert.created`; narration service consumes, produces `narrative.ready`; API pushes to frontend over WebSocket.
- **Event topics:** `flow.ingested`, `alert.created`, `action.pending`, `action.applied`, `narrative.ready`, `model.drift`, `retrain.requested`.

```
                       ┌──────────── Ingress / API Gateway ────────────┐
                       │           (TLS, WAF, rate limit, SSO)          │
                       └───────────────────┬───────────────────────────┘
                                           │
                    ┌──────────────────────▼─────────────────────────┐
                    │              API / BFF (stateless, N replicas)   │
                    │  auth · RBAC · pipeline orchestration · XPE ·    │
                    │  risk · EFM · Justification Object · WS push      │
                    └───┬───────────┬───────────┬───────────┬──────────┘
              gRPC │           gRPC │      Kafka │      gRPC │
          ┌─────────▼──┐   ┌────────▼───┐  ┌─────▼──────┐  ┌─▼───────────┐
          │ Detection  │   │ Explanation│  │ Narration/ │  │ Enforcement │
          │ (autoscale)│   │  (SHAP/LIME│  │ LLM + RAG  │  │  connectors │
          └─────────┬──┘   └────────────┘  │ (workers)  │  └─────────────┘
        model store │                       └─────┬──────┘
          ┌─────────▼──────────────────────────────▼───────────────────┐
          │ Data plane: HA PostgreSQL · Redis · Kafka · Object store ·   │
          │ Vector DB (Chroma server / pgvector) · Model registry        │
          └──────────────────────────────────────────────────────────────┘
```

## 3. Deployment topology
- **Kubernetes** (managed: EKS/GKE/AKS) or Nomad. Each service = a Deployment + Service; HPA (horizontal pod autoscaler) on detection/explanation/narration.
- **Stateful backends** as managed services (RDS/Cloud SQL for Postgres, MSK/Confluent for Kafka, ElastiCache/MemoryStore for Redis, S3/GCS for objects).
- **Frontend** as static assets on a CDN; API behind the gateway.
- **Enforcement service** in a restricted network segment with least-privilege credentials to firewalls/EDR — isolated so a compromise can't pivot.

## 4. Statelessness & sessions
- API is stateless (JWT); no server session store beyond Redis for revocation/rate limits.
- WebSocket fan-out at scale: use a Redis/Kafka-backed pub/sub so any API replica can push to any connected client.

## 5. What stays identical to v1 (the guarantee)
- The analysis pipeline order.
- The Justification Object schema and the "no action without justification" rule.
- EFM computation and the EFM-gate (BR-2).
- Safe mode, approval workflow, rollback semantics.
- RBAC model (extended for orgs in `V3_MULTITENANCY.md`, not replaced).

If a v3 change would alter any of the above, it's wrong — v3 scales the system, it doesn't change its behavior or its research claims.

## 6. Trade-offs to document (for a portfolio/architecture review)
- Monolith→services adds network latency + operational complexity; justified only above a flow/alert throughput threshold. Below it, run the v1 monolith with managed data stores (cheaper, simpler).
- gRPC vs internal REST: gRPC for the hot path (perf), REST elsewhere (simplicity).
- Kafka adds durability + replay but is heavy; for smaller deployments a managed queue (SQS/PubSub) suffices.
