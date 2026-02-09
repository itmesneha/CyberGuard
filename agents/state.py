from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field

class HostState(BaseModel):
    status: str  # healthy, quarantined, isolated
    risk: str

class ModelTrust(BaseModel):
    level: str   # high, medium, low
    last_checked: str
    reason: str

class CyberGuardState(BaseModel):
    hosts: Dict[str, HostState]
    # Always present so nodes can safely update/append
    model_trust: Dict[str, ModelTrust] = Field(default_factory=dict)
    recent_events: List[Dict[str, Any]] = Field(default_factory=list)

    # Per-step working memory
    last_event: Optional[Dict[str, Any]] = None
    last_action: Optional[Dict[str, Any]] = None

    trace: List[Dict[str, Any]] = Field(default_factory=list) 
