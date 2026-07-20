"""Per-stage pipeline latency tracking (BACKEND.md §6: "Structured JSON logs
with per-stage timing (feeds E6)"). In-memory ring buffer per stage — this is
a single-node, local-first system with no metrics infra (Prometheus etc.)
specified anywhere in the docs; good enough for a demo/E6 export, resets on
restart. Real values only: every sample is a real `time.perf_counter()`
measurement around a real pipeline call, never fabricated.
"""
from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from typing import Iterator

logger = logging.getLogger("sentinelx.latency")

_MAX_SAMPLES_PER_STAGE = 1000
_samples: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=_MAX_SAMPLES_PER_STAGE))


@contextmanager
def timed_stage(stage: str) -> Iterator[None]:
    start = time.perf_counter()
    try:
        yield
    finally:
        duration_ms = (time.perf_counter() - start) * 1000
        _samples[stage].append(duration_ms)
        logger.info("stage=%s duration_ms=%.2f", stage, duration_ms)


def compute_e6_metrics() -> dict:
    """E6 export: ms per pipeline stage (RESEARCH_PAPER_BLUEPRINT.md E6 row —
    "base paper only noted SHAP cost")."""
    stages = {}
    for stage, samples in _samples.items():
        if not samples:
            continue
        values = sorted(samples)
        n = len(values)
        stages[stage] = {
            "count": n,
            "avg_ms": sum(values) / n,
            "p50_ms": values[n // 2],
            "p95_ms": values[min(n - 1, int(n * 0.95))],
            "max_ms": values[-1],
        }
    return {"stages": stages}
