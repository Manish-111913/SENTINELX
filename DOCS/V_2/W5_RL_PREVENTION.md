# W5 — Explainable Reinforcement Learning for Adaptive Prevention

> Deepens v1's C1 (static, policy-driven prevention) into a *learned* response policy that stays explainable. Anchored in Hammar & Stadler (RL-IPS, CNSM 2021), ARCS (MDPI 2025), ESORICS 2025 autonomous response, and the "interpretable + uncertainty-aware RL for cyber" line (2024). Strong standalone sequel; higher effort.

---

## 1. Research question
Can a learned (RL) response policy outperform v1's static policies on the containment-vs-disruption trade-off **while remaining explainable and auditable** (the whole point of SENTINELX)?

The gap: RL response policies in the literature are effective but **black boxes** — self-contradictory for an explainable-prevention system. We make the RL choice explainable.

## 2. MDP formulation (state precisely for the paper)
- **State:** current alert/incident features — predicted class, confidence, risk components (from v1's transparent risk), correlation signals, asset value, recent action history.
- **Actions:** the v1 action space — {none/suggest, rate_limit, block_ip, isolate_host, lock_account, quarantine, terminate_session}.
- **Reward (decomposed — this decomposition IS the explainability):**
  `r = w_c·containment − w_d·collateral_disruption − w_f·false_block_cost − w_l·latency_penalty`
  Each term is logged per step so the agent's choice can be explained as "chose BLOCK because containment term dominated; disruption term was low (non-critical asset)."
- **Episode:** a multi-stage attack scenario (replayed CICIDS sequences + injected benign traffic to create false-block risk).

## 3. Algorithm
- Start simple and stable: **DQN** or **PPO** (discrete actions) — Gymnasium-style env wrapping the v1 pipeline.
- **Uncertainty-aware:** track action-value uncertainty; when uncertain, defer to human approval (ties to v1 autonomy/approval — RL never silently does something risky it's unsure about).
- Keep training small-scale and reproducible (fixed seeds; it must run on your laptop).

## 4. Making the RL policy explainable (the contribution, not the RL itself)
- **Reward decomposition attribution:** for each chosen action, report which reward component drove it → a human-readable "why this action" that plugs into the **Justification Object** (`policy.source = "rl", rl_reason = {...}`).
- **Uncertainty surfacing:** show the agent's confidence/uncertainty per action; low confidence → approval.
- Optional: SHAP over the RL policy network's state inputs → which state features drove the action (attribution for the *policy*, not just the detector).

## 5. What to build (on top of v1)
- `v2/rl/env.py` — Gymnasium env wrapping v1 ingestion→detection→state; step applies an action via the v1 enforcer (simulated) and returns decomposed reward.
- `v2/rl/train.py` — DQN/PPO (stable-baselines3), seeds, logging, checkpoints.
- `v2/rl/policy_service.py` — inference: given a state, return action + reward-component attribution + uncertainty.
- Extend `xpe.py`: `POLICY_SOURCE=static|rl` flag → clean A/B vs v1. RL path still builds the Justification Object and honors safe mode / approval / rollback.
- Frontend: an RL panel showing chosen action, reward-term breakdown, uncertainty.

## 6. Experiments (E11)
- **E11a Effectiveness:** containment achieved vs collateral disruption, RL vs v1-static, across attack scenarios (cf. ARCS's resolution-time/effectiveness framing).
- **E11b Explainability usefulness:** do analysts find the reward-decomposition "why" adequate? (folds into W4 study).
- **E11c Uncertainty gating:** how often RL correctly defers uncertain cases to humans; false-block rate with vs without gating.
- **E11d Robustness (optional, links W1):** RL policy under adversarial/evasive traffic (ESORICS 2025 adversarial-scenario framing).

## 7. Metrics
Containment rate, collateral-disruption rate, false-block rate, time-to-contain, reward curve/convergence (with variance across seeds), deferral rate, analyst-rated explanation adequacy.

## 8. Limitations (be very honest — RL papers get scrutinized)
- Simulated/replayed environment ≠ real network; do not claim real-world optimality.
- Reward design is a modeling choice; report sensitivity to weights.
- Small-scale training; report seeds and variance; convergence ≠ optimality.
- Explainability here = reward decomposition + policy-input attribution; it is *post-hoc rationale*, not a proof of the agent's internal reasoning — say so.

## 9. Why publishable
Directly targets the "RL response is a black box" gap while extending your explainable-prevention thesis into learning — a coherent, ambitious, well-grounded sequel.
