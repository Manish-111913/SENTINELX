# SENTINELX v3 — Production Data Pipeline

> From CSV replay on a laptop to a durable, high-throughput streaming pipeline. Same logical stages as v1; different transport and scale.

---

## 1. Streaming ingestion
- Flow collectors (Zeek/NetFlow/IPFIX/CICFlowMeter-style) → **Kafka `flow.ingested`**.
- Detection service consumes `flow.ingested`, runs preprocess+detect, emits `alert.created` for attacks.
- Backpressure handled by Kafka; scale detection consumers by partition/lag.
- Ordering per source via partition key = source IP (keeps correlation coherent).

## 2. Pipeline as event flow
```
flow.ingested → [Detection] → alert.created
alert.created → [Explanation] attaches attribution → [API] correlate+risk+XPE
             → action.pending | action.applied | action.suggested
alert.created → [Narration worker] → narrative.ready (+EFM)
model.drift → retrain.requested → [Retrain job] → model.promoted
```
Every stage is an independent consumer group → independent scaling + replay (reprocess history by resetting offsets — invaluable for experiments and incident review).

## 3. Exactly-once / idempotency
- Use idempotency keys (flow id, alert id) so replays/redeliveries don't double-create alerts or double-apply actions.
- Enforcement is the sensitive one: an action carries a unique `action_id`; the enforcer must be idempotent (applying the same block twice = no-op).

## 4. Storage tiers & retention (partitioned)
| Data | Hot (Postgres) | Warm | Cold (object store) | Retention |
|---|---|---|---|---|
| flows | recent (hours–days) | — | archived parquet | 30–90d |
| alerts/incidents | recent | monthly partitions | archived | 1y+ |
| actions + justifications | full | — | archived | long (audit) |
| narratives + EFM | with alert | — | archived | with alert |
| audit_logs | recent | monthly partitions | WORM bucket | per compliance (years) |
- Partition big tables by month; drop/archive old partitions on schedule.
- Audit logs to a **write-once (WORM)** bucket for tamper evidence.

## 5. Real enforcement path (safety-critical)
- Actions still require a valid Justification Object; EFM-gate + approval still apply.
- Connectors run in the isolated enforcement service with scoped creds.
- **Staged rollout:** dry-run → approval-required autonomy → limited autonomous (reversible only) → broader. Never ship full autonomy on day one in production.
- Auto-rollback on TTL still applies; add a global kill-switch (safe mode at platform scale) reachable even if the API degrades.

## 6. Data quality at scale
- Schema validation on ingest (reject malformed flows, meter the reject rate).
- The CICIDS-style cleaning (whitespace columns, inf/NaN) becomes a streaming transform with monitoring on null/inf rates (a spike often signals a collector problem, not an attack).

## 7. Backfill & reprocessing
- Because the pipeline is event-sourced through Kafka, you can reprocess historical flows through an improved model or a new explanation method by replaying offsets — great for evaluating a model upgrade against past traffic before promoting it.

## 8. Unchanged from v1
- Stage semantics, the Justification Object, EFM, risk, XPE gates. v3 changes *transport and durability*, not *what the pipeline decides*.
