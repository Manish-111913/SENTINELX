# SENTINELX — Database Documentation

> Document 5. SQLite locally, PostgreSQL in production. Same schema (SQLAlchemy models). Only the URL changes.

---

## 1. ER overview (text)
```
users ──< audit_logs
users ──< approvals (decided_by)
policies ──< actions (via policy_id)
flows ──< alerts (an alert references the flow that triggered it)
alerts ──< attributions (1:1 top-k explanation)
alerts >──< incidents (many alerts correlate into one incident)  [incident_alerts join]
alerts ──< actions (an alert may spawn 0..n prevention actions)
actions ──1 justification (embedded JSON or 1:1 table)
actions ──< approvals
actions ──< rollbacks
narratives ──1 alerts/actions (the NL explanation + EFM)
firewall_rules  (state of the simulated/real enforcer)
threat_techniques (ATT&CK reference; feeds RAG + severity)
model_versions (which model/scaler/shap produced a result)
```

## 2. Tables

### users
| col | type | notes |
|---|---|---|
| id | uuid pk | |
| email | text unique | |
| password_hash | text | bcrypt/argon2 |
| role | text | viewer/analyst/admin/researcher |
| created_at | ts | |

### model_versions
| id pk | name | kind (xgboost/mlp/scaler/shap) | path | metrics_json | trained_at |
Records exactly what produced each result → reproducibility (NFR-3).

### flows
| id pk | ts | src_ip | dst_ip | src_port | dst_port | protocol | features_json | source (replay/live) |
Raw + preprocessed feature vector stored so explanations are reproducible.

### alerts
| id pk | flow_id fk | ts | predicted_class | confidence | model_version_id fk | threshold | status (new/ack/closed) | severity |
Severity derived from class → ATT&CK technique severity.

### attributions  (1:1 with alert)
| id pk | alert_id fk | method (shap/lime) | top_features_json | base_value | created_at |
`top_features_json` = `[{feature, value, contribution}]`. Drives the explanation chart and EFM.

### incidents
| id pk | ts_start | ts_end | technique | src_ip | risk_score | status |
### incident_alerts
| incident_id fk | alert_id fk |  (join)

### policies
| id pk | name | match_class | min_risk | action_type | autonomy (suggest/approval/autonomous) | reversible | enabled |
Admin-editable. XPE reads these to select actions.

### actions  (prevention)
| id pk | alert_id fk | incident_id fk | policy_id fk | action_type | target | risk_score | status (pending/approved/rejected/applied/rolled_back/suggested) | justification_json | created_at | applied_at |
`justification_json` = the Justification Object (Blueprint schema). Central artifact.

### narratives
| id pk | alert_id fk | action_id fk (nullable) | audience (analyst/exec) | text | claimed_features_json | efm_ana | efm_pc | efm | flagged (bool) | llm_provider | model_name | created_at |
Stores C2 output + C3 scores. `claimed_features_json` is what the LLM said it used → feeds ANA.

### approvals
| id pk | action_id fk | required (bool) | decided_by fk users | decision (approve/reject) | reason | decided_at |

### rollbacks
| id pk | action_id fk | restore_action | executed (bool) | executed_by fk | executed_at | ttl_expires_at |

### firewall_rules  (enforcer state — the "prevention" made visible)
| id pk | rule_type (block_ip/rate_limit/...) | target | active (bool) | created_by_action fk | created_at | removed_at |
For the demo enforcer this *is* the firewall. For prod, the IptablesEnforcer mirrors real rules here for audit.

### threat_techniques  (ATT&CK reference)
| id pk | technique_id (T1498) | name | tactic | severity (0-1) | description | mitigation |
Loaded from a bundled ATT&CK subset JSON. Feeds severity + RAG corpus.

### audit_logs  (append-only)
| id pk | ts | actor_id fk | event_type | entity_type | entity_id | detail_json |
**No UPDATE/DELETE endpoint exists** for this table (BR + NFR-4 immutability).

## 3. Indexes
- alerts(ts), alerts(src? via flow), alerts(predicted_class), alerts(status)
- actions(status), actions(created_at)
- incidents(src_ip, ts_start)
- audit_logs(ts), audit_logs(actor_id)
- firewall_rules(target, active)
- narratives(flagged) — quick "show me untrustworthy explanations" view.

## 4. Retention & partitioning
- Local/demo: keep everything (dataset is small).
- Prod: partition `flows`/`alerts`/`audit_logs` by month; retain flows 30–90d, alerts/incidents 1y, audit_logs per compliance (immutable, long).
- Narratives retained with their alert.

## 5. Migration strategy
- Use Alembic. First migration creates all tables. Seed `threat_techniques`, a default admin user, default policies.
- Switching SQLite→Postgres: change `DATABASE_URL`, run `alembic upgrade head` against Postgres, re-seed. No model code changes.

## 6. Reproducibility hooks
- Every alert stores `model_version_id`; every narrative stores `llm_provider`+`model_name`. You can always answer "which model + which LLM produced this explanation," which reviewers may ask.
