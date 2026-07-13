# SENTINELX — IPS / Explainable Prevention Engine Documentation

> Document 9. The prevention half — home of contribution C1.

---

## 1. Why a separate, explainable prevention layer
Detection says "attack." Prevention decides *what to do* and, crucially, *justifies it*. In existing systems this decision is opaque. SENTINELX makes it the most transparent part of the system: every action is an auditable Justification Object with a natural-language narrative and a faithfulness score.

## 2. Decision engine flow
```
Alert(+attribution, +incident, +risk) →
  match policies(class, risk_band) →
  select action_type + autonomy + reversible →
  build JustificationObject(trigger, evidence, policy, risk, rollback) →
  gate: safe_mode? → suggest
        EFM<τ or ambiguous risk? → approval_required (BR-2)
        else use policy.autonomy →
  execute | queue-for-approval | present-as-suggestion
```

## 3. Risk analysis (transparent by design)
`risk = w1·confidence + w2·technique_severity + w3·asset_value + w4·correlation_weight`, weights admin-visible. Risk bands: Low (<0.3) / Medium / High / Critical (≥0.85). The band + class select the policy.

## 4. Supported actions (v1)
| action_type | effect (demo enforcer) | reversible | inverse |
|---|---|---|---|
| BLOCK_IP | add firewall_rules row (block) | yes | UNBLOCK_IP |
| RATE_LIMIT | add rate-limit rule | yes | REMOVE_RATE_LIMIT |
| ISOLATE_HOST | mark host isolated | yes | REJOIN_HOST |
| LOCK_ACCOUNT | flag account locked | yes | UNLOCK_ACCOUNT |
| TERMINATE_SESSION | end session record | no (approval-forced) | — |
| QUARANTINE | move to quarantine list | yes | RELEASE |
| SUGGEST_ONLY | no effect, recommendation only | n/a | — |

The **demo enforcer** writes to the `firewall_rules` table so the "prevention" is visible and testable without touching the OS. The **IptablesEnforcer**/**CloudEnforcer** (prod) apply real rules and mirror them to the same table for audit. Same interface.

## 5. Justification Object lifecycle
1. Built at decision time (before any effect).
2. Enriched async with narrative + EFM.
3. On approve/reject → approval record + audit.
4. On apply → firewall_rules row + `applied_at` + audit.
5. On rollback → inverse executed + rollback record + audit.

## 6. Approval workflow
- `approval_required` actions create an `approvals` row (required=true, decided_by=null).
- Analyst dashboard shows pending approvals with full justification + narrative + EFM badge.
- Approve → execute; Reject → log reason, no effect. Both audited.

## 7. Rollback mechanism
- Every reversible action stores its inverse + TTL.
- Manual rollback anytime (analyst/admin).
- Auto-rollback on TTL expiry for time-boxed actions (e.g., temporary block).
- Rollback correctness is measured in E4 (does the inverse fully restore state?).

## 8. Safe mode
Global admin switch. When ON: all actions become `SUGGEST_ONLY` regardless of policy. Used for cautious deployment and as an experimental condition (autonomous vs safe).

## 9. Adaptive prevention (honest scoping)
- v1: policies are admin-defined and static-but-tunable. Risk weighting adapts action selection.
- "Dynamic IPS policy learning" (RL-tuned policies) is **future work** — only claim it if you implement and evaluate it. Naming it as future work is fine and expected.

## 10. Evaluation (E4)
- % of actions with a complete, valid Justification Object (target 100%).
- Rollback success rate (state fully restored).
- Autonomous-action precision vs approval-gated (do we act wrongly when autonomous?).
- Effect of the EFM gate: how many risky auto-actions it correctly downgraded to approval.
