from pydantic import BaseModel, ConfigDict


class SafeModeRequest(BaseModel):
    enabled: bool


class SafeModeOut(BaseModel):
    enabled: bool


class PolicyIn(BaseModel):
    name: str
    match_class: str
    min_risk: float
    action_type: str
    autonomy: str
    reversible: bool = True
    enabled: bool = True


class PolicyOut(PolicyIn):
    model_config = ConfigDict(from_attributes=True)

    id: str


class ThresholdsRequest(BaseModel):
    thresholds: dict[str, float]


class ThresholdsOut(BaseModel):
    thresholds: dict[str, float]
