from app.config import get_settings
from app.services.enforcer.base import Enforcer
from app.services.enforcer.simulated import SimulatedEnforcer

_ENFORCERS = {"simulated": SimulatedEnforcer}


def get_enforcer() -> Enforcer:
    settings = get_settings()
    enforcer_cls = _ENFORCERS.get(settings.ENFORCER)
    if enforcer_cls is None:
        raise ValueError(f"Unknown enforcer: {settings.ENFORCER}")
    return enforcer_cls()
