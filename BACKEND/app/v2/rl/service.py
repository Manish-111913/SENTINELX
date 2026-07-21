"""Orchestrates the W5 RL decision: runs policy_service.decide, applies v1's
safe-mode override (IPS.md §8 — the same invariant the static pipeline
honors, GT-W5c), persists rl_reason/uncertainty/policy.source into the
alert's latest Action's Justification Object, and computes the static-policy
comparison for the same alert (W5_RL_PREVENTION.md §5's "Add a compare view").

Deliberately advisory, not auto-enforcing: this module never applies an
action via the enforcer — RL decisions are surfaced for comparison/audit
only. That's a stronger safety property than GT-W5b technically requires
(deferred actions are never enforced), reached simply by never enforcing
ANY RL action automatically in the first place.
"""
from __future__ import annotations

import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import Action, Alert, RLCheckpoint
from app.services import risk, xpe
from app.v2.rl import policy_service, train as train_module
from app.v2.rl.common import RewardWeights


class RLServiceError(ValueError):
    pass


def _load_alert(db: Session, alert_id: str) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise RLServiceError(f"Alert not found: {alert_id}")
    return alert


def train_and_persist(
    db: Session,
    seeds: list[int] | None = None,
    total_timesteps: int | None = None,
    weights: RewardWeights | None = None,
) -> RLCheckpoint:
    result = train_module.train(
        seeds=seeds,
        total_timesteps=total_timesteps or train_module.DEFAULT_TOTAL_TIMESTEPS,
        weights=weights,
    )
    checkpoint = RLCheckpoint(
        version=f"dqn-{uuid.uuid4().hex[:8]}",
        path=result["checkpoint_path"],
        reward_config_json=result["reward_config"],
        metrics_json={
            "seeds": result["seeds"],
            "total_timesteps": result["total_timesteps"],
            "episode_reward_curves": result["episode_reward_curves"],
        },
    )
    db.add(checkpoint)
    db.commit()
    db.refresh(checkpoint)
    return checkpoint


def get_policy_comparison(db: Session, alert_id: str) -> dict:
    alert = _load_alert(db, alert_id)

    # Static (v1) choice for the SAME alert — reuses xpe's real, unmodified
    # policy-matching logic verbatim, never a re-derivation.
    risk_score = risk.compute_risk(alert, db)
    band = risk.risk_band(risk_score)
    static_policy = xpe.select_policy(alert, risk_score, db)
    static_action_type = xpe._resolve_action_type(static_policy, forced_action_type=None)

    rl_decision = policy_service.decide(db, alert)

    safe_mode_active = xpe.is_safe_mode(db)
    rl_action_effective = "SUGGEST_ONLY" if safe_mode_active else rl_decision["action_type"]
    safe_mode_overrode_rl = safe_mode_active and rl_decision["action_type"] != "SUGGEST_ONLY"

    result = {
        "alert_id": alert_id,
        "risk_score": risk_score,
        "risk_band": band,
        "static_action_type": static_action_type,
        "rl_action_type": rl_action_effective,
        "rl_reason": rl_decision["reward_attribution"],
        "uncertainty": rl_decision["uncertainty"],
        "deferred_to_human": rl_decision["deferred_to_human"],
        "safe_mode_overrode_rl": safe_mode_overrode_rl,
        "checkpoint_version": rl_decision["checkpoint_version"],
    }

    action = db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()
    if action is not None:
        justification = dict(action.justification_json)
        justification["rl_reason"] = rl_decision["reward_attribution"]
        justification["uncertainty"] = rl_decision["uncertainty"]
        justification["policy"] = {**justification["policy"], "source": "rl"}
        action.justification_json = justification
        db.commit()

    return result
