import threading
import streamlit as st
import pandas as pd
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))

try:
    from runtime import SharedRuntime
    from runner import run_simulation
except Exception as e:
    st.error(f"Import error: {e}")
    st.stop()

try:
    st.set_page_config(page_title="CyberGuard", layout="wide")

    # shared runtime singleton
    if "shared" not in st.session_state:
        st.session_state.shared = SharedRuntime()

    shared = st.session_state.shared

    st.title("CyberGuard — Live Agent Decision Dashboard")

    # Controls
    with st.sidebar:
        st.header("Controls")

        csv_path = st.text_input(
            "CSV path",
            value="data/raw/Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv"
        )
        speed = st.number_input("Speed (rows/sec, 0 = max)", min_value=0.0, value=0.0, step=10.0)
        max_rows = st.number_input("Stop after processed rows (0 = no limit)", min_value=0, value=0, step=100)

        colA, colB = st.columns(2)
        with colA:
            start = st.button("▶ Start", use_container_width=True, disabled=shared.running)
        with colB:
            stop = st.button("■ Stop", use_container_width=True, disabled=not shared.running)

        if start:
            t = threading.Thread(
                target=run_simulation,
                args=(shared, csv_path, speed, max_rows),
                daemon=True
            )
            t.start()

        if stop:
            shared.stop_event.set()

    # Live metrics
    m1, m2, m3 = st.columns(3)
    with shared.lock:
        running = shared.running
        seen = shared.seen
        processed = shared.processed
        window_flushes = shared.window_flushes
        last_event = shared.last_event
        last_action = shared.last_action
        hosts = shared.hosts
        trace = shared.trace
        recent_attacks = shared.recent_attacks
        error = getattr(shared, 'error', None)

    if error:
        st.error(f"Simulation error: {error}")

    m1.metric("Running", "Yes" if running else "No")
    m2.metric("Seen / Processed", f"{seen} / {processed}")
    m3.metric("Window flushes", str(window_flushes))

    left, right = st.columns([1, 1])

    with left:
        st.subheader("Last Event")
        st.json(last_event or {})

        st.subheader("Last Action")
        st.json(last_action or {})

        st.subheader("Recent Attacks (last 50)")
        if recent_attacks:
            st.dataframe(pd.DataFrame(recent_attacks))
        else:
            st.caption("No attacks seen yet.")

    with right:
        st.subheader("Host Status")
        if hosts:
            host_rows = []
            for name, info in hosts.items():
                host_rows.append({"host": name, **info})
            st.dataframe(pd.DataFrame(host_rows))
        else:
            st.caption("No host state yet.")

        st.subheader("LangGraph Trace (last 50)")
        if trace:
            st.dataframe(pd.DataFrame(trace))
        else:
            st.caption("Trace will appear after first events.")

    # auto-refresh without hammering CPU
    st.caption("Tip: keep this tab open while the runner is streaming.")
    # st.rerun()  # Disabled to prevent infinite rerun loop

except Exception as e:
    st.error(f"Application error: {e}")
    import traceback
    st.code(traceback.format_exc())
