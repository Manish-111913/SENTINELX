"""Orchestrates the W2 three-agent pipeline (W2_MULTIAGENT.md §2/§4): Evidence
-> Reasoning -> Coordinator, in sequence, each grounded exactly as v1's single
narrator is (only provided facts). Records every agent's I/O into an
AgentTrace (V2_AI_CONTRACTS.md W2) for the frontend trace view, and returns a
final result shaped exactly like narrate.generate()'s NarrativeResult +
provider metadata — so callers (the multiagent narrative-persistence
endpoint) can feed it straight into the SAME v1 `efm.compute` used everywhere
else (V2_AI_CONTRACTS.md's hard rule: "EFM contract is UNCHANGED across
v1/v2... do not fork EFM").
"""
from __future__ import annotations

from app.services.llm import LLMClient
from app.v2.agents import coordinator_agent, evidence_agent, reasoning_agent


def run(
    detection: dict,
    top_features: list[dict],
    techniques: list[dict],
    action: dict,
    audience: str = "analyst",
    correlated_alerts: int = 0,
    llm_client: LLMClient | None = None,
) -> tuple[dict, dict]:
    """Returns (narrative_result, agent_trace)."""
    evidence_bundle, evidence_meta = evidence_agent.run(
        detection, top_features, techniques, action, correlated_alerts, llm_client=llm_client
    )
    reasoning_result, reasoning_meta = reasoning_agent.run(evidence_bundle, audience, llm_client=llm_client)
    coordinator_result, coordinator_meta = coordinator_agent.run(
        evidence_bundle, reasoning_result, audience, llm_client=llm_client
    )

    agent_trace = {
        "evidence_bundle": evidence_bundle,
        "reasoning": reasoning_result,
        "coordinator": coordinator_result,
    }

    narrative_result = {
        "narrative": coordinator_result["narrative"],
        "claimed_features": coordinator_result["claimed_features"],
        "claimed_techniques": coordinator_result["claimed_techniques"],
        "audience": audience,
        "llm_provider": coordinator_meta["llm_provider"],
        "model_name": coordinator_meta["model_name"],
        # True if ANY of the three stages fell back — a faithful "did this
        # narrative actually come from live LLM reasoning" signal, same idea
        # as narrate.py's own fallback_used flag.
        "fallback_used": (
            evidence_meta["fallback_used"] or reasoning_meta["fallback_used"] or coordinator_meta["fallback_used"]
        ),
    }
    return narrative_result, agent_trace
