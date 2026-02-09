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

    # Manual refresh button
    st.button("🔄 Refresh panels", on_click=lambda: None)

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
        model_trust = getattr(shared, 'model_trust', {})
        drift_checks = getattr(shared, 'drift_checks', [])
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
        
        st.subheader("Drift Check History (last 50)")
        if drift_checks:
            st.dataframe(pd.DataFrame(drift_checks), use_container_width=True)
        else:
            st.caption("No drift checks yet.")

    with right:
        st.subheader("Host Status")
        if hosts:
            host_rows = []
            for name, info in hosts.items():
                host_rows.append({"host": name, **info})
            st.dataframe(pd.DataFrame(host_rows))
        else:
            st.caption("No host state yet.")

        st.subheader("Model Trust & Drift (per Zone)")
        if model_trust:
            trust_rows = []
            for zone, info in model_trust.items():
                trust_rows.append({
                    "Zone": zone,
                    "Trust Level": info.get('level', 'unknown'),
                    "PSI": f"{info.get('psi', 0):.4f}" if info.get('psi') is not None else "N/A",
                    "Decision": info.get('decision', 'unknown'),
                    "Last Checked": info.get('last_checked', ''),
                    "Window Rows": info.get('window_rows', 0)
                })
            st.dataframe(pd.DataFrame(trust_rows), use_container_width=True)
        else:
            st.caption("No drift checks yet.")

        st.subheader("LangGraph Trace (only non-benign attacks)")
        if trace:
            # Show all node steps for attack events, with clear descriptions
            summary_rows = []
            for t in trace:
                node = t.get('node', '').lower()
                
                # Handle drift_check nodes separately first
                if node == 'drift_check':
                    zone = t.get('zone', '')
                    psi = t.get('psi')
                    drift_decision = t.get('decision', 'monitor')
                    trust_level = t.get('trust_level', 'unknown')
                    drift_notes = t.get('notes', '')
                    window_rows = t.get('window_rows', 0)
                    if psi is not None:
                        summary = f"Drift Check [{zone}]: PSI={psi:.4f}, Decision={drift_decision}, Trust={trust_level}, Rows={window_rows}"
                    else:
                        summary = f"Drift Check [{zone}]: PSI=N/A, Decision={drift_decision}, Trust={trust_level}, Rows={window_rows}"
                    if drift_notes:
                        summary += f" — {drift_notes}"
                    summary_rows.append({"Node": node, "Summary": summary})
                    continue
                
                # Handle attack-related nodes
                event = t.get('event', {})
                decision = t.get('decision')
                msg = t.get('msg', '').lower()
                attack = event.get('attack_family', 'benign').lower()
                src_ip = event.get('src_ip', '')
                dst_ip = event.get('dst_ip', '')
                dst_asset = event.get('dst_asset', '')
                dst_zone = event.get('dst_zone', '')
                
                # Only show for attacks
                if attack != 'benign':
                    if node == 'think':
                        if decision and decision.get('type'):
                            action_type = decision['type']
                            action_target = decision.get('target', '')
                            summary = f"Decision: {action_type.replace('_', ' ')} {action_target} for attack {attack} from {src_ip} to {dst_asset} ({dst_zone})"
                        else:
                            summary = f"Attack detected: {attack} from {src_ip} to {dst_asset} ({dst_zone}) — No action taken yet"
                        summary_rows.append({"Node": node, "Summary": summary})
                    elif node == 'act':
                        if decision and decision.get('type'):
                            action_type = decision['type']
                            action_target = decision.get('target', '')
                            summary = f"Action executed: {action_type.replace('_', ' ')} {action_target}"
                        elif 'quarantine' in msg or 'isolate' in msg:
                            summary = msg.capitalize()
                        else:
                            summary = "Action node: No action executed"
                        summary_rows.append({"Node": node, "Summary": summary})
                    elif node == 'observe':
                        summary = f"Observed attack event: {attack} from {src_ip} to {dst_asset} ({dst_zone})"
                        summary_rows.append({"Node": node, "Summary": summary})
            
            if summary_rows:
                st.dataframe(
                    pd.DataFrame(summary_rows),
                    use_container_width=True,
                    height=400
                )
            else:
                st.caption("No relevant trace entries yet.")
        else:
            st.caption("Trace will appear after first events.")

    # auto-refresh without hammering CPU
    st.caption("Tip: keep this tab open while the runner is streaming.")
    # st.rerun()  # Disabled to prevent infinite rerun loop

except Exception as e:
    st.error(f"Application error: {e}")
    import traceback
    st.code(traceback.format_exc())
