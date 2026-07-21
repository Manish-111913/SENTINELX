"""Shared MDP definition for W5 (W5_RL_PREVENTION.md §2) — used by BOTH
`env.py` (training) and `policy_service.py` (inference) so the reward
function and observation encoding are IDENTICAL in both places; the
reward decomposition shown to an analyst is the exact function the agent
was trained against, never a different post-hoc approximation.
"""
from __future__ import annotations

import numpy as np

from app.config import get_settings
from app.services.preprocess import ATTACK_CLASSES

# v1's action space (IPS.md §4), ordered for stable Discrete-action indexing.
ACTION_TYPES_RL = [
    "SUGGEST_ONLY",
    "RATE_LIMIT",
    "LOCK_ACCOUNT",
    "QUARANTINE",
    "BLOCK_IP",
    "ISOLATE_HOST",
    "TERMINATE_SESSION",
]
N_ACTIONS = len(ACTION_TYPES_RL)

# Ordinal "how aggressive/disruptive" rank per action — the backbone of the
# containment-vs-disruption trade-off (W5_RL_PREVENTION.md §2's reward).
ACTION_SEVERITY = {name: rank for rank, name in enumerate(ACTION_TYPES_RL)}
MAX_SEVERITY = max(ACTION_SEVERITY.values())

N_CLASSES = len(ATTACK_CLASSES)
# obs = [class one-hot (N_CLASSES)] + [confidence] + [containment_need, asset_value, correlation] + [last_action one-hot (N_ACTIONS)]
OBS_DIM = N_CLASSES + 1 + 3 + N_ACTIONS

# Training-only default severities (W5's env has no DB dependency — mirrors
# THREAT_INTEL.md §2's real default severities so training-time risk scores
# are realistic without a live ThreatTechnique row).
DEFAULT_SEVERITY_BY_CLASS = {
    "DoS-Hulk": 0.8,
    "DoS-GoldenEye": 0.8,
    "DoS-slowloris": 0.8,
    "FTP-Patator": 0.7,
    "SSH-Patator": 0.7,
    "PortScan": 0.5,
}


class RewardWeights:
    def __init__(self, w_c: float = 1.0, w_d: float = 0.6, w_f: float = 1.0, w_l: float = 0.2):
        self.w_c = w_c
        self.w_d = w_d
        self.w_f = w_f
        self.w_l = w_l

    def as_dict(self) -> dict:
        return {"w_c": self.w_c, "w_d": self.w_d, "w_f": self.w_f, "w_l": self.w_l}


def compute_risk_score(confidence: float, severity: float, correlation: float) -> float:
    """Identical formula to app.services.risk.compute_risk (EXPLAINABLE_AI.md
    §3.1), evaluated without a DB row — asset_value is always 0.0, matching
    risk.py's own documented placeholder."""
    settings = get_settings()
    score = (
        settings.RISK_WEIGHT_CONFIDENCE * confidence
        + settings.RISK_WEIGHT_SEVERITY * severity
        + settings.RISK_WEIGHT_CORRELATION * correlation
    )
    return max(0.0, min(1.0, score))


def decompose_reward(action_type: str, confidence: float, risk_score: float, weights: RewardWeights) -> dict:
    """RLReward (V2_AI_CONTRACTS.md W5): r = w_c*containment - w_d*disruption
    - w_f*false_block_cost - w_l*latency_penalty. Every term is a real,
    documented function of the action taken and the real alert signals —
    never a black-box scalar."""
    severity_frac = ACTION_SEVERITY[action_type] / MAX_SEVERITY

    containment = severity_frac * risk_score
    collateral_disruption = severity_frac
    false_block_cost = (1.0 - confidence) * severity_frac
    latency_penalty = 0.0 if action_type == "SUGGEST_ONLY" else 0.05

    total = (
        weights.w_c * containment
        - weights.w_d * collateral_disruption
        - weights.w_f * false_block_cost
        - weights.w_l * latency_penalty
    )
    return {
        "containment": containment,
        "collateral_disruption": collateral_disruption,
        "false_block_cost": false_block_cost,
        "latency_penalty": latency_penalty,
        "total": total,
    }


def encode_observation(
    predicted_class: str, confidence: float, containment_need: float, asset_value: float, correlation: float, last_action: str
) -> np.ndarray:
    class_one_hot = np.zeros(N_CLASSES, dtype=np.float32)
    if predicted_class in ATTACK_CLASSES:
        class_one_hot[ATTACK_CLASSES.index(predicted_class)] = 1.0

    action_one_hot = np.zeros(N_ACTIONS, dtype=np.float32)
    if last_action in ACTION_TYPES_RL:
        action_one_hot[ACTION_TYPES_RL.index(last_action)] = 1.0

    return np.concatenate(
        [
            class_one_hot,
            np.array([confidence], dtype=np.float32),
            np.array([containment_need, asset_value, correlation], dtype=np.float32),
            action_one_hot,
        ]
    )
