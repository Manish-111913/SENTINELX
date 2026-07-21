"""DQN training for W5 (W5_RL_PREVENTION.md §3/§5). Small-scale, fixed seeds,
reproducible — reports the reward curve and its variance across seeds rather
than claiming optimality (§8, GT-W5d).
"""
from __future__ import annotations

import json
from pathlib import Path

from stable_baselines3 import DQN
from stable_baselines3.common.monitor import Monitor

from app.v2.rl.common import RewardWeights
from app.v2.rl.env import PreventionPolicyEnv

ARTIFACTS_DIR = Path(__file__).resolve().parent.parent.parent / "ml" / "artifacts" / "rl"
DEFAULT_TOTAL_TIMESTEPS = 4000
DEFAULT_SEEDS = [0, 1, 2]


def _make_env(seed: int, weights: RewardWeights) -> Monitor:
    return Monitor(PreventionPolicyEnv(weights=weights, seed=seed))


def train_one_seed(seed: int, weights: RewardWeights, total_timesteps: int = DEFAULT_TOTAL_TIMESTEPS):
    env = _make_env(seed, weights)
    model = DQN(
        "MlpPolicy",
        env,
        seed=seed,
        verbose=0,
        learning_rate=1e-3,
        buffer_size=5000,
        learning_starts=200,
        batch_size=64,
        train_freq=4,
        target_update_interval=200,
        exploration_fraction=0.3,
        exploration_final_eps=0.05,
    )
    model.learn(total_timesteps=total_timesteps, progress_bar=False)
    episode_rewards = list(env.get_episode_rewards())
    env.close()  # disposes PreventionPolicyEnv's private in-memory enforcer db
    return model, episode_rewards


def train(
    seeds: list[int] | None = None,
    total_timesteps: int = DEFAULT_TOTAL_TIMESTEPS,
    weights: RewardWeights | None = None,
) -> dict:
    """Trains across each seed independently (GT-W5d wants >=3 for a real
    convergence check across seeds), deploys the FIRST seed's model as the
    checkpoint, and returns every seed's episode-reward curve for honest
    reporting — including if some seeds converge better than others."""
    seeds = seeds or DEFAULT_SEEDS
    weights = weights or RewardWeights()
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    curves: dict[str, list[float]] = {}
    deployed_model = None
    for seed in seeds:
        model, episode_rewards = train_one_seed(seed, weights, total_timesteps)
        curves[str(seed)] = episode_rewards
        if deployed_model is None:
            deployed_model = model

    checkpoint_path = ARTIFACTS_DIR / "dqn_policy.zip"
    deployed_model.save(str(checkpoint_path))

    return {
        "checkpoint_path": str(checkpoint_path),
        "seeds": seeds,
        "total_timesteps": total_timesteps,
        "reward_config": weights.as_dict(),
        "episode_reward_curves": curves,
    }


if __name__ == "__main__":
    result = train()
    Path(ARTIFACTS_DIR / "metrics.json").write_text(json.dumps(result), encoding="utf-8")
    print(f"Trained across seeds {result['seeds']}; checkpoint at {result['checkpoint_path']}")
