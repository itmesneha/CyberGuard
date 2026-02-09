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
        # Get model trust for this zone
        trust_info = state.model_trust.get(zone, None)
        trust_level = trust_info.level if trust_info else "high"  # default to high trust if no drift check yet
        
        # Count recent attacks on this host
        recent_attacks_on_host = sum(
            1 for e in state.recent_events[-100:]
            if e.get("dst_asset") == host and e.get("attack_family", "benign") != "benign"
        )

        # Trust-aware decision making
        # Zone criticality: internal > dmz (internal requires higher trust)
        # Trust levels: high, medium, low
        
        if zone == "dmz":
            # DMZ: less critical, can act with medium trust
            if trust_level == "high":
                # High trust: act normally (threshold = 3 attacks)
                if recent_attacks_on_host >= 3:
                    state.last_action = {"type": "quarantine_host", "target": host, "reason": "High trust + 3+ attacks"}
                else:
                    state.last_action = None
            elif trust_level == "medium":
                # Medium trust: require more evidence (threshold = 5 attacks)
                if recent_attacks_on_host >= 5:
                    state.last_action = {"type": "quarantine_host", "target": host, "reason": "Medium trust + 5+ attacks"}
                elif recent_attacks_on_host >= 3:
                    state.last_action = {"type": "monitor", "target": host, "reason": "Medium trust + 3-4 attacks, monitoring"}
                else:
                    state.last_action = None
            else:  # low or unknown trust
                # Low trust: avoid destructive actions, only monitor/escalate
                if recent_attacks_on_host >= 7:
                    state.last_action = {"type": "escalate", "target": host, "reason": "Low trust + 7+ attacks, needs manual review"}
                elif recent_attacks_on_host >= 3:
                    state.last_action = {"type": "monitor", "target": host, "reason": "Low trust, monitoring only"}
                else:
                    state.last_action = None
                    
        elif zone == "internal":
            # Internal: critical zone, requires higher trust threshold
            if trust_level == "high":
                # High trust: act normally but with higher threshold (threshold = 5 attacks)
                if recent_attacks_on_host >= 5:
                    state.last_action = {"type": "isolate_host", "target": host, "reason": "High trust + 5+ attacks on critical zone"}
                elif recent_attacks_on_host >= 3:
                    state.last_action = {"type": "monitor", "target": host, "reason": "High trust + 3-4 attacks, monitoring critical zone"}
                else:
                    state.last_action = None
            elif trust_level == "medium":
                # Medium trust: require significant evidence (threshold = 8 attacks)
                if recent_attacks_on_host >= 8:
                    state.last_action = {"type": "isolate_host", "target": host, "reason": "Medium trust + 8+ attacks on critical zone"}
                elif recent_attacks_on_host >= 5:
                    state.last_action = {"type": "escalate", "target": host, "reason": "Medium trust + 5-7 attacks, escalating"}
                elif recent_attacks_on_host >= 3:
                    state.last_action = {"type": "monitor", "target": host, "reason": "Medium trust, monitoring critical zone"}
                else:
                    state.last_action = None
            else:  # low or unknown trust
                # Low trust on critical zone: never take destructive action
                if recent_attacks_on_host >= 10:
                    state.last_action = {"type": "escalate", "target": host, "reason": "Low trust on CRITICAL zone + 10+ attacks, URGENT manual review"}
                elif recent_attacks_on_host >= 5:
                    state.last_action = {"type": "escalate", "target": host, "reason": "Low trust on critical zone, escalating"}
                elif recent_attacks_on_host >= 3:
                    state.last_action = {"type": "monitor", "target": host, "reason": "Low trust on critical zone, monitoring only"}
                else:
                    state.last_action = None
        else:
            state.last_action = None

    # Mark if action requires human approval
    if state.last_action:
        action_type = state.last_action.get('type', '')
        trust_info = state.model_trust.get(zone, None)
        trust_level = trust_info.level if trust_info else "high"
        
        # All destructive actions require human approval
        if action_type in ['isolate_host', 'quarantine_host']:
            state.last_action['needs_approval'] = True
            state.last_action['approval_reason'] = f"Destructive action requires human approval (zone: {zone}, trust: {trust_level})"
        else:
            state.last_action['needs_approval'] = False
            state.last_action['approval_reason'] = ""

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
    
    # Check if action needs approval
    if state.last_action and state.last_action.get('needs_approval', False):
        # Mark action as pending approval - don't execute yet
        action_msg = f"Action PENDING APPROVAL: {state.last_action}"
    else:
        # Action doesn't need approval or was already approved
        action_msg = f"Action ready: {state.last_action}"
    
    # Only log attacks
    if event and attack != "benign":
        state.trace.append({
            "node": "act",
            "event": event,
            "msg": action_msg,
            "decision": state.last_action
        })
    # No trace truncation; keep full trace
    return state
