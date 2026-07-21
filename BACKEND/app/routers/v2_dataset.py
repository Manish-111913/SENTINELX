"""W6 dataset endpoints (V2_INTEGRATION.md §5): GET /v2/datasets/status,
GET /v2/datasets/baseline-comparison. Open to any authenticated role that
can already see the Experiments page's dataset info; matches the researcher
convention loosely but these are read-only/cheap so no extra gate is needed
beyond being logged in.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth.deps import get_current_user
from app.schemas.v2_dataset import BaselineComparisonOut, DatasetStatusOut
from app.v2.data import service

router = APIRouter(prefix="/v2/datasets", tags=["v2-datasets"])


@router.get("/status", response_model=list[DatasetStatusOut])
def get_dataset_status(_user=Depends(get_current_user)):
    return service.dataset_status()


@router.get("/baseline-comparison", response_model=BaselineComparisonOut)
def get_baseline_comparison(_user=Depends(get_current_user)):
    return service.baseline_comparison()
