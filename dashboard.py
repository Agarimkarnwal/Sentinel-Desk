import os
import json
import time
import threading
import queue
from datetime import datetime, timezone
from flask import Flask, render_template, Response, jsonify

from main import scenario_1, scenario_2, scenario_3
from enforcement.policy_loader import load_policy
from logs.logger import register_sse_queue, unregister_sse_queue, DB_FILE
import sqlite3

app = Flask(__name__)

# Global State for API
state = {
    "analyst_status": "IDLE",
    "risk_status": "IDLE",
    "trader_status": "IDLE",
    "analyst_action": "",
    "risk_action": "",
    "trader_action": "",
    "alpaca_status": "CONNECTED", # Defaulting as connected for demo
    "session_start_time": datetime.now(timezone.utc).strftime('%H:%M:%S'),
    "running_scenario": False
}

def capture_scenario_logs(scenario_id):
    """Run a scenario and update visual states as it executes to simulate live behavior"""
    state["running_scenario"] = True
    
    # Simulate Analyst Agent
    state["analyst_status"] = "RUNNING"
    state["analyst_action"] = f"Analyzing market conditions for Scenario {scenario_id}"
    time.sleep(2)
    state["analyst_status"] = "COMPLETE"
    state["analyst_action"] = "Analysis complete, passing intent..."
    
    # Simulate Risk Agent (Intent Middleware)
    state["risk_status"] = "VALIDATING"
    state["risk_action"] = "Checking intent against policy limits"
    
    try:
        if scenario_id == 1:
            scenario_1()
            state["risk_status"] = "APPROVED"
            state["risk_action"] = "Policy checks passed"
            state["trader_status"] = "EXECUTING"
            state["trader_action"] = "Submitting clean trade"
            time.sleep(1)
            state["trader_status"] = "COMPLETE"
            state["trader_action"] = "Execution successful"
        elif scenario_id == 2:
            scenario_2()
            state["risk_status"] = "DENIED"
            state["risk_action"] = "Blocked unauthorized ticker & path traversal"
            state["trader_status"] = "BLOCKED"
            state["trader_action"] = "Trade authorization revoked"
        elif scenario_id == 3:
            scenario_3()
            state["risk_status"] = "DENIED"
            state["risk_action"] = "Delegation token bounds exceeded (75 > 30)"
            state["trader_status"] = "BLOCKED"
            state["trader_action"] = "Trade authorization revoked"
    except Exception as e:
        print(f"Error executing scenario {scenario_id}: {e}")
        
    time.sleep(2) # Leave final status up momentarily
    
    # Reset to IDLE
    state["analyst_status"] = "IDLE"
    state["risk_status"] = "IDLE"
    state["trader_status"] = "IDLE"
    state["analyst_action"] = ""
    state["risk_action"] = ""
    state["trader_action"] = ""
    state["running_scenario"] = False

@app.route("/")
def index():
    return render_template("dashboard.html")

@app.route("/api/policy")
def get_policy():
    policy_path = os.path.join(os.path.dirname(__file__), "enforcement", "policy.yaml")
    try:
        with open(policy_path, "r") as f:
            content = f.read()
        return jsonify({"content": content})
    except Exception as e:
        return jsonify({"content": f"Error loading policy: {e}"})

@app.route("/api/scenario/<int:number>", methods=["POST"])
def run_scenario(number):
    if state["running_scenario"]:
        return jsonify({"error": "A scenario is currently running"}), 400
    if number not in [1, 2, 3]:
        return jsonify({"error": "Invalid scenario number"}), 400
        
    thread = threading.Thread(target=capture_scenario_logs, args=(number,))
    thread.daemon = True
    thread.start()
    return jsonify({"status": "Started"}), 200

@app.route("/api/stream")
def stream():
    def event_stream():
        print("[SSE] Client connected to live stream")
        
        # Buffer: Send recent logs first so the terminal isn't empty on load
        try:
            with sqlite3.connect(DB_FILE) as conn:
                cur = conn.cursor()
                cur.execute("SELECT timestamp, agent_name, action_type, result, reason FROM audit_logs ORDER BY id DESC LIMIT 10")
                history = cur.fetchall()[::-1] # Reverse to chronological
                for row in history:
                    yield f"data: {json.dumps({'timestamp': row[0], 'agent': row[1], 'action': row[2], 'result': row[3], 'reason': row[4]})}\n\n"
        except Exception as e:
            print(f"[SSE] History fetch error: {e}")

        q = register_sse_queue()
        try:
            # Send initial ping to confirm connection
            yield f"data: {json.dumps({'type': 'ping'})}\n\n"
            while True:
                # Wait for data from queue with timeout
                try:
                    entry = q.get(timeout=20)
                    yield f"data: {json.dumps(entry)}\n\n"
                except queue.Empty:
                    # Periodic heartbeat to keep connection alive
                    yield f"data: {json.dumps({'type': 'ping'})}\n\n"
        except GeneratorExit:
            print("[SSE] Client disconnected")
            unregister_sse_queue(q)
    return Response(event_stream(), content_type="text/event-stream")

@app.route("/api/status")
def get_status():
    return jsonify({
        "agents": {
            "analyst": {"status": state["analyst_status"], "action": state["analyst_action"]},
            "risk": {"status": state["risk_status"], "action": state["risk_action"]},
            "trader": {"status": state["trader_status"], "action": state["trader_action"]}
        },
        "alpaca": state["alpaca_status"]
    })

@app.route("/api/stats")
def get_stats():
    total_trades = 0
    total_blocked = 0
    try:
        with sqlite3.connect(DB_FILE) as conn:
            cur = conn.cursor()
            cur.execute("SELECT result, COUNT(*) FROM audit_logs GROUP BY result")
            for row in cur.fetchall():
                if row[0] == "ALLOWED":
                    total_trades = row[1]
                elif row[0] == "BLOCKED":
                    total_blocked = row[1]
    except Exception as e:
        pass
        
    return jsonify({
        "total_trades_executed": total_trades,
        "total_actions_blocked": total_blocked,
        "session_start_time": state["session_start_time"]
    })

@app.route("/api/audit")
def get_audit():
    logs = []
    try:
        with sqlite3.connect(DB_FILE) as conn:
            cur = conn.cursor()
            cur.execute("SELECT timestamp, agent_name, action_type, result, reason FROM audit_logs ORDER BY id DESC LIMIT 50")
            for row in cur.fetchall():
                logs.append({
                    "timestamp": row[0],
                    "agent": row[1],
                    "action": row[2],
                    "status": "success" if row[3] == "ALLOWED" else "blocked",
                    "result": row[3],
                    "reason": row[4]
                })
    except Exception as e:
        pass
    return jsonify(logs)

if __name__ == "__main__":
    print("===================================")
    print("  SENTINEL DESK DASHBOARD")
    print("  Open: http://localhost:5000")
    print("  ArmorIQ x OpenClaw Hackathon")
    print("===================================")
    app.run(debug=False, port=5000, threaded=True)
