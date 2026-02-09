from agents.state import CyberGuardState

def observe_node(state: CyberGuardState) -> CyberGuardState:
    # last_event already injected
    return state

def think_node(state: CyberGuardState) -> CyberGuardState:
    event = state.last_event
    if not event:
        return state

    # TEMP logic (we’ll replace with LLM later)
    if event["dst_zone"] == "dmz":
        state.last_action = {
            "type": "quarantine_host",
            "target": event["dst_asset"]
        }
    else:
        state.last_action = {
            "type": "monitor"
        }
    return state

def act_node(state: CyberGuardState) -> CyberGuardState:
    return state
