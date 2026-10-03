"""Phase 15 -- RL (W5), explicitly EXPLORATORY / FUTURE WORK, not a main
publication experiment (per the prior audit's own maturity assessment:
toy-scale training, synthetic (not real-replayed) environment, hand-set
reward weights, advisory-only policy). Runs the REAL, unmodified
app.v2.rl.train.train() function -- 3 seeds x 4000 timesteps, its own
documented defaults -- and reports the reward curves honestly, without any
claim of convergence or optimality.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[3] / "BACKEND"
sys.path.insert(0, str(BACKEND_DIR))
import os

os.chdir(BACKEND_DIR)

RUN_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = RUN_DIR / "07_summary"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def main() -> None:
    from app.v2.rl import train as rl_train

    print(f"Training RL policy: seeds={rl_train.DEFAULT_SEEDS}, total_timesteps={rl_train.DEFAULT_TOTAL_TIMESTEPS} "
          "(REAL, unmodified app.v2.rl.train.train(), its own documented defaults).")
    result = rl_train.train()

    curves = result["episode_reward_curves"]
    import numpy as np

    per_seed_stats = {}
    for seed, rewards in curves.items():
        arr = np.array(rewards, dtype=float)
        per_seed_stats[seed] = {
            "n_episodes": int(len(arr)),
            "mean_reward": float(arr.mean()) if len(arr) else None,
            "std_reward": float(arr.std()) if len(arr) else None,
            "first_10_mean": float(arr[:10].mean()) if len(arr) >= 1 else None,
            "last_10_mean": float(arr[-10:].mean()) if len(arr) >= 1 else None,
            "improved_last_vs_first_10": (
                bool(arr[-10:].mean() > arr[:10].mean()) if len(arr) >= 20 else None
            ),
        }

    n_seeds_improved = sum(1 for s in per_seed_stats.values() if s["improved_last_vs_first_10"] is True)

    output = {
        "status": "EXPLORATORY / FUTURE WORK -- NOT a main publication result",
        "why_exploratory": [
            "Training scale is small (3 seeds x 4000 timesteps, buffer_size=5000) -- a sanity-check scale, "
            "not a convergence-benchmarked RL result (per app/v2/rl/train.py's own docstring).",
            "The environment (app/v2/rl/env.py) samples SYNTHETIC alert states from a stylized generative "
            "model (Beta(4,2) confidence, uniform correlation, etc.), not real replayed CICIDS2017-derived "
            "detections -- this run's real trained detector/EFM/replay results were NOT used to shape the "
            "RL environment's state distribution.",
            "Reward weights (w_c=1.0, w_d=0.6, w_f=1.0, w_l=0.2) are hand-set defaults, not learned or "
            "validated against any real cost model or human judgment.",
            "The policy is advisory-only in SENTINELX (app/v2/rl/service.py) -- it is never auto-enforced, "
            "so there is no real-world outcome data to evaluate it against.",
        ],
        "checkpoint_path": result["checkpoint_path"],
        "seeds": result["seeds"],
        "total_timesteps_per_seed": result["total_timesteps"],
        "reward_config": result["reward_config"],
        "per_seed_stats": per_seed_stats,
        "seeds_with_improved_last10_vs_first10": n_seeds_improved,
        "of_total_seeds": len(per_seed_stats),
        "note": "Do not claim policy optimality or production-readiness from this run.",
    }
    (OUT_DIR / "rl_exploratory_results.json").write_text(json.dumps(output, indent=2, default=str), encoding="utf-8")

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 5))
    for seed, rewards in curves.items():
        ax.plot(rewards, alpha=0.8, label=f"seed {seed}")
    ax.set_xlabel("Episode")
    ax.set_ylabel("Episode reward")
    ax.set_title("W5 RL (EXPLORATORY): episode reward by seed\n(toy-scale training -- not a convergence claim)")
    ax.legend()
    plt.tight_layout()
    plt.savefig(RUN_DIR / "figures" / "rl_exploratory_reward_curves.png", dpi=200)
    plt.close(fig)

    print("Phase 15 complete (EXPLORATORY).")
    print(json.dumps(per_seed_stats, indent=2))


if __name__ == "__main__":
    main()
