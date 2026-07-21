"""W2 multi-agent schemas — V2_AI_CONTRACTS.md W2."""
from __future__ import annotations

from pydantic import BaseModel


class GenerateMultiagentRequest(BaseModel):
    audience: str = "analyst"


class AgentTraceOut(BaseModel):
    evidence_bundle: dict
    reasoning: dict
    coordinator: dict


class E8Metrics(BaseModel):
    n: int
    mean_efm_single: float
    mean_efm_multiagent: float
    mean_efm_delta: float
    mean_hallucination_rate_single: float
    mean_hallucination_rate_multiagent: float
    mean_latency_seconds_single: float
    mean_latency_seconds_multiagent: float
    llm_calls_single: int
    llm_calls_multiagent: int
