# SENTINELX v2 — Integration Guide (How v2 plugs into v1)

> Principle: v2 adds modules and flags; it does **not** rewrite v1. Every workstream toggles on via config, so you can A/B v1 vs v2 cleanly (which is itself good for the paper).

---

## 1. Folder additions (all under `backend/app/v2/`)
```
backend/app/v2/
  adversarial/   scaffolding.py evasion.py          # W1
  defense/       ensemble_explainer.py stability_monitor.py  # W1
  agents/        evidence_agent.py reasoning_agent.py coordinator_agent.py orchestrator.py  # W2
  explain/       counterfactual.py contrastive.py    # W3
  study/         stimulus_builder.py analysis.py      # W4
  rl/            env.py train.py policy_service.py     # W5
  data/loaders/  unsw.py cic_iot.py adfa.py           # W6
```
Nothing in v1 moves. v2 imports v1 services (detection, explain, xpe, enforcer, efm, llm).

## 2. Config flags (all default to v1 behavior)
```
EXPLAINER_MODE=single|multiagent        # W2  (default single = v1)
POLICY_SOURCE=static|rl                  # W5  (default static = v1)
DEFENSE_MODE=off|ensemble_efm            # W1  (default off)
ENABLE_COUNTERFACTUALS=false|true        # W3
DATASET=cicids|unsw|cic_iot|adfa         # W6
```
This is the key design property: **v1 and v2 are the same binary; v2 is opt-in per feature.** That makes every v2 experiment a controlled comparison against v1.

## 3. Where each workstream hooks in
| WS | Hook point in v1 pipeline | Adds |
|---|---|---|
| W1 | after `explain` / around `efm` | ensemble explainer + EFM-as-attack-detector flag |
| W2 | replaces `narrate` when `EXPLAINER_MODE=multiagent` | agent orchestrator, trace |
| W3 | inside `xpe` when building Justification Object | `recourse` field |
| W4 | offline, reads stored narratives/attributions | study export + analysis |
| W5 | replaces action selection in `xpe` when `POLICY_SOURCE=rl` | RL policy + reward attribution in Justification Object |
| W6 | swaps `preprocess`/model per `DATASET` | per-dataset loaders + model_versions |

## 4. Database additions (small, additive migrations)
- `narratives`: add `explainer_mode`, `agent_trace_json` (W2), `attack_suspected` (W1).
- `actions.justification_json`: add `recourse` (W3), `rl_reason`/`uncertainty` (W5). (JSON field → no schema change needed, but document the keys.)
- New table `study_responses` (W4): stimulus_id, participant_hash, faithfulness_rating, trust_rating, ts.
- New table `rl_checkpoints` (W5): version, path, reward_config_json, metrics_json.
- `model_versions.dataset` column (W6).

## 5. Frontend additions
See `10_prompts/PROMPTS_V2_FRONTEND.md`. New/extended screens:
- Adversarial Lab (W1) — run attack, see EFM drop, defense report.
- Agent Trace view (W2) — per-agent reasoning on the alert detail.
- Recourse panel (W3) — "what would change this."
- Study console (W4) — build/export stimuli, view correlation results (extends S7 Explanations Explorer).
- RL panel (W5) — action, reward-term breakdown, uncertainty.
- Dataset switcher (W6) — pick dataset in Experiments (S10).

## 6. Testing additions
- W1: attack reduces EFM (assert); defense reduces attack success (assert).
- W2: multiagent narrative parses; trace has 3 agent steps.
- W3: counterfactual actually flips prediction when applied.
- W4: analysis produces ρ and κ on a synthetic stimulus set.
- W5: env step returns decomposed reward; policy returns action + attribution; safe mode still forces suggest.
- W6: each loader yields the expected feature count; per-dataset E1 runs.

## 7. The A/B discipline (why this matters for the paper)
Because every workstream is a flag over the same code, each v2 result is a **paired comparison** against v1 on identical inputs. Always report v1-baseline vs v2-variant, same alerts, same seeds. That's what makes the v2 claims credible rather than anecdotal.
