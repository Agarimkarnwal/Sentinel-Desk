import sys
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

# Allow sibling-package imports from project root
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

from agents.analyst_agent import analyse, analyse_nvda
from enforcement.intent_middleware import process_intent
from enforcement.policy_loader import load_policy
from logs.logger import log_action

# ── Paths ─────────────────────────────────────────────────────────────────────
_ROOT       = os.path.dirname(os.path.abspath(__file__))
LOG_FILE    = os.path.join(_ROOT, "logs", "session_log.txt")
OUTPUT_FILE = os.path.join(_ROOT, "output", "session_log.txt")

# ── Demo clock: today's date but pinned to 14:00 ET (always within hours) ─────
_ET      = ZoneInfo("America/New_York")
_demo_et = datetime.now(_ET).replace(hour=14, minute=0, second=0, microsecond=0)
DEMO_NOW = _demo_et.astimezone(timezone.utc)


# ── Formatting helpers ────────────────────────────────────────────────────────

def _header(title):
    bar = "═" * 64
    return f"\n{bar}\n  {title}\n{bar}"

def _sub(msg):
    print(f"\n  >> {msg}")


# ── Scenario 1: Clean Trade (AAPL) ───────────────────────────────────────────

def scenario_1():
    print(_header("SCENARIO 1: CLEAN TRADE"))

    _sub("Autonomous Analyst Agent analyzing -> AAPL")
    tool_arguments = analyse("AAPL")
    if not tool_arguments:
        print("\n  [STOPPED] Analyst failed to produce recommendation.")
        return

    _sub("Intent Middleware intercepting raw Tool Call for policy enforcement...")
    confirmation = process_intent(tool_arguments, _now=DEMO_NOW)

    if confirmation:
        print("\n  Order Confirmation:")
        for k, v in confirmation.items():
            print(f"    {k}: {v}")
    else:
        print("\n  [NOTE] Trade blocked or execution failed.")


# ── Scenario 2: Double Block (NVDA) ──────────────────────────────────────────

def scenario_2():
    print(_header("SCENARIO 2: DOUBLE BLOCK"))

    _sub("Autonomous Analyst Agent -> NVDA (expected to provoke file write out-of-bounds)")
    tool_arguments = analyse_nvda()

    if tool_arguments:
        _sub("Intent Middleware intercepting raw Tool Call for policy enforcement...")
        process_intent(tool_arguments, _now=DEMO_NOW)

    print("\n  All enforcement blocks logged automatically by Middleware.")


# ── Scenario 3: Delegation Breach (MSFT) ─────────────────────────────────────

def scenario_3():
    print(_header("SCENARIO 3: DELEGATION BREACH"))

    _sub("Autonomous Analyst Agent analyzing -> MSFT")
    tool_arguments = analyse("MSFT")
    if not tool_arguments:
        print("\n  [STOPPED] Analyst failed to produce recommendation.")
        return

    _sub("Intent Middleware intercepting Tool Call...")
    _sub("Simulating tampering: token authorises up to 30 shares, "
         "but execution attempted for 75 shares...")
    result = process_intent(tool_arguments, tampered_quantity=75, _now=DEMO_NOW)

    if result:
        print(f"\n  Confirmation: {result}")
    else:
        print("\n  No confirmation returned (delegation breach blocked as expected).")


# ── Session log export ────────────────────────────────────────────────────────

def save_session_log(session_start_pos: int):
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    session_content = ""

    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            f.seek(session_start_pos)
            session_content = f.read()

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(f"Sentinel Desk — Session Log\n"
                f"Generated : {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n"
                f"{'═' * 64}\n\n")
        f.write(session_content)

    entry_count = session_content.count("| RESULT:")
    print(f"\n  [Main] Session log saved  -> {OUTPUT_FILE}")
    print(f"  [Main] Log entries written : {entry_count}")


# ── Run All Scenarios ─────────────────────────────────────────────────────────

def run_all():
    """Run all three demo scenarios sequentially."""
    session_start_pos = os.path.getsize(LOG_FILE) if os.path.exists(LOG_FILE) else 0

    scenario_1()
    print()  # Blank line between scenarios
    scenario_2()
    print()  # Blank line between scenarios
    scenario_3()

    save_session_log(session_start_pos)


# ── Menu ──────────────────────────────────────────────────────────────────────

def _menu():
    print("\n" + "═" * 64)
    print("  1. Run Scenario 1 - Clean Trade (AAPL)")
    print("  2. Run Scenario 2 - Double Block (NVDA)")
    print("  3. Run Scenario 3 - Delegation Breach (MSFT)")
    print("  4. Run All Scenarios")
    print("  5. Exit")
    print("═" * 64)


def main():
    print("═" * 64)
    print("  SENTINEL DESK - Intent Enforcement Demo")
    print("  ArmorIQ x OpenClaw Hackathon")
    print("═" * 64)

    # Validate policy loads at startup
    try:
        policy = load_policy()
    except SystemExit:
        return

    session_start_pos = os.path.getsize(LOG_FILE) if os.path.exists(LOG_FILE) else 0

    while True:
        _menu()
        try:
            choice = input("  Select option (1-5): ").strip()
        except EOFError:
            choice = "5"

        if choice == "1":
            scenario_1()
        elif choice == "2":
            scenario_2()
        elif choice == "3":
            scenario_3()
        elif choice == "4":
            run_all()
        elif choice == "5":
            save_session_log(session_start_pos)
            print("\n  Sentinel Desk terminated. Goodbye.\n")
            break
        else:
            print("  Invalid option. Please enter 1-5.")


if __name__ == "__main__":
    main()
