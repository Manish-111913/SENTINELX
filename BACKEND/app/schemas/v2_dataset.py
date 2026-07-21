"""W6 cross-dataset schemas — V2_AI_CONTRACTS.md W6."""
from __future__ import annotations

from pydantic import BaseModel


class DatasetStatusOut(BaseModel):
    dataset: str
    label: str
    available: bool
    expected_path: str


class BaselineComparisonOut(BaseModel):
    dataset: str
    available: bool
    sentinelx: dict | None
    gaspar_2024: dict | None
    sentinelx_adds: list[str]
    note: str
