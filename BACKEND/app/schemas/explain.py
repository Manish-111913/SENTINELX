from pydantic import BaseModel


class TopFeature(BaseModel):
    feature: str
    value: float
    contribution: float


class AttributionOut(BaseModel):
    method: str
    base_value: float
    top_features: list[TopFeature]
    predicted_class: str
    model_version_id: str


class PerturbRequest(BaseModel):
    features: list[str] | None = None
    mode: str = "remove"
    k: int = 10


class PredictionSnapshot(BaseModel):
    predicted_class: str
    confidence: float


class PerturbResultOut(BaseModel):
    original: PredictionSnapshot
    perturbed: PredictionSnapshot
    changed: bool
    confidence_drop: float
    features_perturbed: list[str]
