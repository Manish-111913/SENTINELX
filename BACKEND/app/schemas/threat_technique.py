from pydantic import BaseModel, ConfigDict


class ThreatTechniqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    technique_id: str
    name: str
    tactic: str
    severity: float
    description: str
    mitigation: str
