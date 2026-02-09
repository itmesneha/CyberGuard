from agents.state import CyberGuardState

def observe_node(state: CyberGuardState) -> CyberGuardState:
    import copy
    event = copy.deepcopy(state.last_event)
    attack = event.get("attack_family", "benign") if event else "benign"
    # Only log attacks
    if event and attack != "benign":
        state.trace.append({
            "node": "observe",
            "event": event,
            "msg": "Observed attack event"
        })
    # No trace truncation; keep full trace
    # Do NOT modify state.last_event here!
    return state

def think_node(state: CyberGuardState) -> CyberGuardState:
    import json
    import os

    event = state.last_event
    # Removed debug print
    if not event:
        state.last_action = None
        print("[think_node] No event, skipping trace append.")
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

    # Debug print to check what is being logged in the trace
    # Removed debug print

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
    else:
        recent_attacks_on_host = sum(
            1 for e in state.recent_events[-100:]
            if e.get("dst_asset") == host and e.get("attack_family", "benign") != "benign"
        )

        if recent_attacks_on_host < 3:
            state.last_action = None
        else:
            if zone == "dmz":
                state.last_action = {"type": "quarantine_host", "target": host}
            elif zone == "internal":
                state.last_action = {"type": "isolate_host", "target": host}
            else:
                state.last_action = None


    # Write the trace using the same event and action as Last Action / Recent Attacks
    # Deep copy the event to avoid accidental mutation
    import copy
    full_event = copy.deepcopy(state.last_event)
    attack = full_event.get("attack_family", "benign") if full_event else "benign"
    if full_event and attack != "benign":
        state.trace.append({
            "node": "think",
            "event": full_event,
            "decision": state.last_action
        })

    # Removed writing full trace to file for performance

    # No trace truncation; keep full trace

    return state

def act_node(state: CyberGuardState) -> CyberGuardState:
    import copy
    event = copy.deepcopy(state.last_event)
    attack = event.get("attack_family", "benign") if event else "benign"
    # Only log attacks
    if event and attack != "benign":
        state.trace.append({
            "node": "act",
            "event": event,
            "msg": f"Action ready: {state.last_action}",
            "decision": state.last_action
        })
    # No trace truncation; keep full trace
    return state
