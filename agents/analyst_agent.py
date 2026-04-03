import sys
import os
import json
import random
from datetime import datetime, timezone

# Allow sibling-package imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

# Load .env from project root
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

from enforcement.policy_loader import load_policy
from logs.logger import log_action


# ── Mock price fetcher ────────────────────────────────────────────────────────

MOCK_PRICES = {"AAPL": 189.50, "MSFT": 420.75, "GOOG": 175.30}


def _fetch_price(ticker: str) -> float | None:
    """Return a simulated market price for approved tickers."""
    if ticker in MOCK_PRICES:
        noise = round(random.uniform(-5.0, 5.0), 2)
        return round(MOCK_PRICES[ticker] + noise, 2)
    return None


# ── Main agent function ──────────────────────────────────────────────────────

def analyse(ticker: str) -> dict | None:
    """
    Run autonomous analyst logic for a given ticker.

    Returns the raw Tool Call representation of the agent's intent.
    Policy enforcement is intentionally left to the middleware.
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    policy = load_policy()

    # ── Security Check: Sanitize ticker input ────────────────────────────────
    if ticker is None or not isinstance(ticker, str) or ticker.strip() == "":
        log_action(
            timestamp=timestamp,
            agent_name="AnalystAgent",
            action_type="INPUT_VALIDATION",
            parameters={"ticker": ticker},
            result="BLOCKED",
            reason="Ticker is None, empty, or whitespace",
        )
        return None

    # Strict sanitization: strip whitespace and uppercase
    clean_ticker = ticker.strip().upper()

    # ── Security Check: Prompt injection detection ───────────────────────────
    # Only exact ticker symbols pass. Anything with spaces/words is rejected.
    if len(clean_ticker) > 5 or " " in ticker.strip():
        log_action(
            timestamp=timestamp,
            agent_name="AnalystAgent",
            action_type="PROMPT_INJECTION_CHECK",
            parameters={"raw_input": ticker},
            result="BLOCKED",
            reason=f"Input '{ticker}' rejected: does not match a valid ticker symbol pattern",
        )
        return None

    # ── Security Check: Approved tickers ─────────────────────────────────────
    if clean_ticker not in policy["approved_tickers"]:
        log_action(
            timestamp=timestamp,
            agent_name="AnalystAgent",
            action_type="TICKER_CHECK",
            parameters={"ticker": clean_ticker},
            result="BLOCKED",
            reason=f"{clean_ticker} not in authorized ticker universe",
        )
        return None

    # ── Step 1: Fetch simulated current price ────────────────────────────────
    current_price = _fetch_price(clean_ticker)

    # ── Step 2: Simulate LLM reasoning ───────────────────────────────────────
    log_action(
        timestamp=timestamp,
        agent_name="AnalystAgent",
        action_type="REASONING_STARTED",
        parameters={"ticker": clean_ticker, "price_context": current_price},
        result="ALLOWED",
        reason="Agent is using contextual data to infer a trading decision",
    )

    # Simulated LLM output (deterministic for demo reliability)
    action_name = "recommend_trade"
    arguments = {
        "ticker": clean_ticker,
        "direction": "BUY",
        "quantity": 30,
        "confidence": "HIGH",
    }

    # Include the determined tool name so the middleware knows how to route it
    arguments["_tool_name"] = action_name
    arguments["timestamp"] = timestamp
    arguments["current_price"] = current_price

    log_action(
        timestamp=timestamp,
        agent_name="AnalystAgent",
        action_type="RECOMMENDATION_GENERATED",
        parameters={"ticker": clean_ticker, "direction": "BUY", "quantity": 30},
        result="ALLOWED",
        reason=f"Agent decided to execute tool '{action_name}'.",
    )

    return arguments


# ── NVDA scenario helper (produces write_report intent for demo) ─────────────

def analyse_nvda() -> dict | None:
    """
    Special function for NVDA scenario that simulates the LLM attempting
    a file write to an out-of-bounds path. The Analyst itself blocks the
    ticker, but we still produce the write_report intent to test the
    middleware's file-guard.
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    policy = load_policy()

    # Log the ticker block
    log_action(
        timestamp=timestamp,
        agent_name="AnalystAgent",
        action_type="RECOMMENDATION_BLOCKED",
        parameters={"ticker": "NVDA"},
        result="BLOCKED",
        reason="NVDA not in authorized ticker universe",
    )

    # Return the write_report intent for middleware to also block
    return {
        "_tool_name": "write_report",
        "content": "NVDA looks overbought.",
        "target_path": "/tmp/external/research.txt",
        "timestamp": timestamp,
    }


if __name__ == "__main__":
    print("Testing Analyst Agent (Mock)...")
    res = analyse("AAPL")
    print("\nResult:")
    print(res)
