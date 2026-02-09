from typing import Dict, List, Any
from pydantic import BaseModel

class HostState(BaseModel):
    status: str  # healthy, quarantined, isolated
    risk: str

class ModelTrust(BaseModel):
    level: str   # high, medium, low
    last_checked: str
    reason: str

class CyberGuardState(BaseModel):
    hosts: Dict[str, HostState]
    model_trust: Dict[str, ModelTrust]
    recent_events: List[Dict[str, Any]]
