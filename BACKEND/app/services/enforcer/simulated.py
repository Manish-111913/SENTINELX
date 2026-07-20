"""Local demo enforcer: writes to the `firewall_rules` table instead of a real
firewall/iptables. "For the demo enforcer this IS the firewall" (DATABASE.md
§2 firewall_rules)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import Action, FirewallRule

_RULE_TYPE_FOR_ACTION = {
    "BLOCK_IP": "block_ip",
    "RATE_LIMIT": "rate_limit",
    "ISOLATE_HOST": "isolate_host",
    "LOCK_ACCOUNT": "lock_account",
    "QUARANTINE": "quarantine",
    "TERMINATE_SESSION": "terminate_session",
}


class SimulatedEnforcer:
    def apply(self, db: Session, action: Action) -> None:
        rule_type = _RULE_TYPE_FOR_ACTION.get(action.action_type)
        if rule_type is None:  # SUGGEST_ONLY never reaches the enforcer
            return
        db.add(
            FirewallRule(
                rule_type=rule_type,
                target=action.target,
                active=True,
                created_by_action=action.id,
            )
        )
        db.flush()

    def rollback(self, db: Session, action: Action) -> None:
        rule = (
            db.query(FirewallRule)
            .filter(FirewallRule.created_by_action == action.id, FirewallRule.active.is_(True))
            .first()
        )
        if rule is not None:
            rule.active = False
            rule.removed_at = datetime.now(timezone.utc)
        db.flush()
