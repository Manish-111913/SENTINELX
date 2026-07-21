"""W3 counterfactual/contrastive recourse schema — V2_AI_CONTRACTS.md W3.
`counterfactual` entries use a loose dict (not a strict sub-model) because
their real key name is the Python-reserved word "from" (V2_AI_CONTRACTS.md's
own literal shape); aliasing it is more friction than it's worth here.
"""
from __future__ import annotations

from pydantic import BaseModel


class RecourseOut(BaseModel):
    counterfactual: list[dict]
    contrastive_absent: list[str]
    validity: bool
    num_features_changed: int
    within_feasible_range: bool
    note: str
