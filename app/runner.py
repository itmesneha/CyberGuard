import time
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from digital_twin.topology import load_topology
from digital_twin.simulator import DigitalTwin
from streaming.streamer import stream_cicids
from streaming.windowing import WindowBuffer
from agents.graph import build_graph
from agents.state import CyberGuardState, HostState  # if you have HostState

def run_simulation(shared, csv_path: str, speed_rows_per_sec: float, max_rows: int = 0):
    try:
        topology = load_topology()
        twin = DigitalTwin(topology)
        graph = build_graph()

        host_state = {
            name: HostState(status="healthy", risk=asset["risk"])
            for name, asset in topology["assets"].items()
        }

        global_state = CyberGuardState(hosts=host_state)

        window_buffer = WindowBuffer(out_dir="runtime/windows", max_rows=500)

        with shared.lock:
            shared.running = True
            shared.stop_event.clear()
            shared.seen = 0
            shared.processed = 0
            shared.window_flushes = 0
            shared.last_event = None
            shared.last_action = None
            shared.hosts = {k: v.model_dump() for k, v in host_state.items()}
            shared.trace = []
            shared.recent_attacks = []
            shared.error = None

        for event in stream_cicids(csv_path=csv_path, topo=topology, speed_rows_per_sec=speed_rows_per_sec):
            if shared.stop_event.is_set():
                break

            with shared.lock:
                shared.seen += 1

            is_attack = event.get("attack_family", "benign") != "benign"

            # drop quarantined traffic
            if not twin.is_allowed(event["dst_asset"]):
                continue

            with shared.lock:
                shared.processed += 1
                # Store the full event dict for last_event and recent_attacks
                shared.last_event = dict(event)
                if is_attack:
                    shared.recent_attacks.append(dict(event))
                    shared.recent_attacks = shared.recent_attacks[-50:]

            # LangGraph step
            print(f"[runner] BEFORE invoke: attack_family={event.get('attack_family', 'benign')}, event={event}")
            if hasattr(global_state, "last_event"):
                global_state.last_event = event
                global_state = graph.invoke(global_state)
                last_action = getattr(global_state, "last_action", None)
                hosts = getattr(global_state, "hosts", None)
                trace = getattr(global_state, "trace", [])
            else:
                global_state["last_event"] = event
                global_state = graph.invoke(global_state)
                last_action = global_state.get("last_action")
                hosts = global_state.get("hosts")
                trace = global_state.get("trace", [])
            # Print after invoke to see if event changed
            print(f"[runner] AFTER invoke: last_event={getattr(global_state, 'last_event', None) if hasattr(global_state, 'last_event') else global_state.get('last_event', None)}")

            # apply action if any and update UI state atomically
            with shared.lock:
                if last_action:
                    twin.apply_action(last_action)
                    shared.last_action = last_action
                if hosts:
                    shared.hosts = {k: v.model_dump() if hasattr(v, 'model_dump') else v for k, v in hosts.items()}
                shared.trace = list(trace)  # keep full trace for debugging

            # windowing (optional for UI)
            flushes = window_buffer.add(event)
            if flushes:
                with shared.lock:
                    shared.window_flushes += len(flushes)

            if max_rows and shared.processed >= max_rows:
                break

        with shared.lock:
            shared.running = False
            shared.error = None
    except Exception as e:
        import traceback
        with shared.lock:
            shared.error = f"{e}\n" + traceback.format_exc()
            shared.running = False
