import sys
import os
import io
import sqlite3
import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, render_template, request
import main as main_module
from logs.logger import DB_FILE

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


if __name__ == "__main__":
    app.run(debug=False, port=5000)
