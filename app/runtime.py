import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

@dataclass
class SharedRuntime:
    lock: threading.Lock = field(default_factory=threading.Lock)
    stop_event: threading.Event = field(default_factory=threading.Event)

    running: bool = False
    seen: int = 0
    processed: int = 0
    window_flushes: int = 0

    last_event: Optional[Dict[str, Any]] = None
    last_action: Optional[Dict[str, Any]] = None
    hosts: Dict[str, Any] = field(default_factory=dict)
    trace: List[Dict[str, Any]] = field(default_factory=list)
    recent_attacks: List[Dict[str, Any]] = field(default_factory=list)  # for UI table
    model_trust: Dict[str, Dict[str, Any]] = field(default_factory=dict)  # zone -> trust info
    drift_checks: List[Dict[str, Any]] = field(default_factory=list)  # history of drift checks
    decision_context: Optional[Dict[str, Any]] = None  # context for last significant decision
    decision_history: List[Dict[str, Any]] = field(default_factory=list)  # history of significant decisions
    pending_approvals: List[Dict[str, Any]] = field(default_factory=list)  # actions awaiting human approval
    approved_actions: Dict[str, bool] = field(default_factory=dict)  # action_id -> approved/rejected
    
    # Retraining tracking
    retraining_jobs: Dict[str, Dict[str, Any]] = field(default_factory=dict)  # zone -> job info
    retraining_history: List[Dict[str, Any]] = field(default_factory=list)  # completed jobs
