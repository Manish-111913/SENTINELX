"""Gymnasium env for W5 (W5_RL_PREVENTION.md §3/§5): each episode is a
sequence of synthetic-but-principled alert states (predicted_class from the
real 7-class scope, confidence and correlation sampled from realistic
distributions, risk computed via the SAME formula as app.services.risk).
`step(action)` returns the exact decomposed reward `policy_service.py` will
show an analyst at inference time — training and explanation share one
reward function by construction (see common.py's docstring). Each step also
genuinely applies the chosen action via v1's real
`app.services.enforcer.simulated.SimulatedEnforcer` (never a re-derivation of
what "applying an action" means) against a private in-memory database created
fresh per env instance — training never touches the real `firewall_rules`
table, and always uses the simulated backend regardless of this deployment's
own ENFORCER=simulated|iptables|cloud setting (training must never fire a
real enforcement backend thousands of times).

Honesty note (W5_RL_PREVENTION.md §8): this is a simulated environment, not
real network traffic — the doc explicitly permits this ("must run on your
laptop"), but the resulting policy's claims are bounded by this: convergence
on THIS synthetic MDP, not proven real-world optimality.
"""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import gymnasium as gym
import numpy as np
from gymnasium import spaces
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.services.enforcer.simulated import SimulatedEnforcer
from app.services.preprocess import ATTACK_CLASSES
from app.v2.rl.common import (
    ACTION_TYPES_RL,
    DEFAULT_SEVERITY_BY_CLASS,
    N_ACTIONS,
    OBS_DIM,
    RewardWeights,
    compute_risk_score,
    decompose_reward,
    encode_observation,
)

DEFAULT_EPISODE_LENGTH = 20


class PreventionPolicyEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, weights: RewardWeights | None = None, episode_length: int = DEFAULT_EPISODE_LENGTH, seed: int | None = None):
        super().__init__()
        self.weights = weights or RewardWeights()
        self.episode_length = episode_length
        self.action_space = spaces.Discrete(N_ACTIONS)
        self.observation_space = spaces.Box(low=0.0, high=1.0, shape=(OBS_DIM,), dtype=np.float32)
        self._rng = np.random.default_rng(seed)
        self._step_count = 0
        self._last_action = "SUGGEST_ONLY"
        self._state: dict | None = None

        # Private, ephemeral — same schema as production (Base.metadata) but
        # its own in-memory engine, so thousands of training steps never
        # write a single row to the real database.
        self._enforcer = SimulatedEnforcer()
        self._enforcer_engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=self._enforcer_engine)
        self._enforcer_db = sessionmaker(bind=self._enforcer_engine)()

    def close(self) -> None:
        self._enforcer_db.close()
        self._enforcer_engine.dispose()

    def _sample_state(self) -> dict:
        predicted_class = self._rng.choice(ATTACK_CLASSES)
        # Beta(4,2): skewed toward high confidence but with real spread, so
        # low-confidence (potential false-positive) states still occur often
        # enough for the agent to learn the false_block_cost trade-off.
        confidence = float(self._rng.beta(4, 2))
        severity = DEFAULT_SEVERITY_BY_CLASS.get(predicted_class, 0.5)
        correlation = float(self._rng.uniform(0.0, 1.0))
        risk_score = compute_risk_score(confidence, severity, correlation)
        return {
            "predicted_class": predicted_class,
            "confidence": confidence,
            "containment_need": risk_score,
            "asset_value": 0.0,
            "correlation": correlation,
        }

    def _obs(self) -> np.ndarray:
        s = self._state
        return encode_observation(
            s["predicted_class"], s["confidence"], s["containment_need"], s["asset_value"], s["correlation"], self._last_action
        )

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        super().reset(seed=seed)
        if seed is not None:
            self._rng = np.random.default_rng(seed)
        self._step_count = 0
        self._last_action = "SUGGEST_ONLY"
        self._state = self._sample_state()
        return self._obs(), {}

    def step(self, action: int):
        action_type = ACTION_TYPES_RL[action]
        s = self._state
        reward_components = decompose_reward(action_type, s["confidence"], s["containment_need"], self.weights)

        # Real reuse of v1's enforcement code (W5_RL_PREVENTION.md §3: "step
        # applies an action via the v1 simulated enforcer") — a duck-typed
        # stand-in is enough since SimulatedEnforcer.apply only reads
        # action_type/target/id, and this episode has no real Alert/Action
        # row to attach to (nor should it — see the private in-memory db
        # above). SUGGEST_ONLY never reaches the enforcer, matching v1.
        fake_action = SimpleNamespace(
            id=str(uuid.uuid4()), action_type=action_type, target=f"rl-training-episode-{self._step_count}"
        )
        self._enforcer.apply(self._enforcer_db, fake_action)
        self._enforcer_db.commit()
        enforcer_rule_created = action_type != "SUGGEST_ONLY"

        self._last_action = action_type
        self._step_count += 1
        terminated = False
        truncated = self._step_count >= self.episode_length
        self._state = self._sample_state()

        return (
            self._obs(),
            reward_components["total"],
            terminated,
            truncated,
            {
                "reward_components": reward_components,
                "action_type": action_type,
                "enforcer_rule_created": enforcer_rule_created,
            },
        )
