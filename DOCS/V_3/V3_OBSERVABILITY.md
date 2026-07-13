# SENTINELX v3 — Observability & Reliability

> You can't run in production what you can't see. Metrics, logs, traces, SLOs, alerting, and disaster recovery.

---

## 1. The three signals
- **Metrics** (Prometheus + Grafana): per-service RED (Rate, Errors, Duration); pipeline stage timings (reuse v1's E6 instrumentation → now live dashboards); Kafka consumer lag; model inference latency; LLM latency + token cost; **EFM distribution + flagged-rate** (a product-quality signal unique to SENTINELX).
- **Logs** (structured JSON → Loki / ELK / Cloud logging): correlation id per flow→alert→action so one incident is traceable end-to-end; audit logs separate + immutable.
- **Traces** (OpenTelemetry → Tempo/Jaeger): distributed trace across API→detection→explanation→narration for the hot path; find where latency lives.

## 2. Domain dashboards (beyond infra)
- **Detection health:** flows/sec, alert rate, per-class volume, drift (PSI).
- **Prevention health:** actions/sec by type, approval queue depth, rollback rate, autonomous-vs-approval split, safe-mode status.
- **Explanation quality:** mean EFM, flagged-narrative %, LLM cost/latency, hallucination-rate trend. **This is the dashboard that expresses the product's thesis** — explainability you can monitor.
- **Per-tenant** versions of the above (multitenancy).

## 3. SLOs (define + measure)
- Hot-path (ingest→detection→alert) p95 < 500ms.
- Narration backlog drained < N seconds p95.
- API availability target (e.g., 99.9%).
- Enforcement action applied within X seconds of approval.
Error budgets drive whether you ship features or fix reliability.

## 4. Alerting
- Alert on: SLO burn, Kafka lag growth, detection error spikes, drift threshold breach, **fleet-wide EFM drop** (possible model/explanation problem or manipulation), enforcement failures, approval queue backing up, audit-write failures.
- Route by severity (Slack/Teams for warnings, PagerDuty for critical). On-call rotation.

## 5. Reliability & DR
- **Backups:** automated, encrypted, tested restores for Postgres; versioned buckets for artifacts/audit.
- **DR plan:** RPO/RTO targets; multi-AZ by default; multi-region for enterprise tiers. Regularly rehearse restore.
- **Graceful degradation:** if narration/LLM is down, detection+XPE keep working (narratives fall back to the v1 template, flagged) — the security function never depends on the LLM being up. This is a v1 design property paying off in prod.
- **Kill-switch:** platform-wide safe mode reachable even during partial outage.

## 6. Capacity & load testing
- Replay high-rate traffic (the pipeline supports replay via Kafka offsets) to validate autoscaling and SLOs before customer load.
- Track cost per 1k flows / per narration to keep unit economics visible.

## 7. Carried-over
- v1's per-stage timing (E6) and drift indicator are the seeds of production observability — you built the hooks in v1; v3 wires them to real dashboards.
