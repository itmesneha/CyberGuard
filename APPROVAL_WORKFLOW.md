# Human-in-the-Loop Approval Workflow

## Overview
CyberGuard now implements a human-in-the-loop approval workflow for destructive actions when model drift is high or when operating on critical infrastructure.

## When Approval is Required

Actions are automatically flagged for human approval in these scenarios:

1. **Critical Zone + Non-High Trust**
   - Zone: `internal` (critical infrastructure)
   - Trust Level: `medium` or `low`
   - Actions: `isolate_host`, `quarantine_host`

2. **Any Zone + Low Trust (High Drift)**
   - Any zone with PSI >= 0.25 (low trust / high drift)
   - Actions: `isolate_host`, `quarantine_host`

## Workflow

### 1. Action Determination (agents/nodes.py - think_node)
When an attack is detected, the agent determines an action based on:
- Attack count on target host
- Zone criticality (internal vs dmz)
- Model trust level (based on PSI drift score)

If the action meets approval criteria, it's flagged with:
```python
action['needs_approval'] = True
action['approval_reason'] = "Reason for requiring approval"
```

### 2. Action Pending (app/runner.py)
The runner checks if the action needs approval:
- If yes: adds to `shared.pending_approvals` list
- If no: executes immediately via `twin.apply_action()`

Pending actions include full context:
- Action details (type, target, reason)
- Event details (attack type, source, destination)
- Trust information (zone, trust level, PSI score)
- Timestamp and approval reason

### 3. Human Review (app/streamlit_app.py)
The Streamlit UI displays a prominent approval panel showing:
- Action type and target
- Zone and trust level
- Attack type and source
- PSI score (drift indicator)
- Reason for requiring approval
- Event timeline

Operators can:
- ✅ **Approve**: Execute the action
- ❌ **Reject**: Block the action

### 4. Action Execution
After approval/rejection:
- Approved actions are executed via `twin.apply_action()`
- Rejected actions are logged but not executed
- Action removed from pending list
- Trace updated with approval status

## Trust-Aware Thresholds

### DMZ Zone (Less Critical)
- **High Trust** (PSI < 0.1): 3+ attacks → quarantine
- **Medium Trust** (PSI 0.1-0.25): 5+ attacks → quarantine
- **Low Trust** (PSI >= 0.25): 7+ attacks → escalate only (no destructive actions)

### Internal Zone (Critical)
- **High Trust**: 5+ attacks → isolate (no approval)
- **Medium Trust**: 8+ attacks → isolate (requires approval)
- **Low Trust**: Never destructive, only escalate/monitor

## UI Components

### Approval Panel
Located at top of dashboard, displays:
- Number of pending approvals
- For each pending action:
  - Action type and target
  - Zone and trust metrics
  - Attack information
  - Approval reason
  - Approve/Reject buttons

### Decision Inspector
Shows detailed context for last significant action:
- Event details (attack type, IPs, hosts)
- Policy rule fired
- Trust and drift metrics
- Decision timeline
- Host states at time of decision
- Decision history

### Trace Display
LangGraph trace shows action status:
- ⏳ **PENDING APPROVAL**: Action awaiting human review
- ❌ **REJECTED**: Action was rejected by operator
- **Action executed**: Action was approved and executed

## Example Scenarios

### Scenario 1: Internal Server Attack with Medium Trust
1. Agent detects 8 attacks on `DB_Server` in `internal` zone
2. PSI = 0.15 (medium trust)
3. Agent decides: `isolate_host`
4. Action requires approval (internal + medium trust)
5. Operator reviews: High drift, critical database
6. Operator rejects: "Need more investigation"
7. Action blocked, only monitoring continues

### Scenario 2: DMZ Host Attack with Low Trust
1. Agent detects 7 attacks on `WebServer` in `dmz` zone
2. PSI = 0.28 (low trust)
3. Agent decides: `escalate` (no destructive actions allowed)
4. Action executed immediately (escalate doesn't need approval)
5. Security team notified for manual intervention

### Scenario 3: Critical Infrastructure with High Trust
1. Agent detects 6 attacks on `PaymentGateway` in `internal` zone
2. PSI = 0.08 (high trust)
3. Agent decides: `isolate_host`
4. Action executed immediately (high trust + critical zone)
5. No approval needed due to high model confidence

## Benefits

1. **Safety**: Prevents destructive actions when model confidence is low
2. **Explainability**: Full context provided for every approval decision
3. **Flexibility**: Operators can override agent decisions based on domain knowledge
4. **Auditability**: Complete decision history with approval status
5. **Trust-Aware**: Higher thresholds and stricter gating when drift is detected
