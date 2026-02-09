from digital_twin.topology import load_topology
from streaming.streamer import stream_cicids
from streaming.windowing import WindowBuffer
from digital_twin.simulator import DigitalTwin
from agents.graph import build_graph
from agents.state import CyberGuardState, HostState

def main():
    print("Starting CyberGuard…")

    # 1. Load the world
    topology = load_topology()

    twin = DigitalTwin(topology)

    graph = build_graph()

    host_state = {
        name: HostState(
            status="healthy",
            risk=asset["risk"]
        )
        for name, asset in topology["assets"].items()
    }


    # 2. Create buffers
    window_buffer = WindowBuffer(
        out_dir="runtime/windows",
        max_rows=500
    )

    seen_counter = 0
    processed_counter = 0
    global_state = {
        "hosts": host_state,
        "last_event": None,
        "model_trust": {},
        "recent_events": []
    }

    # 3. Start streaming
    for event in stream_cicids(
        csv_path="data/raw/Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv",
        topo=topology,
        speed_rows_per_sec=500
    ):
        seen_counter += 1
        is_attack = event.get("attack_family", "benign") != "benign"

        # Drop traffic if host is quarantined
        if not twin.is_allowed(event["dst_asset"]):
            if is_attack:
                print(f"[DROP] attack traffic to {event['dst_asset']} (already quarantined)")
            continue

        processed_counter += 1

        # Only log attacks (not benign)
        if is_attack:
            print(
                f"[SEEN: {seen_counter}] [PROCESSED: {processed_counter}] "
                f"[ATTACK] {event['attack_family']} → {event['dst_zone']} / {event['dst_asset']}"
            )

        # LangGraph step (persistent state)
        global_state["last_event"] = event
        global_state = graph.invoke(global_state)

        if global_state["last_action"]:
            if is_attack:
                print(f"[ACTION] {global_state['last_action']}")
            twin.apply_action(global_state["last_action"])

        host_state = global_state["hosts"]

        # Windowing
        flushes = window_buffer.add(event)
        for f in flushes:
            print(f"[WINDOW FLUSHED] {f['zone']} / {f['asset']} ({f['n_rows']} rows)")



    print("Stream ended.")

if __name__ == "__main__":
    main()