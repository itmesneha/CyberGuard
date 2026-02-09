# CyberGuard - Project Summary

## What is CyberGuard?

CyberGuard is an **autonomous, trust-aware cyber defense system** powered by **agentic AI using the ReAct (Reasoning + Acting) pattern**. It combines:

- **ReAct Agent Loop** - LangGraph agent implementing continuous reasoning and action cycles
- **Agentic Decision-Making** - Autonomous evaluation of threats with explicit reasoning chains
- **Drift Detection** - Trust-aware behavior adjustment based on ML model confidence
- **Digital Twin Simulation** - Safe testing environment for agent actions
- **Human-in-the-Loop** - Approval workflow with full reasoning context
- **Explainable AI** - Complete decision traces showing agent's thought process

## Core Innovation: Agentic AI with ReAct

**ReAct Pattern Implementation:** CyberGuard implements a true agentic AI system using the ReAct paradigm:

1. **Reasoning Phase:**
   - Observes network events and reasons about threat severity
   - Thinks through optimal responses considering trust, zone, history
   - Generates explicit justification for every decision

2. **Acting Phase:**
   - Executes defensive actions based on reasoning
   - Tests actions in digital twin before production
   - Requests human approval with full reasoning chain

3. **Continuous Loop:**
   - Each action's outcome informs next reasoning cycle
   - Agent adapts thresholds based on approval patterns
   - Learning from human feedback improves future decisions

**Trust-Aware Decision Making:** The system adjusts its behavior based on ML model drift:
- **High Trust (PSI < 0.1):** Fast, autonomous responses
- **Medium Trust (0.1 ≤ PSI < 0.25):** More conservative, higher thresholds
- **Low Trust (PSI ≥ 0.25):** Monitoring only, no destructive actions

This ensures the system degrades gracefully when model confidence drops, preventing potentially harmful actions during high uncertainty.

## Why Agentic AI?

CyberGuard represents a **new paradigm in cybersecurity** - moving from rule-based systems to **autonomous agents that reason and act**:

**Traditional Systems:**
- Static rules and thresholds
- No context awareness
- No reasoning transparency
- No adaptation to uncertainty

**CyberGuard Agentic AI:**
- **Dynamic reasoning** about threats in context
- **Adaptive thresholds** based on model confidence
- **Explainable decisions** with full reasoning chains
- **Graceful degradation** when uncertainty is high
- **Human-AI collaboration** with rich context for approval

## Key Components

### 1. ReAct Agent (Brain)
```
observe (classify attack)
  ↓
think (trust-aware decision)
  ↓
act (execute or await approval)
```

### 2. Digital Twin (Sandbox)
Simulates network topology and hosts, allowing safe testing of defensive actions before production deployment.

### 3. DriftCatcher API (Trust Engine)
Monitors ML model drift using PSI (Population Stability Index) and classifies trust levels per network zone.

### 4. Human-in-the-Loop (Safety Net)
All destructive actions (quarantine, isolate) require human approval, with full context provided for informed decisions.

### 5. Streamlit Dashboard (Control Center)
Real-time monitoring with approval panels, decision inspector, model trust metrics, and attack tracking.

## Trust-Aware Thresholds

### DMZ Zone (Less Critical)
| Trust | Threshold | Action |
|-------|-----------|--------|
| High | 3+ attacks | quarantine (needs approval) |
| Medium | 5+ attacks | quarantine (needs approval) |
| Low | 7+ attacks | escalate only |

### Internal Zone (Critical)
| Trust | Threshold | Action |
|-------|-----------|--------|
| High | 5+ attacks | isolate (needs approval) |
| Medium | 8+ attacks | isolate (needs approval) |
| Low | Never | escalate/monitor only |

## Approval Workflow

```
1. Agent detects attack pattern
2. Decides action based on zone + trust + attack count
3. Marks action as needs_approval=True
4. Adds to pending_approvals queue
5. UI displays full context:
   - Attack details (type, source, destination)
   - Trust level & PSI score
   - Zone criticality
   - Policy rule fired
   - Decision timeline
6. Human operator reviews context
7. Approves ✅ or Rejects ❌
8. Action executed or blocked
9. Full audit trail maintained
```

## Model Retraining

When drift is detected (PSI ≥ 0.1):
1. Trigger Digital Twin Agent (LLM-driven analysis)
2. LLM evaluates drift severity and recommends action
3. If retraining recommended → start retraining job
4. Poll job status (analyzing → retraining → completed)
5. On success → reset zone trust to HIGH
6. Display job history in UI

## Deployment Options

### Local Development
```bash
uv run streamlit run app/streamlit_app.py
# Access: http://localhost:8501
```

### Docker (Single Container)
```bash
docker-compose up -d
# Access: http://localhost:8080
```

### Production (Kubernetes)
```bash
kubectl apply -f deployment.yaml
# Access via LoadBalancer/Ingress
```

### Cloud Platforms
- **AWS ECS:** Container service with ECR
- **Google Cloud Run:** Serverless containers
- **Azure Container Instances:** Managed containers

## File Structure

```
CyberGuard/
├── agents/
│   ├── graph.py         # LangGraph agent definition
│   ├── nodes.py         # observe, think, act nodes
│   └── state.py         # CyberGuardState
├── app/
│   ├── streamlit_app.py # Dashboard UI
│   ├── runner.py        # Background simulation loop
│   └── runtime.py       # Shared state management
├── digital_twin/
│   ├── simulator.py     # Network simulator
│   ├── topology.py      # Zone/host definitions
│   └── actions.py       # Defensive actions
├── streaming/
│   ├── streamer.py      # CSV event streamer
│   └── windowing.py     # Event windowing system
├── tools/
│   └── driftcatcher_client.py  # DriftCatcher API client
├── data/raw/            # Network traffic CSV files
├── runtime/windows/     # Windowed CSV files for drift checks
├── Dockerfile           # Container image definition
├── docker-compose.yml   # Docker Compose setup
├── ARCHITECTURE.md      # Detailed architecture
├── DEPLOYMENT.md        # Deployment guide
├── APPROVAL_WORKFLOW.md # HIL workflow
└── README.md            # Main documentation
```

## Data Flow

### Event Processing
```
CSV Row
  → Parse & Enrich (zone, asset, attack_family)
  → Window by Zone
  → LangGraph Agent (observe → think → act)
  → Check Approval (if needed)
  → Execute Action (or await approval)
  → Update UI
```

### Drift Detection
```
Window Flush (100 events per zone)
  → Save to CSV
  → POST to DriftCatcher API
  → Parse PSI Score
  → Classify Trust Level (high/medium/low)
  → Update model_trust State
  → If PSI ≥ 0.1 → Trigger Retraining
  → Poll Job Status
  → On Success → Reset Trust to HIGH
```

## Security Features

1. **Approval Gating:** All destructive actions require human approval
2. **Trust Degradation:** System becomes conservative as drift increases
3. **Digital Twin Testing:** Actions simulated before execution
4. **Audit Trail:** Full decision history with reasoning
5. **Explainability:** Visible policy rules and context for every action

## Performance Characteristics

- **Event Latency:** 10-50ms (observe → think → act)
- **Throughput:** 1000+ events/sec
- **Drift Check:** 1-2 seconds per 100-event window
- **Memory:** 200MB baseline + 10MB per 10K events
- **CPU:** Single-threaded runner, multi-core LangGraph

## Configuration

### Environment Variables
- `DRIFTCATCHER_API_URL`: DriftCatcher API endpoint (default: `http://localhost:8000`)
- `STREAMLIT_SERVER_PORT`: Dashboard port (default: `8080` for Docker, `8501` for local)

### Configuration Files
- `config/settings.yaml`: Window size, thresholds
- `digital_twin/topology.yaml`: Network zones and hosts
- `pyproject.toml`: Python dependencies

## Documentation

- **[README.md](README.md)** - Quick start and overview
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - Detailed system architecture
- **[DEPLOYMENT.md](DEPLOYMENT.md)** - Deployment guide (Docker, K8s, Cloud)
- **[APPROVAL_WORKFLOW.md](APPROVAL_WORKFLOW.md)** - Human-in-the-loop workflow
- **[SUMMARY.md](SUMMARY.md)** - This file

## Quick Commands

```bash
# Local development
uv run streamlit run app/streamlit_app.py

# Docker build
docker build -t cyberguard:latest .

# Docker run
docker-compose up -d

# View logs
docker-compose logs -f cyberguard

# Stop
docker-compose down

# Quick start (automated)
./start.sh
```

## Next Steps

1. **Add Sample Data:** Place CSV files in `data/raw/`
2. **Configure Zones:** Edit `digital_twin/topology.yaml`
3. **Set API URL:** Export `DRIFTCATCHER_API_URL` if not localhost
4. **Start Dashboard:** Run `./start.sh` or `docker-compose up -d`
5. **Trigger Events:** Start simulation in UI
6. **Monitor Approvals:** Review pending actions
7. **Analyze Decisions:** Use Decision Inspector panel

## Future Roadmap

- [ ] Multi-model ensemble for drift detection
- [ ] Real-time PCAP integration
- [ ] Advanced actions (firewall rules, VLAN isolation)
- [ ] Threat intelligence integration (MISP, STIX/TAXII)
- [ ] Policy engine with user-defined rules
- [ ] Multi-tenancy support
- [ ] Federated learning across deployments
- [ ] Automated retraining for low-risk zones

## Key Metrics

**Operational:**
- Events processed per second
- Attack detection rate
- False positive rate
- Actions approved vs rejected

**Model Health:**
- Drift detection frequency (PSI scores)
- Model retraining frequency
- Trust level distribution

**Performance:**
- Average decision latency
- Approval response time
- Window flush latency

## Support

- **Issues:** GitHub Issues
- **Discussions:** GitHub Discussions
- **Documentation:** See docs/ directory
- **Architecture Diagrams:** Use Excalidraw with ARCHITECTURE.md

---

**Built with ❤️ for autonomous, trustworthy cyber defense**
