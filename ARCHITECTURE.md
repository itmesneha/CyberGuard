# CyberGuard Architecture

## Overview
CyberGuard is an **autonomous, trust-aware cyber defense system** powered by an **agentic AI implementing the ReAct (Reasoning + Acting) pattern**. The system uses LangGraph agents to make real-time security decisions with human-in-the-loop oversight, combining network traffic analysis, drift detection, digital twin simulation, and explainable AI to protect critical infrastructure.

### ReAct Agent Architecture
The core agent follows the **ReAct paradigm**, alternating between reasoning about the environment and taking actions:

**Reasoning Phase (Observe + Think):**
- Analyzes incoming network events
- Classifies attack types and severity
- Evaluates model trust and drift metrics
- Considers zone criticality and historical patterns
- Formulates action plan with justification

**Acting Phase (Act):**
- Executes defensive actions (quarantine, isolate, monitor)
- Applies actions to digital twin for simulation
- Requests human approval for destructive actions
- Logs decisions with full reasoning chain

**Continuous Loop:**
- Each action's outcome becomes input for next reasoning cycle
- Agent learns from approval/rejection patterns
- Adapts thresholds based on trust levels

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                       CyberGuard System                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐      ┌──────────────┐      ┌──────────────┐ │
│  │   Streamlit  │      │   LangGraph  │      │   Digital    │ │
│  │   Dashboard  │◄────►│    Agent     │◄────►│     Twin     │ │
│  │     (UI)     │      │   (Brain)    │      │  (Simulator) │ │
│  └──────────────┘      └──────────────┘      └──────────────┘ │
│         │                      │                      │         │
│         │                      │                      │         │
│         ▼                      ▼                      ▼         │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Shared Runtime (State)                      │  │
│  │  • Events • Actions • Hosts • Trust • Approvals          │  │
│  └──────────────────────────────────────────────────────────┘  │
│                               │                                 │
└───────────────────────────────┼─────────────────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    ▼                       ▼
            ┌───────────────┐       ┌─────────────┐
            │ DriftCatcher  │       │   Network   │
            │      API      │       │   Traffic   │
            │  (ML Models)  │       │   (PCAP)    │
            └───────────────┘       └─────────────┘
```

## Core Components

### 1. **Data Ingestion Layer**
- **CSV Streamer** (`streaming/streamer.py`): Reads network traffic data from CSV files (PCAP exports)
- **Windowing System** (`streaming/windowing.py`): Groups events by zone into time-based windows for batch analysis
- **Event Mapping**: Enriches raw features with metadata (src_ip, dst_ip, attack_family, zone, asset)

**Flow:**
```
CSV File → Stream Events → Window by Zone → Flush to CSV → Drift Check
```

### 2. **LangGraph Agent (Decision Brain) - ReAct Implementation**

#### **Agent Graph Structure** (`agents/graph.py`)
```
┌─────────────────────────────────────┐
│         ReAct Agent Loop            │
├─────────────────────────────────────┤
│                                     │
│  observe (REASONING)                │
│    ↓                                │
│  think (REASONING)                  │
│    ↓                                │
│  act (ACTION)                       │
│    ↓                                │
│  observe (REASONING on results)     │
│    ↑                                │
│    └──────────── loop ──────────┘   │
└─────────────────────────────────────┘
```

**ReAct Pattern Benefits:**
- **Explainability:** Every action has explicit reasoning
- **Adaptability:** Agent adjusts behavior based on trust/drift
- **Traceability:** Complete reasoning chain logged
- **Human Oversight:** Reasoning visible for approval decisions

#### **Node Functions** (`agents/nodes.py`)

**a) Observe Node**
- Receives network events from the stream
- Classifies attack family (benign, DDoS, PortScan, Infiltration, etc.)
- Updates recent events buffer (last 300 events)
- Adds benign events to trace but doesn't act on them

**b) Think Node (Trust-Aware Decision Engine)**
- **Inputs:**
  - Recent attacks on target host (attack count)
  - Zone criticality (internal vs dmz)
  - Model trust level (high/medium/low based on PSI drift)
  
- **Decision Logic:**
  ```
  IF zone == "dmz":
      IF trust == "high" AND attacks >= 3:
          ACTION: quarantine_host
      ELIF trust == "medium" AND attacks >= 5:
          ACTION: quarantine_host
      ELIF trust == "low" AND attacks >= 7:
          ACTION: escalate (no destructive actions)
  
  IF zone == "internal":
      IF trust == "high" AND attacks >= 5:
          ACTION: isolate_host
      ELIF trust == "medium" AND attacks >= 8:
          ACTION: isolate_host (requires approval)
      ELIF trust == "low":
          ACTION: escalate/monitor only (no destructive actions)
  ```

- **Approval Gating:**
  - ALL destructive actions (isolate_host, quarantine_host) require human approval
  - Action marked with `needs_approval=True` and `approval_reason`

**c) Act Node**
- Checks if action needs approval
- If approved: executes via digital twin
- If pending: shows "PENDING APPROVAL" message
- If rejected: blocks action

#### **State Management** (`agents/state.py`)
```python
CyberGuardState:
  - last_event: dict        # Current network event
  - last_action: dict       # Decided action
  - recent_events: list     # Last 300 events
  - hosts: dict             # Host states (status, risk)
  - trace: list             # Agent execution trace
  - model_trust: dict       # Trust per zone
```

### 3. **Digital Twin Simulator** (`digital_twin/`)

**Purpose:** Simulates network topology and applies defensive actions without affecting real infrastructure

**Components:**
- **Topology** (`topology.py`, `topology.yaml`): 
  - Defines zones (dmz, internal)
  - Hosts per zone (WebServer, DB_Server, etc.)
  - Initial states and connectivity

- **Actions** (`actions.py`):
  - `quarantine_host`: Block all traffic to/from host
  - `isolate_host`: Disconnect host from network
  - `monitor`: Increase logging/alerting
  - `escalate`: Notify security team

- **Simulator** (`simulator.py`):
  - Maintains host states
  - Applies actions atomically
  - Tracks action history

### 4. **Drift Detection & Model Trust** (`tools/driftcatcher_client.py`)

**DriftCatcher API Integration:**
- **Endpoint:** `POST /drift/check`
- **Input:** Window CSV file (batched events by zone)
- **Output:** 
  ```json
  {
    "drift_results": {
      "overall_psi": 0.15,
      "feature_psi": {...},
      "drifted_features": [...]
    },
    "decision": "monitor",
    "notes": "Moderate drift detected"
  }
  ```

**Trust Classification (PSI-based):**
```
PSI < 0.1      → HIGH trust   (model confident, normal thresholds)
0.1 ≤ PSI < 0.25 → MEDIUM trust (moderate drift, higher thresholds)
PSI ≥ 0.25     → LOW trust    (high drift, no destructive actions)
```

**Trust Impact:**
- **High Trust:** Agent acts autonomously with normal thresholds
- **Medium Trust:** Higher thresholds, some actions require approval
- **Low Trust:** Only monitoring/escalation, all destructive actions blocked

### 5. **Model Retraining (Digital Twin Agent)** [Integrated]

**API Endpoints:**
- `POST /agent/digital-twin` - Start retraining analysis job
- `GET /agent/digital-twin/{job_id}` - Poll job status

**Workflow:**
```
Drift Detected (PSI ≥ 0.1)
    ↓
Trigger Digital Twin Agent
    ↓
LLM Analyzes Drift Severity
    ↓
Recommendation: Retrain/Monitor/Escalate
    ↓
If Retrain → Trigger Model Retraining
    ↓
On Success → Reset Trust to HIGH
```

**Job States:**
- `analyzing`: LLM evaluating drift data
- `retraining`: Model being retrained
- `completed`: Retraining successful
- `failed`: Retraining failed

### 6. **Human-in-the-Loop (HIL) System**

**Approval Workflow:**

```
Agent Decides Action
    ↓
Check: needs_approval?
    ↓
YES → Add to pending_approvals
    ↓
Display in UI with Context
    ↓
Human Reviews:
  - Attack details
  - Trust level & PSI
  - Zone criticality
  - Policy rule fired
    ↓
Human Decides: Approve ✅ / Reject ❌
    ↓
Update approved_actions
    ↓
Runner checks approval
    ↓
APPROVED → Execute via Digital Twin
REJECTED → Block action, log only
```

**Approval UI Panel:**
- Action type & target
- Zone & trust metrics
- Attack information (type, source, destination)
- PSI score (drift indicator)
- Approval reason
- Approve/Reject buttons

### 7. **Runner (Background Simulation)** (`app/runner.py`)

**Main Loop:**
```python
while running:
    1. Stream next event
    2. Invoke LangGraph agent (observe → think → act)
    3. Check if action needs approval:
       - If needs approval: add to pending_approvals
       - If approved: execute action
       - If no approval needed: execute immediately
    4. On window flush:
       - Call DriftCatcher API
       - Parse PSI, classify trust
       - Update model_trust for zone
       - Trigger retraining if PSI ≥ 0.1
    5. Poll retraining jobs:
       - Check job status
       - If completed: reset trust to HIGH
       - Move to history
    6. Update shared state for UI
```

**Shared Runtime State** (`app/runtime.py`)
```python
SharedRuntime:
  - running: bool
  - events: seen, processed
  - last_event, last_action
  - hosts: {host_name: {status, risk}}
  - trace: agent execution steps
  - recent_attacks: UI table data
  - model_trust: {zone: {level, psi, decision}}
  - drift_checks: history of drift checks
  - decision_context: last significant decision
  - decision_history: audit trail
  - pending_approvals: actions awaiting human review
  - approved_actions: {action_id: True/False}
  - retraining_jobs: {zone: job_info}
  - retraining_history: completed retraining jobs
```

### 8. **Streamlit Dashboard** (`app/streamlit_app.py`)

**UI Panels:**

1. **Control Panel:**
   - Start/Stop simulation
   - CSV file selection
   - Speed control (events/sec)
   - Metrics (events seen/processed, window flushes)

2. **Pending Approvals Panel:**
   - Prominent warning banner
   - Action details (type, target, zone)
   - Trust & drift metrics
   - Attack information
   - Approve/Reject buttons
   - Real-time updates on approval

3. **Model Retraining Panel:**
   - Active retraining jobs (status, progress)
   - Job details (zone, PSI, started time)
   - Retraining history (last 10 jobs)
   - Success/failure indicators

4. **Decision Inspector Panel:**
   - Last significant action context
   - Event details (attack type, IPs, hosts)
   - Policy rule fired
   - Trust & drift metrics (PSI score)
   - Decision timeline (observe → think → act)
   - Host states at decision time
   - Decision history (last 20)

5. **Model Trust & Drift Panel:**
   - Trust level per zone (HIGH/MEDIUM/LOW)
   - PSI scores
   - Decision (monitor/alert/retrain)
   - Last checked timestamp
   - Window rows analyzed

6. **Recent Attacks Panel:**
   - Last 50 attack events
   - Source/destination IPs
   - Attack families
   - Zones affected

7. **Host Status Panel:**
   - Current state of all hosts
   - Status (active/quarantined/isolated)
   - Risk levels

8. **LangGraph Trace Panel:**
   - Agent execution steps
   - Attack events only (benign filtered)
   - Node summaries (observe/think/act)
   - Decision reasoning
   - Approval status indicators

## Data Flow

### Event Processing Flow
```
1. CSV Row
   ↓
2. Parse & Enrich (zone, asset, attack_family)
   ↓
3. Add to Window Buffer
   ↓
4. LangGraph Agent:
   observe (classify)
   ↓
   think (decide action based on trust)
   ↓
   act (execute or await approval)
   ↓
5. Update Shared State
   ↓
6. UI Displays (real-time)
```

### Drift Detection Flow
```
1. Window Flushes (zone-specific batch)
   ↓
2. Save to CSV
   ↓
3. POST to DriftCatcher API
   ↓
4. Parse PSI Score
   ↓
5. Classify Trust Level
   ↓
6. Update model_trust State
   ↓
7. If PSI ≥ 0.1 → Trigger Retraining Job
   ↓
8. Poll Job Status
   ↓
9. On Success → Reset Trust to HIGH
```

### Approval Flow
```
1. Think Node decides destructive action
   ↓
2. Mark needs_approval=True
   ↓
3. Runner adds to pending_approvals
   ↓
4. UI displays approval panel
   ↓
5. Human reviews context & decides
   ↓
6. Button click → update approved_actions
   ↓
7. Runner checks approval status
   ↓
8. Execute or block action
   ↓
9. Update trace with status
```

## Key Design Patterns

### 1. **Producer-Consumer Pattern**
- **Producer:** Runner thread streams events and invokes agent
- **Consumer:** Streamlit UI polls shared state and displays
- **Sync:** `threading.Lock` ensures atomic state updates

### 2. **State Machine (LangGraph)**
- **States:** observe → think → act
- **Transitions:** Automatic via graph edges
- **State Persistence:** `CyberGuardState` carries context

### 3. **Trust-Aware Decision Making**
- **Adaptive Thresholds:** Higher attack counts required with lower trust
- **Zone Criticality:** Internal zones have stricter rules than DMZ
- **Graceful Degradation:** Low trust → monitoring only, no destructive actions

### 4. **Human-in-the-Loop (HIL)**
- **Asynchronous Approval:** Agent doesn't block, action pending
- **Rich Context:** Full event/trust/policy context for informed decisions
- **Explainable AI:** Decision Inspector shows reasoning chain

### 5. **Digital Twin Pattern**
- **Simulation First:** All actions applied to digital twin, not real network
- **Safe Testing:** Observe outcomes before production deployment
- **Rollback Capable:** Can revert simulated states

## Trust & Drift Integration

### Trust Levels
| Level  | PSI Range | Behavior |
|--------|-----------|----------|
| HIGH   | < 0.1     | Normal thresholds, autonomous action |
| MEDIUM | 0.1-0.25  | Higher thresholds, some approvals |
| LOW    | ≥ 0.25    | No destructive actions, escalate only |

### Zone-Trust Matrix
| Zone     | Trust  | Threshold | Action        | Approval? |
|----------|--------|-----------|---------------|-----------|
| DMZ      | HIGH   | 3 attacks | quarantine    | YES       |
| DMZ      | MEDIUM | 5 attacks | quarantine    | YES       |
| DMZ      | LOW    | 7 attacks | escalate      | NO        |
| Internal | HIGH   | 5 attacks | isolate       | YES       |
| Internal | MEDIUM | 8 attacks | isolate       | YES       |
| Internal | LOW    | 10+ attacks | escalate    | NO        |

## Configuration Files

### 1. **Topology** (`digital_twin/topology.yaml`)
```yaml
zones:
  dmz:
    hosts: [WebServer_1, WebServer_2, Proxy]
  internal:
    hosts: [DB_Server, AppServer, FileServer]
```

### 2. **Settings** (`config/settings.yaml`)
```yaml
window_size: 100
drift_threshold: 0.1
api_base_url: "http://localhost:8000"
```

### 3. **PyProject** (`pyproject.toml`)
```toml
[project]
dependencies = [
  "langgraph>=0.2.0",
  "langchain>=0.3.0",
  "streamlit>=1.40.0",
  "pandas>=2.2.0",
  "pyyaml>=6.0",
  "requests>=2.31.0"
]
```

## Deployment Architecture

### Single-Machine Deployment
```
┌─────────────────────────────────┐
│        Docker Host              │
├─────────────────────────────────┤
│  ┌──────────────────────────┐   │
│  │  CyberGuard Container    │   │
│  │  - Streamlit (8080)      │   │
│  │  - Runner Thread         │   │
│  │  - Digital Twin          │   │
│  └──────────────────────────┘   │
│               ↕                  │
│  ┌──────────────────────────┐   │
│  │  DriftCatcher API        │   │
│  │  (External/Separate)     │   │
│  └──────────────────────────┘   │
└─────────────────────────────────┘
```

### Distributed Deployment
```
┌───────────────┐     ┌───────────────┐     ┌───────────────┐
│   Frontend    │     │    Backend    │     │   ML Service  │
│  (Streamlit)  │────►│  (Runner)     │────►│ (DriftCatcher)│
│   Port 8080   │     │  (LangGraph)  │     │   Port 8000   │
└───────────────┘     └───────────────┘     └───────────────┘
        │                     │                      │
        └─────────────────────┴──────────────────────┘
                              │
                    ┌─────────▼─────────┐
                    │  Shared State     │
                    │  (Redis/DB)       │
                    └───────────────────┘
```

## Security Considerations

1. **Approval Required for Destructive Actions:** Prevents rogue agent behavior
2. **Trust-Based Degradation:** System becomes more conservative as drift increases
3. **Digital Twin Testing:** Actions tested in simulation before production
4. **Audit Trail:** All decisions logged with full context
5. **Explainability:** Every action has visible reasoning chain

## Performance Characteristics

- **Latency:** ~10-50ms per event (observe → think → act)
- **Throughput:** Handles 1000+ events/sec
- **Drift Check:** ~1-2 seconds per window (100 events)
- **Retraining:** 30-60 seconds per zone (LLM + model training)
- **Memory:** ~200MB baseline, +10MB per 10K events
- **CPU:** Single-threaded runner, multi-core for LangGraph

## Future Enhancements

1. **Multi-Model Ensemble:** Combine multiple ML models for drift detection
2. **Automated Retraining:** Trigger retraining without human approval for low-risk zones
3. **Federated Learning:** Train models across multiple deployments
4. **Real-Time PCAP:** Integrate with live network traffic instead of CSV
5. **Advanced Actions:** Firewall rule injection, VLAN isolation, honeypot deployment
6. **Threat Intelligence:** Integrate with MISP, STIX/TAXII feeds
7. **Policy Engine:** User-defined rules and thresholds
8. **Multi-Tenancy:** Support multiple organizations/networks

## Metrics & Observability

**Key Metrics:**
- Events processed per second
- Attack detection rate
- False positive rate
- Actions approved vs rejected
- Drift detection frequency
- Model retraining frequency
- Average decision latency
- Approval response time

**Logging:**
- `[runner]` - Event processing
- `[DRIFT]` - Drift check results
- `[APPROVAL]` - Approval workflow
- `[RETRAINING]` - Model retraining status
- `[DIGITAL_TWIN]` - API interactions

## Glossary

- **PSI (Population Stability Index):** Drift metric measuring distribution shift
- **Zone:** Network segment (dmz, internal)
- **Asset:** Individual host/device
- **Trust Level:** Model confidence (high/medium/low)
- **Window:** Batch of events for drift analysis
- **Digital Twin:** Simulation environment for testing actions
- **HIL:** Human-in-the-Loop approval system
- **Trace:** Agent execution log (observe → think → act)
