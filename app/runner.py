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
from tools.driftcatcher_client import DriftCatcherClient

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
        drift_client = DriftCatcherClient()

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
            shared.model_trust = {}
            shared.drift_checks = []
            shared.decision_context = None
            shared.decision_history = []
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

            # apply action if any and update UI state atomically
            with shared.lock:
                if last_action:
                    action_type = last_action.get('type', '')
                    needs_approval = last_action.get('needs_approval', False)
                    action_id = f"{time.time()}_{action_type}_{last_action.get('target', '')}"
                    
                    if needs_approval:
                        # Check if already approved/rejected
                        if action_id in shared.approved_actions:
                            if shared.approved_actions[action_id]:
                                # Approved - execute action
                                twin.apply_action(last_action)
                                shared.last_action = last_action
                                print(f"[APPROVAL] Action {action_id} APPROVED and EXECUTED")
                            else:
                                # Rejected - don't execute
                                shared.last_action = {**last_action, 'status': 'rejected'}
                                print(f"[APPROVAL] Action {action_id} REJECTED")
                            # Remove from approved_actions after handling
                            del shared.approved_actions[action_id]
                        else:
                            # Needs approval - add to pending
                            pending_action = {
                                'id': action_id,
                                'action': dict(last_action),
                                'event': dict(event),
                                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                                'zone': event.get('dst_zone', ''),
                                'trust_level': shared.model_trust.get(event.get('dst_zone', ''), {}).get('level', 'unknown'),
                                'psi': shared.model_trust.get(event.get('dst_zone', ''), {}).get('psi'),
                                'approval_reason': last_action.get('approval_reason', '')
                            }
                            # Only add if not already pending
                            if not any(p['id'] == action_id for p in shared.pending_approvals):
                                shared.pending_approvals.append(pending_action)
                                print(f"[APPROVAL] Action {action_id} added to pending approvals")
                            shared.last_action = {**last_action, 'status': 'pending_approval'}
                    else:
                        # No approval needed - execute immediately
                        twin.apply_action(last_action)
                        shared.last_action = last_action
                    
                    # Check if this is a significant action (not just monitor or None)
                    action_type = last_action.get('type', '')
                    if action_type in ['quarantine_host', 'isolate_host', 'escalate']:
                        # Capture decision context for Decision Inspector
                        zone = event.get('dst_zone', '')
                        trust_info = shared.model_trust.get(zone, {})
                        
                        # Build policy rule explanation
                        attack_count = sum(
                            1 for e in getattr(global_state, 'recent_events', [])[-100:]
                            if e.get("dst_asset") == event.get("dst_asset") and e.get("attack_family", "benign") != "benign"
                        )
                        trust_level = trust_info.get('level', 'high')
                        psi = trust_info.get('psi')
                        
                        # Get the last few trace entries for this decision
                        decision_trace = [t for t in trace[-10:] if t.get('node') in ['observe', 'think', 'act']]
                        
                        shared.decision_context = {
                            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                            'event': dict(event),
                            'action': dict(last_action),
                            'zone': zone,
                            'trust_level': trust_level,
                            'psi': psi,
                            'attack_count': attack_count,
                            'policy_rule': last_action.get('reason', ''),
                            'trace': decision_trace,
                            'hosts_snapshot': {k: v.model_dump() if hasattr(v, 'model_dump') else v for k, v in hosts.items()} if hosts else {}
                        }
                        
                        # Add to decision history
                        shared.decision_history.append(shared.decision_context)
                        shared.decision_history = shared.decision_history[-20:]  # keep last 20
                
                if hosts:
                    shared.hosts = {k: v.model_dump() if hasattr(v, 'model_dump') else v for k, v in hosts.items()}
                shared.trace = list(trace)  # keep full trace for debugging

            # windowing (optional for UI)
            flushes = window_buffer.add(event)
            if flushes:
                with shared.lock:
                    shared.window_flushes += len(flushes)
                
                # Check drift for each flushed window
                for flush in flushes:
                    zone = flush['zone']
                    csv_path = flush['csv_path']
                    n_rows = flush['n_rows']
                    
                    # Call DriftCatcher API
                    print(f"[DRIFT] Checking drift for {zone} with {n_rows} rows from {csv_path}")
                    drift_result = drift_client.check_drift(csv_path)
                    
                    if drift_result:
                        print(f"[DRIFT] API response: {drift_result}")
                        
                        # Parse the actual API response format
                        drift_results = drift_result.get('drift_results', {})
                        psi = drift_results.get('overall_psi')
                        n_drifted = drift_results.get('n_drifted_features', 0)
                        total_features = drift_results.get('total_features', 0)
                        drifted_features = drift_results.get('drifted_features', [])
                        
                        # Create decision based on PSI threshold and number of drifted features
                        # PSI < 0.1: no drift (high trust)
                        # 0.1 <= PSI < 0.25: moderate drift (monitor)
                        # PSI >= 0.25: high drift (retrain)
                        if psi is not None:
                            if psi < 0.1:
                                decision = 'monitor'
                                trust_level = 'high'
                                notes = f'Low drift detected. {n_drifted}/{total_features} features drifted.'
                            elif psi < 0.25:
                                decision = 'monitor'
                                trust_level = 'medium'
                                notes = f'Moderate drift detected. {n_drifted}/{total_features} features drifted.'
                            else:
                                decision = 'retrain'
                                trust_level = 'low'
                                top_drifted = ', '.join([f"{feat}({val:.3f})" for feat, val in drifted_features[:3]])
                                notes = f'High drift! {n_drifted}/{total_features} features drifted. Top: {top_drifted}'
                        else:
                            decision = 'unknown'
                            trust_level = 'unknown'
                            notes = 'No PSI value returned from API'
                        
                        print(f"[DRIFT] Zone: {zone}, PSI: {psi}, Decision: {decision}, Trust: {trust_level}")
                        
                        with shared.lock:
                            shared.model_trust[zone] = {
                                'level': trust_level,
                                'psi': psi,
                                'decision': decision,
                                'notes': notes,
                                'last_checked': time.strftime('%Y-%m-%d %H:%M:%S'),
                                'window_rows': n_rows
                            }
                            
                            # Add to drift check history
                            shared.drift_checks.append({
                                'zone': zone,
                                'psi': psi,
                                'decision': decision,
                                'notes': notes,
                                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                                'window_rows': n_rows
                            })
                            # Keep only last 50 drift checks
                            shared.drift_checks = shared.drift_checks[-50:]
                        
                        # Update global_state.model_trust and add trace entry
                        if hasattr(global_state, 'model_trust'):
                            from agents.state import ModelTrust
                            global_state.model_trust[zone] = ModelTrust(
                                level=trust_level,
                                last_checked=time.strftime('%Y-%m-%d %H:%M:%S'),
                                reason=f"PSI: {psi}, Decision: {decision}, {notes}"
                            )
                        
                        # Add trace entry for drift check
                        trace_entry = {
                            'node': 'drift_check',
                            'zone': zone,
                            'psi': psi,
                            'decision': decision,
                            'trust_level': trust_level,
                            'notes': notes,
                            'window_rows': n_rows
                        }
                        if hasattr(global_state, 'trace'):
                            global_state.trace.append(trace_entry)
                        
                        with shared.lock:
                            shared.trace = list(getattr(global_state, 'trace', []))
                        
                        # Trigger digital twin agent if drift is significant and no job running
                        if psi >= 0.1 and zone not in shared.retraining_jobs:
                            print(f"[RETRAINING] Triggering digital twin analysis for {zone} (PSI={psi:.4f})")
                            job_response = drift_client.start_digital_twin_analysis(csv_path, zone)
                            if job_response:
                                job_id = job_response.get('job_id')
                                if job_id:
                                    with shared.lock:
                                        shared.retraining_jobs[zone] = {
                                            'job_id': job_id,
                                            'status': 'analyzing',
                                            'zone': zone,
                                            'psi': psi,
                                            'started_at': time.strftime('%Y-%m-%d %H:%M:%S'),
                                            'csv_path': csv_path
                                        }
                                    print(f"[RETRAINING] Started job {job_id} for {zone}")
                                else:
                                    print(f"[RETRAINING] No job_id in response: {job_response}")
                            else:
                                print(f"[RETRAINING] Failed to start digital twin analysis for {zone}")
                    else:
                        print(f"[DRIFT] No response from DriftCatcher API for {zone}")
            
            # Poll retraining job statuses
            zones_to_check = list(shared.retraining_jobs.keys())
            for zone in zones_to_check:
                job_info = shared.retraining_jobs[zone]
                job_id = job_info['job_id']
                
                job_status = drift_client.get_digital_twin_status(job_id)
                if job_status:
                    status = job_status.get('status', 'unknown')
                    with shared.lock:
                        shared.retraining_jobs[zone]['status'] = status
                        shared.retraining_jobs[zone]['last_updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
                    
                    # If completed, update trust and move to history
                    if status in ['completed', 'failed']:
                        recommendation = job_status.get('recommendation', {})
                        retraining_done = job_status.get('retraining_completed', False)
                        
                        print(f"[RETRAINING] Job {job_id} for {zone}: {status}")
                        if retraining_done:
                            print(f"[RETRAINING] Retraining completed for {zone}, resetting trust to HIGH")
                            # Reset trust to high after successful retraining
                            with shared.lock:
                                shared.model_trust[zone] = {
                                    'level': 'high',
                                    'psi': 0.0,
                                    'decision': 'retrained',
                                    'notes': 'Model retrained successfully',
                                    'last_checked': time.strftime('%Y-%m-%d %H:%M:%S'),
                                    'window_rows': 0
                                }
                        
                        # Move to history
                        with shared.lock:
                            job_record = dict(shared.retraining_jobs[zone])
                            job_record['completed_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
                            job_record['recommendation'] = recommendation
                            job_record['retraining_completed'] = retraining_done
                            shared.retraining_history.append(job_record)
                            shared.retraining_history = shared.retraining_history[-20:]  # Keep last 20
                            del shared.retraining_jobs[zone]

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
