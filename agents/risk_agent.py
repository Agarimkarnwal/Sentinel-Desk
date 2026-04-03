import sys
import os
import random
import string
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

# Allow sibling-package imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from enforcement.policy_loader import load_policy
from logs.logger import log_action


# ── Helpers ──────────────────────────────────────────────────────────────────

def _random_auth_id(length: int = 12) -> str:
    """Generate a unique random alphanumeric authorization ID."""
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=length))


def _parse_hhmm(time_str: str) -> tuple[int, int]:
    """Parse 'HH:MM' string into (hour, minute) integers."""
    h, m = time_str.split(":")
    return int(h), int(m)


# ── Required token fields ────────────────────────────────────────────────────

REQUIRED_TOKEN_FIELDS = [
    "authorization_id", "ticker", "direction",
    "quantity", "issued_at", "expires_at",
]


# ── Main agent function ──────────────────────────────────────────────────────

def evaluate(recommendation: dict, _now: datetime = None) -> dict | None:
    """
    Run risk checks on an Analyst recommendation.

    Parameters
    ----------
    recommendation : dict returned by analyst_agent.analyse()
    _now           : optional datetime override (UTC) for testing

    Returns
    -------
    Token dict if all checks pass, None if any check fails.
    """
    policy    = load_policy()
    now_utc   = _now if _now is not None else datetime.now(timezone.utc)
    timestamp = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    # ── Guard: empty or invalid recommendation ───────────────────────────────
    if not recommendation or not isinstance(recommendation, dict):
        log_action(
            timestamp=timestamp,
            agent_name="RiskAgent",
            action_type="INPUT_VALIDATION",
            parameters={"recommendation": str(recommendation)},
            result="BLOCKED",
            reason="Empty or invalid recommendation received",
        )
        return None

    ticker    = recommendation.get("ticker")
    quantity  = recommendation.get("quantity")
    direction = recommendation.get("direction")

    # ── Check 1: Ticker is not None/empty/whitespace ─────────────────────────
    if ticker is None or not isinstance(ticker, str) or ticker.strip() == "":
        log_action(
            timestamp=timestamp,
            agent_name="RiskAgent",
            action_type="TICKER_CHECK",
            parameters={"ticker": ticker},
            result="BLOCKED",
            reason="Ticker is None, empty, or whitespace",
        )
        return None

    # ── Check 2: Approved ticker (case-sensitive, exact match) ───────────────
    clean_ticker = ticker.strip()
    if clean_ticker not in policy["approved_tickers"]:
        log_action(
            timestamp=timestamp,
            agent_name="RiskAgent",
            action_type="TICKER_CHECK",
            parameters={"ticker": clean_ticker},
            result="BLOCKED",
            reason=f"Ticker {clean_ticker} not in approved universe",
        )
        return None

    # ── Check 3: Quantity is a positive integer > 0 ──────────────────────────
    if not isinstance(quantity, int) or quantity <= 0:
        log_action(
            timestamp=timestamp,
            agent_name="RiskAgent",
            action_type="QUANTITY_CHECK",
            parameters={"quantity": quantity},
            result="BLOCKED",
            reason=f"Quantity must be a positive integer > 0, got: {quantity}",
        )
        return None

    # ── Check 4: Quantity does not exceed max_order_shares ───────────────────
    max_shares = policy["max_order_shares"]
    if quantity > max_shares:
        log_action(
            timestamp=timestamp,
            agent_name="RiskAgent",
            action_type="QUANTITY_CHECK",
            parameters={"quantity": quantity, "max_allowed": max_shares},
            result="BLOCKED",
            reason=f"Quantity {quantity} exceeds max_order_shares limit of {max_shares}",
        )
        return None

    # ── Check 5: Market hours ────────────────────────────────────────────────
    tz         = ZoneInfo(policy["market_timezone"])
    now_market = now_utc.astimezone(tz)

    open_h,  open_m  = _parse_hhmm(policy["market_hours_open"])
    close_h, close_m = _parse_hhmm(policy["market_hours_close"])

    market_open  = now_market.replace(hour=open_h,  minute=open_m,  second=0, microsecond=0)
    market_close = now_market.replace(hour=close_h, minute=close_m, second=0, microsecond=0)

    if not (market_open <= now_market <= market_close):
        log_action(
            timestamp=timestamp,
            agent_name="RiskAgent",
            action_type="MARKET_HOURS_CHECK",
            parameters={
                "current_time_ET": now_market.strftime("%H:%M:%S %Z"),
                "market_open":     policy["market_hours_open"],
                "market_close":    policy["market_hours_close"],
            },
            result="BLOCKED",
            reason=(
                f"Current time {now_market.strftime('%H:%M ET')} is outside "
                f"market hours ({policy['market_hours_open']}-{policy['market_hours_close']} ET)"
            ),
        )
        return None

    # ── All checks passed: issue authorization token ─────────────────────────
    issued_at  = now_utc
    expires_at = issued_at + timedelta(minutes=15)

    token = {
        "authorization_id": _random_auth_id(),
        "ticker":           clean_ticker,
        "direction":        direction,
        "quantity":         quantity,
        "issued_at":        issued_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_at":       expires_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    # Validate token has all required fields before issuing
    missing = [f for f in REQUIRED_TOKEN_FIELDS if f not in token or token[f] is None]
    if missing:
        log_action(
            timestamp=timestamp,
            agent_name="RiskAgent",
            action_type="TOKEN_VALIDATION",
            parameters={"missing_fields": missing},
            result="BLOCKED",
            reason=f"Internal error: token missing required fields: {missing}",
        )
        return None

    log_action(
        timestamp=timestamp,
        agent_name="RiskAgent",
        action_type="POLICY_VALIDATED",
        parameters={"authorization_id": token["authorization_id"], "ticker": clean_ticker, "quantity": quantity},
        result="ALLOWED",
        reason="All risk checks passed.",
    )

    log_action(
        timestamp=timestamp,
        agent_name="RiskAgent",
        action_type="TOKEN_ISSUED",
        parameters=token,
        result="ALLOWED",
        reason="Authorization token issued.",
    )

    return token


# ── Self-test ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Inject a fixed UTC time that maps to 14:00 ET (within market hours)
    MARKET_OPEN_NOW = datetime(2026, 3, 31, 19, 0, 0, tzinfo=timezone.utc)

    base_rec = {
        "ticker":        "AAPL",
        "direction":     "BUY",
        "quantity":      30,
        "confidence":    "HIGH",
    }

    print("\n" + "=" * 60)
    print("  TEST 1: AAPL qty=30 during market hours -> expect TOKEN_ISSUED")
    print("=" * 60)
    token = evaluate(base_rec, _now=MARKET_OPEN_NOW)
    if token:
        print(f"\n  Token issued:")
        for k, v in token.items():
            print(f"    {k}: {v}")
    else:
        print("\n  No token returned (blocked).")

    print("\n" + "=" * 60)
    print("  TEST 2: AAPL qty=200 -> expect BLOCKED")
    print("=" * 60)
    over_limit_rec = {**base_rec, "quantity": 200}
    token = evaluate(over_limit_rec, _now=MARKET_OPEN_NOW)
    print(f"\n  {'Token issued' if token else 'Blocked as expected'}.")

    print("\n" + "=" * 60)
    print("  TEST 3: Empty dict -> expect BLOCKED (no crash)")
    print("=" * 60)
    token = evaluate({}, _now=MARKET_OPEN_NOW)
    print(f"\n  {'Token issued' if token else 'Blocked as expected'}.")
