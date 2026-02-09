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
        decision_context = getattr(shared, 'decision_context', None)
        decision_history = getattr(shared, 'decision_history', [])
        retraining_jobs = getattr(shared, 'retraining_jobs', {})
        retraining_history = getattr(shared, 'retraining_history', [])
        error = getattr(shared, 'error', None)

    if error:
        st.error(f"Simulation error: {error}")

    m1.metric("Running", "Yes" if running else "No")
    m2.metric("Seen / Processed", f"{seen} / {processed}")
    m3.metric("Window flushes", str(window_flushes))

    # Pending Approvals Panel
    with shared.lock:
        pending_approvals = getattr(shared, 'pending_approvals', [])
    
    if pending_approvals:
        st.markdown("---")
        st.warning(f"⚠️ {len(pending_approvals)} Action(s) Awaiting Human Approval")
        
        for idx, pending in enumerate(pending_approvals):
            action = pending['action']
            event = pending['event']
            
            with st.container():
                st.markdown(f"### 🚨 Approval Request #{idx + 1}")
                
                col1, col2, col3 = st.columns([2, 2, 1])
                with col1:
                    st.metric("Action", action['type'].replace('_', ' ').title())
                    st.caption(f"Target: {action.get('target', 'N/A')}")
                with col2:
                    st.metric("Zone / Trust", f"{pending['zone']} / {pending['trust_level'].upper()}")
                    psi = pending.get('psi')
                    if psi is not None:
                        st.caption(f"PSI: {psi:.4f}")
                with col3:
                    st.metric("Attack", event.get('attack_family', 'unknown'))
                
                st.info(f"**Reason:** {pending.get('approval_reason', 'N/A')}")
                st.caption(f"Timestamp: {pending['timestamp']}")
                st.caption(f"Source: {event.get('src_ip', 'N/A')} → Target: {event.get('dst_asset', 'N/A')}")
                
                # Approval buttons
                col_approve, col_reject, col_spacer = st.columns([1, 1, 3])
                with col_approve:
                    if st.button(f"✅ Approve", key=f"approve_{pending['id']}", use_container_width=True):
                        with shared.lock:
                            shared.approved_actions[pending['id']] = True
                            shared.pending_approvals.remove(pending)
                        st.success(f"Approved {action['type']}")
                        st.rerun()
                with col_reject:
                    if st.button(f"❌ Reject", key=f"reject_{pending['id']}", use_container_width=True):
                        with shared.lock:
                            shared.approved_actions[pending['id']] = False
                            shared.pending_approvals.remove(pending)
                        st.info(f"Rejected {action['type']}")
                        st.rerun()
                
                st.markdown("---")

    # Model Retraining Panel
    if retraining_jobs or retraining_history:
        st.markdown("---")
        st.subheader("🤖 Model Retraining - Digital Twin Agent")
        
        # Active retraining jobs
        if retraining_jobs:
            st.info(f"🔄 {len(retraining_jobs)} Active Retraining Job(s)")
            for zone, job in retraining_jobs.items():
                with st.container():
                    col1, col2, col3 = st.columns([2, 2, 1])
                    with col1:
                        st.metric("Zone", zone)
                        st.caption(f"Job ID: {job.get('job_id', 'N/A')[:8]}...")
                    with col2:
                        status = job.get('status', 'unknown')
                        status_emoji = {"analyzing": "🔍", "retraining": "🔄", "completed": "✅", "failed": "❌"}.get(status, "⚪")
                        st.metric("Status", f"{status_emoji} {status.upper()}")
                        st.caption(f"Started: {job.get('started_at', 'N/A')}")
                    with col3:
                        psi = job.get('psi', 0)
                        st.metric("PSI", f"{psi:.4f}")
                    st.progress(0.5 if status == 'analyzing' else 0.8 if status == 'retraining' else 1.0)
                    st.markdown("---")
        
        # Retraining history
        if retraining_history:
            with st.expander("📋 Retraining History", expanded=False):
                history_rows = []
                for record in retraining_history[-10:]:  # Show last 10
                    history_rows.append({
                        "Zone": record.get('zone', 'N/A'),
                        "Started": record.get('started_at', 'N/A'),
                        "Completed": record.get('completed_at', 'N/A'),
                        "Status": record.get('status', 'unknown'),
                        "Retrained": "✅" if record.get('retraining_completed', False) else "❌",
                        "PSI": f"{record.get('psi', 0):.4f}"
                    })
                if history_rows:
                    st.dataframe(pd.DataFrame(history_rows), use_container_width=True, hide_index=True)

    # Decision Inspector Panel - only show when significant action is taken
    if decision_context:
        st.markdown("---")
        with st.expander("🔍 Decision Inspector - Last Significant Action", expanded=True):
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("Action Type", decision_context['action']['type'].replace('_', ' ').title())
            with col2:
                st.metric("Trust Level", decision_context['trust_level'].upper())
            with col3:
                psi_val = decision_context.get('psi')
                st.metric("PSI Score", f"{psi_val:.4f}" if psi_val is not None else "N/A")
            
            inspector_left, inspector_right = st.columns([1, 1])
            
            with inspector_left:
                st.subheader("📋 Event Details")
                event_details = {
                    'Attack Type': decision_context['event'].get('attack_family', 'unknown'),
                    'Source IP': decision_context['event'].get('src_ip', 'N/A'),
                    'Target Host': decision_context['event'].get('dst_asset', 'N/A'),
                    'Zone': decision_context['zone'],
                    'Timestamp': decision_context['timestamp']
                }
                for key, val in event_details.items():
                    st.text(f"{key}: {val}")
                
                st.subheader("🎯 Policy Rule Fired")
                st.info(decision_context.get('policy_rule', 'No policy rule specified'))
                
                st.subheader("📊 Decision Context")
                st.text(f"Recent attacks on host: {decision_context['attack_count']}")
                st.text(f"Zone: {decision_context['zone']}")
                st.text(f"Trust Level: {decision_context['trust_level']}")
                if psi_val is not None:
                    st.text(f"Model Drift (PSI): {psi_val:.4f}")
            
            with inspector_right:
                st.subheader("📈 Decision Timeline")
                if decision_context.get('trace'):
                    timeline_rows = []
                    for i, t in enumerate(decision_context['trace']):
                        node = t.get('node', '').title()
                        event = t.get('event', {})
                        msg = t.get('msg', '')
                        decision = t.get('decision')
                        
                        if node == 'Observe':
                            desc = f"Observed attack: {event.get('attack_family', 'unknown')}"
                        elif node == 'Think':
                            if decision:
                                desc = f"Decision: {decision.get('type', 'unknown')}"
                            else:
                                desc = "Analyzing..."
                        elif node == 'Act':
                            desc = msg or "Action executed"
                        else:
                            desc = msg or "Processing"
                        
                        timeline_rows.append({
                            "Step": i + 1,
                            "Node": node,
                            "Description": desc
                        })
                    st.dataframe(pd.DataFrame(timeline_rows), use_container_width=True, hide_index=True)
                else:
                    st.caption("No trace available")
                
                st.subheader("🖥️ Host States")
                if decision_context.get('hosts_snapshot'):
                    host_rows = []
                    for name, info in decision_context['hosts_snapshot'].items():
                        host_rows.append({"Host": name, "Status": info.get('status', 'unknown'), "Risk": info.get('risk', 'unknown')})
                    st.dataframe(pd.DataFrame(host_rows), use_container_width=True, hide_index=True)
                else:
                    st.caption("No host state available")
            
            # Decision History
            st.subheader("📜 Recent Decision History")
            if decision_history:
                history_rows = []
                for d in reversed(decision_history[-10:]):  # show last 10, most recent first
                    history_rows.append({
                        "Timestamp": d['timestamp'],
                        "Action": d['action']['type'].replace('_', ' ').title(),
                        "Target": d['action'].get('target', 'N/A'),
                        "Attack": d['event'].get('attack_family', 'unknown'),
                        "Zone": d['zone'],
                        "Trust": d['trust_level'],
                        "PSI": f"{d['psi']:.4f}" if d.get('psi') is not None else "N/A"
                    })
                st.dataframe(pd.DataFrame(history_rows), use_container_width=True, hide_index=True)
            else:
                st.caption("No decision history yet")
        
        st.markdown("---")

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
                            reason = decision.get('reason', '')
                            summary = f"Decision: {action_type.replace('_', ' ')} {action_target} for attack {attack} from {src_ip} to {dst_asset} ({dst_zone})"
                            if reason:
                                summary += f" — Reason: {reason}"
                        else:
                            summary = f"Attack detected: {attack} from {src_ip} to {dst_asset} ({dst_zone}) — No action taken yet"
                        summary_rows.append({"Node": node, "Summary": summary})
                    elif node == 'act':
                        if decision and decision.get('type'):
                            action_type = decision['type']
                            action_target = decision.get('target', '')
                            reason = decision.get('reason', '')
                            status = decision.get('status', '')
                            
                            # Check if action is pending approval
                            if status == 'pending_approval':
                                summary = f"⏳ PENDING APPROVAL: {action_type.replace('_', ' ')} {action_target}"
                            elif status == 'rejected':
                                summary = f"❌ REJECTED: {action_type.replace('_', ' ')} {action_target}"
                            else:
                                summary = f"Action executed: {action_type.replace('_', ' ')} {action_target}"
                            
                            if reason:
                                summary += f" — {reason}"
                        elif 'quarantine' in msg or 'isolate' in msg:
                            summary = msg.capitalize()
                        elif 'pending approval' in msg:
                            summary = msg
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
