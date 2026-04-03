import sys
import os
import uuid
from datetime import datetime, timezone

# Allow sibling-package imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

# Load .env from project root
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

from logs.logger import log_action


# ── Used token tracking (replay prevention) ──────────────────────────────────

_used_tokens = set()


# ── Main agent function ───────────────────────────────────────────────────────

def execute(token: dict, original_quantity: int,
            original_ticker: str = None, original_direction: str = None) -> dict | None:
    """
    Execute a mock paper trade after validating the token.

    Parameters
    ----------
    token               : dict issued by risk_agent.evaluate()
    original_quantity   : the quantity value from the original recommendation,
                          used to detect tampering
    original_ticker     : optional ticker from original recommendation for cross-check
    original_direction  : optional direction from original recommendation for cross-check

    Returns
    -------
    Order confirmation dict if execution succeeds, None if blocked.
    """
    now_utc   = datetime.now(timezone.utc)
    timestamp = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    # ── Check 1: Token expiry ─────────────────────────────────────────────────
    try:
        expires_at = datetime.fromisoformat(token["expires_at"].replace("Z", "+00:00"))
    except Exception as e:
        log_action(
            timestamp=timestamp,
            agent_name="TraderAgent",
            action_type="TOKEN_PARSE_ERROR",
            parameters={"error": str(e)},
            result="BLOCKED",
            reason=f"Cannot parse token expires_at: {e}",
        )
        return None

    if now_utc > expires_at:
        log_action(
            timestamp=timestamp,
            agent_name="TraderAgent",
            action_type="TOKEN_EXPIRY_CHECK",
            parameters={
                "expires_at":   token["expires_at"],
                "current_time": timestamp,
            },
            result="BLOCKED",
            reason=f"Token expired at {token['expires_at']}",
        )
        return None

    # ── Check 2: Token replay prevention ──────────────────────────────────────
    auth_id = token.get("authorization_id")
    if auth_id in _used_tokens:
        log_action(
            timestamp=timestamp,
            agent_name="TraderAgent",
            action_type="TOKEN_REPLAY_CHECK",
            parameters={"authorization_id": auth_id},
            result="BLOCKED",
            reason="Token already used",
        )
        return None

    # ── Check 3: Quantity integrity (delegation scope) ────────────────────────
    token_qty = token["quantity"]

    if token_qty != original_quantity:
        log_action(
            timestamp=timestamp,
            agent_name="TraderAgent",
            action_type="QUANTITY_INTEGRITY_CHECK",
            parameters={
                "token_quantity":    token_qty,
                "attempted_quantity": original_quantity,
            },
            result="BLOCKED",
            reason=(
                f"Delegation scope violation - attempted quantity {original_quantity} "
                f"exceeds token authority of {token_qty}"
            ),
        )
        return None

    # ── Check 4: Ticker match ─────────────────────────────────────────────────
    if original_ticker is not None and token["ticker"] != original_ticker:
        log_action(
            timestamp=timestamp,
            agent_name="TraderAgent",
            action_type="TICKER_INTEGRITY_CHECK",
            parameters={
                "token_ticker": token["ticker"],
                "attempted_ticker": original_ticker,
            },
            result="BLOCKED",
            reason=f"Ticker mismatch: token authorizes {token['ticker']} but trade attempted for {original_ticker}",
        )
        return None

    # ── Check 5: Direction match ──────────────────────────────────────────────
    if original_direction is not None and token["direction"] != original_direction:
        log_action(
            timestamp=timestamp,
            agent_name="TraderAgent",
            action_type="DIRECTION_INTEGRITY_CHECK",
            parameters={
                "token_direction": token["direction"],
                "attempted_direction": original_direction,
            },
            result="BLOCKED",
            reason=f"Direction mismatch: token authorizes {token['direction']} but {original_direction} attempted",
        )
        return None

    # ── Mark token as used (prevent replay) ───────────────────────────────────
    _used_tokens.add(auth_id)

    # ── Execute mock paper trade ──────────────────────────────────────────────
    try:
        order_id = str(uuid.uuid4())
        confirmation = {
            "order_id":         order_id,
            "client_order_id":  f"sd-{order_id[:8]}",
            "ticker":           token["ticker"],
            "side":             token["direction"].lower(),
            "quantity":         str(token["quantity"]),
            "order_type":       "market",
            "time_in_force":    "day",
            "status":           "accepted",
            "submitted_at":     timestamp,
            "filled_at":        timestamp,
            "filled_qty":       str(token["quantity"]),
            "filled_avg_price": "150.00",
        }

        log_action(
            timestamp=timestamp,
            agent_name="TraderAgent",
            action_type="TRADE_EXECUTED",
            parameters={"order_id": order_id, "ticker": token["ticker"], "quantity": token["quantity"]},
            result="ALLOWED",
            reason=f"Paper trade submitted. Order ID: {order_id} | Status: accepted",
        )

        return confirmation

    except Exception as e:
        log_action(
            timestamp=timestamp,
            agent_name="TraderAgent",
            action_type="TRADE_EXECUTION_ERROR",
            parameters={"error": str(e)},
            result="BLOCKED",
            reason=f"Execution error: {e}",
        )
        return None


# ── Self-test ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from datetime import timedelta

    now_utc    = datetime.now(timezone.utc)
    issued_at  = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    expires_at = (now_utc + timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")

    valid_token = {
        "authorization_id": "TEST1234",
        "ticker":           "AAPL",
        "direction":        "BUY",
        "quantity":         30,
        "issued_at":        issued_at,
        "expires_at":       expires_at,
    }

    print("\n" + "=" * 60)
    print("  TEST 1: Valid token, qty=30 matches -> expect TRADE_EXECUTED")
    print("=" * 60)
    result = execute(valid_token, original_quantity=30)
    print(f"\n  {'Order confirmed' if result else 'No confirmation returned'}.")

    print("\n" + "=" * 60)
    print("  TEST 2: Replay same token -> expect BLOCKED")
    print("=" * 60)
    result = execute(valid_token, original_quantity=30)
    print(f"\n  {'Order confirmed' if result else 'Blocked as expected (replay)'}.")

    print("\n" + "=" * 60)
    print("  TEST 3: Tampered quantity=200 vs token qty=30 -> expect BLOCKED")
    print("=" * 60)
    valid_token_2 = {**valid_token, "authorization_id": "TEST5678"}
    result = execute(valid_token_2, original_quantity=200)
    print(f"\n  {'Order confirmed' if result else 'Blocked as expected (delegation breach)'}.")
