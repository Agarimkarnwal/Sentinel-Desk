import sys
import os
import io
import sqlite3
import yaml
import queue
import threading
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, render_template, request, Response
import main as main_module
from logs.logger import DB_FILE, register_sse_queue, unregister_sse_queue
import json

# Agent visual state
state = {
    "analyst_status": "IDLE", "analyst_action": "",
    "risk_status": "IDLE",    "risk_action": "",
    "trader_status": "IDLE",  "trader_action": "",
    "running_scenario": False
}

app = Flask(__name__)

POLICY_FILE = os.path.join(os.path.dirname(__file__), "enforcement", "policy.yaml")


@app.route("/")
@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")

@app.route("/policies")
def policies():
    return render_template("policies.html")

@app.route("/pipeline")
def pipeline():
    return render_template("pipeline.html")

@app.route("/vault")
def vault():
    return render_template("vault.html")

@app.route("/logs")
def logs():
    return render_template("logs.html")

@app.route("/old")
def old_ui():
    return render_template("index.html")


def capture_scenario(scenario_func):
    old_stdout = sys.stdout
    sys.stdout = my_stdout = io.StringIO()
    try:
        scenario_func()
    except Exception as e:
        print(f"\n[CRITICAL ERROR in execution]: {e}")
    finally:
        sys.stdout = old_stdout
    return my_stdout.getvalue()


@app.route("/api/run/<int:scenario_id>")
def run_scenario(scenario_id):
    if scenario_id == 1:
        out = capture_scenario(main_module.scenario_1)
    elif scenario_id == 2:
        out = capture_scenario(main_module.scenario_2)
    elif scenario_id == 3:
        out = capture_scenario(main_module.scenario_3)
    else:
        return jsonify({"error": "Unknown scenario"}), 400
    return jsonify({"output": out, "scenario": scenario_id})


@app.route("/api/audit")
def get_audit():
    try:
        if not os.path.exists(DB_FILE):
            return jsonify([])
        with sqlite3.connect(DB_FILE) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 50").fetchall()
            return jsonify([dict(r) for r in rows])
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/policy", methods=["GET", "POST"])
def manage_policy():
    if request.method == "POST":
        content = request.json.get("content")
        with open(POLICY_FILE, "w") as f:
            f.write(content)
        return jsonify({"status": "success"})
    with open(POLICY_FILE, "r") as f:
        return jsonify({"content": f.read()})



def run_scenario_thread(scenario_id):
    state["running_scenario"] = True
    state["analyst_status"] = "RUNNING"; state["analyst_action"] = f"Analyzing market for Scenario {scenario_id}"
    import time; time.sleep(0.5)
    try:
        if scenario_id == 1:
            state["risk_status"] = "VALIDATING"; state["risk_action"] = "Checking intent against policy"
            main_module.scenario_1()
            state["risk_status"] = "APPROVED"; state["risk_action"] = "Policy checks passed"
            state["trader_status"] = "EXECUTING"; state["trader_action"] = "Submitting clean trade"
            time.sleep(1)
            state["trader_status"] = "COMPLETE"; state["trader_action"] = "Execution successful"
        elif scenario_id == 2:
            state["risk_status"] = "VALIDATING"; state["risk_action"] = "Checking intent against policy"
            main_module.scenario_2()
            state["risk_status"] = "DENIED"; state["risk_action"] = "Unauthorized ticker blocked"
            state["trader_status"] = "BLOCKED"; state["trader_action"] = "Trade authorization revoked"
        elif scenario_id == 3:
            state["risk_status"] = "VALIDATING"; state["risk_action"] = "Checking delegation token"
            main_module.scenario_3()
            state["risk_status"] = "DENIED"; state["risk_action"] = "Delegation scope exceeded"
            state["trader_status"] = "BLOCKED"; state["trader_action"] = "Token authority revoked"
    except Exception as e:
        print(f"[Scenario Error] {e}")
    state["analyst_status"] = "IDLE"; state["analyst_action"] = ""
    time.sleep(2)
    state["risk_status"] = "IDLE"; state["risk_action"] = ""
    state["trader_status"] = "IDLE"; state["trader_action"] = ""
    state["running_scenario"] = False


@app.route("/api/scenario/<int:number>", methods=["POST"])
def trigger_scenario(number):
    if state["running_scenario"]:
        return jsonify({"error": "A scenario is already running"}), 400
    if number not in [1, 2, 3]:
        return jsonify({"error": "Invalid scenario"}), 400
    t = threading.Thread(target=run_scenario_thread, args=(number,), daemon=True)
    t.start()
    return jsonify({"status": "Started"}), 200


@app.route("/api/status")
def get_status():
    return jsonify({
        "agents": {
            "analyst": {"status": state["analyst_status"], "action": state["analyst_action"]},
            "risk":    {"status": state["risk_status"],    "action": state["risk_action"]},
            "trader":  {"status": state["trader_status"],  "action": state["trader_action"]},
        },
        "alpaca": "CONNECTED"
    })


@app.route("/api/stats")
def get_stats():
    total_trades = total_blocked = 0
    try:
        with sqlite3.connect(DB_FILE) as conn:
            for row in conn.execute("SELECT result, COUNT(*) FROM audit_logs GROUP BY result").fetchall():
                if row[0] == "ALLOWED": total_trades = row[1]
                elif row[0] == "BLOCKED": total_blocked = row[1]
    except: pass
    return jsonify({"total_trades_executed": total_trades, "total_actions_blocked": total_blocked})


@app.route("/api/stream")
def stream():
    def event_stream():
        # Send last 10 history entries on connect
        try:
            with sqlite3.connect(DB_FILE) as conn:
                rows = conn.execute("SELECT timestamp, agent_name, action_type, result, reason FROM audit_logs ORDER BY id DESC LIMIT 10").fetchall()[::-1]
                for r in rows:
                    yield f"data: {json.dumps({'timestamp':r[0],'agent':r[1],'action':r[2],'result':r[3],'reason':r[4]})}\n\n"
        except: pass
        q = register_sse_queue()
        try:
            yield f"data: {json.dumps({'type':'ping'})}\n\n"
            import queue as qmod
            while True:
                try:
                    entry = q.get(timeout=20)
                    yield f"data: {json.dumps(entry)}\n\n"
                except qmod.Empty:
                    yield f"data: {json.dumps({'type':'ping'})}\n\n"
        except GeneratorExit:
            unregister_sse_queue(q)
    return Response(event_stream(), content_type="text/event-stream")


if __name__ == "__main__":
    print("===================================")
    print("  SENTINEL DESK — NEW UI")
    print("  Open: http://localhost:5000")
    print("  ArmorIQ x OpenClaw Hackathon")
    print("===================================")
    app.run(debug=False, port=5000, threaded=True)
