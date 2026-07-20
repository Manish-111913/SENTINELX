from pydantic import BaseModel


class ReplayRequest(BaseModel):
    csv_path: str
    model: str = "xgboost"
    rate_per_sec: float = 0.0


class ReplaySummary(BaseModel):
    flows_processed: int
    alerts_raised: int
