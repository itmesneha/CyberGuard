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
        name: HostState(status="healthy")
        for name in topology["assets"].keys()
    }


    # 2. Create buffers
    window_buffer = WindowBuffer(
        out_dir="runtime/windows",
        max_rows=500
    )

    runtime_counter = 0
    # 3. Start streaming
    for event in stream_cicids(
        csv_path="data/raw/Monday-WorkingHours.pcap_ISCX.csv",
        topo=topology,
        speed_rows_per_sec=20
    ):
        # This is your “heartbeat”
        print(
            f"[COUNTER]: {runtime_counter} [EVENT] {event['attack_family']} → "
            f"{event['dst_zone']} / {event['dst_asset']}"
        )

        # Drop traffic if host is quarantined
        if not twin.is_allowed(event["dst_asset"]):
            print(f"[DROP] traffic to {event['dst_asset']} (quarantined)")
            continue
        
        
        # # Demo: after 50 events, quarantine the DMZ server
        # if runtime_counter == 50:
        #     action = {
        #         "type": "quarantine_host",
        #         "target": "WebServer_1"
        #     }
        #     print(f"[ACTION] {action}")
        #     twin.apply_action(action)
        #     runtime_counter = 0

        state = CyberGuardState(
            host_state=host_state,
            last_event=event
        )

        result = graph.invoke(state)

        if result.last_action:
            print(f"[ACTION] {result.last_action}")
            twin.apply_action(result.last_action)

        host_state = result.host_state


        runtime_counter += 1

        # 4. Add to window buffer
        flushes = window_buffer.add(event)

        # 5. Handle flushed windows
        for f in flushes:
            print(
                f"[WINDOW FLUSHED] "
                f"{f['zone']} / {f['asset']} "
                f"({f['n_rows']} rows)"
            )

            # Later:
            # drift_result = driftcatcher.check_drift(...)
            # update agent state

    print("Stream ended.")

if __name__ == "__main__":
    main()
