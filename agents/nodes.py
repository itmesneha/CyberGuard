from agents.state import CyberGuardState

def observe_node(state: CyberGuardState) -> CyberGuardState:
    state.trace.append({"node": "observe", "msg": "Observed last_event"})
    if len(state.trace) > 200:
        state.trace = state.trace[-200:]
    return state

def think_node(state: CyberGuardState) -> CyberGuardState:

    event = state.last_event
    if not event:
        state.last_action = None
        return state

    host = event.get("dst_asset")
    if not host or host not in state.hosts:
        state.last_action = None
        return state

    # already acted on this host
    if state.hosts[host].status != "healthy":
        state.last_action = None
        return state

    # keep recent events bounded
    state.recent_events.append(event)
    if len(state.recent_events) > 300:
        state.recent_events = state.recent_events[-300:]

    attack = event.get("attack_family", "benign")
    zone = event.get("dst_zone", "")

    if attack == "benign":
        state.last_action = None
        return state

    recent_attacks_on_host = sum(
        1 for e in state.recent_events[-100:]
        if e.get("dst_asset") == host and e.get("attack_family", "benign") != "benign"
    )

    if recent_attacks_on_host < 3:
        state.last_action = None
        return state

    if zone == "dmz":
        state.last_action = {"type": "quarantine_host", "target": host}
    elif zone == "internal":
        state.last_action = {"type": "isolate_host", "target": host}
    else:
        state.last_action = None

    state.trace.append({
        "node": "think",
        "event": {
            "attack_family": attack,
            "dst_zone": zone,
            "dst_asset": host,
        },
        "decision": state.last_action
    })

    if len(state.trace) > 200:
        state.trace = state.trace[-200:]

    return state

def act_node(state: CyberGuardState) -> CyberGuardState:
    state.trace.append({"node": "act", "msg": f"Action ready: {state.last_action}"})
    if len(state.trace) > 200:
        state.trace = state.trace[-200:]
    return state
