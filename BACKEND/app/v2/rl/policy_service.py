"""RL policy inference for W5 (W5_RL_PREVENTION.md §4): given a real alert,
returns the chosen action + its reward-component attribution (the SAME
`decompose_reward` function training used, see common.py) + an uncertainty
estimate — high uncertainty defers to human approval, the same
never-silently-trust-an-unsure-signal philosophy as v1's own EFM gate.

Uncertainty = normalized entropy of softmax(Q-values): near 0 when one
action's Q-value clearly dominates (confident), near 1 when the policy can't
meaningfully distinguish between actions (uncertain) — a real, computed
signal from the trained network, not a fabricated confidence score.
"""
from __future__ import annotations

import numpy as np
import torch
from sqlalchemy.orm import Session
from stable_baselines3 import DQN

from app.models import Alert, RLCheckpoint
from app.services import risk
from app.v2.rl.common import ACTION_TYPES_RL, RewardWeights, decompose_reward, encode_observation

UNCERTAINTY_DEFER_THRESHOLD = 0.85


class PolicyServiceError(ValueError):
    pass


def latest_checkpoint(db: Session) -> RLCheckpoint | None:
    return db.query(RLCheckpoint).order_by(RLCheckpoint.created_at.desc()).first()


def _uncertainty_from_q_values(q_values: np.ndarray) -> float:
    q = q_values - np.max(q_values)
    exp_q = np.exp(q)
    probs = exp_q / np.sum(exp_q)
    entropy = -float(np.sum(probs * np.log(probs + 1e-12)))
    max_entropy = float(np.log(len(q_values)))
    return entropy / max_entropy if max_entropy > 0 else 0.0


def decide(
    db: Session,
    alert: Alert,
    checkpoint: RLCheckpoint | None = None,
    last_action: str = "SUGGEST_ONLY",
    correlation_weight: float = 0.0,
) -> dict:
    checkpoint = checkpoint or latest_checkpoint(db)
    if checkpoint is None:
        raise PolicyServiceError("No trained RL policy yet — run train.py / POST /v2/rl/train first")

    model = DQN.load(checkpoint.path)
    weights = RewardWeights(**checkpoint.reward_config_json)

    risk_score = risk.compute_risk(alert, db, correlation_weight=correlation_weight)
    obs = encode_observation(alert.predicted_class, alert.confidence, risk_score, 0.0, correlation_weight, last_action)

    with torch.no_grad():
        q_values = model.policy.q_net(torch.as_tensor(obs).unsqueeze(0).float()).numpy()[0]
    action_idx = int(np.argmax(q_values))
    action_type = ACTION_TYPES_RL[action_idx]
    uncertainty = _uncertainty_from_q_values(q_values)
    deferred_to_human = uncertainty >= UNCERTAINTY_DEFER_THRESHOLD

    reward_attribution = decompose_reward(action_type, alert.confidence, risk_score, weights)

    return {
        "action_type": action_type,
        "reward_attribution": reward_attribution,
        "uncertainty": uncertainty,
        "deferred_to_human": deferred_to_human,
        "checkpoint_version": checkpoint.version,
        "risk_score": risk_score,
    }
