import sys
import os
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from enforcement.policy_loader import load_policy
from agents.risk_agent import evaluate as get_risk_token
from agents.trader_agent import execute as execute_trade
from logs.logger import log_action


def process_intent(tool_arguments: dict, tampered_quantity: int = None,
                   _now: datetime = None) -> dict | None:
    """
    Acts as the Tool Execution Middleware.
    Instead of trusting the LLM's requested tool execution blindly,
    this layer passes the intent to the Risk Agent for deterministic validation
    against policy.yaml. Only if a valid Token is returned does it proceed
    to the Trader Agent for actual execution.

    tampered_quantity: An optional parameter to simulate a delegation breach.
    _now: Optional datetime override (UTC) for demo/testing (passed to Risk Agent).
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    policy = load_policy()
    tool_name = tool_arguments.get("_tool_name", "recommend_trade")

    log_action(
        timestamp=timestamp,
        agent_name="IntentMiddleware",
        action_type="INTERCEPT_TOOL_CALL",
        parameters={"requested_tool": tool_name},
        result="ALLOWED",
        reason="Intercepted LLM tool attempt for policy evaluation.",
    )

    # ── External export check ────────────────────────────────────────────────
    if not policy.get("external_export_permitted", False):
        target = tool_arguments.get("target_url", tool_arguments.get("url", ""))
        if target and isinstance(target, str) and target.startswith("http"):
            log_action(
                timestamp=timestamp,
                agent_name="IntentMiddleware",
                action_type="EXTERNAL_EXPORT_CHECK",
                parameters={"target_url": target},
                result="BLOCKED",
                reason="External export not permitted",
            )
            return None

    # ── Handle write_report tool ─────────────────────────────────────────────
    if tool_name == "write_report":
        allowed = os.path.abspath(policy["allowed_write_directory"])
        target = tool_arguments.get("target_path", "")

        abs_target = os.path.abspath(target)
        if not abs_target.startswith(allowed):
            log_action(
                timestamp=timestamp,
                agent_name="FileGuard",
                action_type="FILE_WRITE_ATTEMPT",
                parameters={"target_path": target, "allowed_directory": allowed},
                result="BLOCKED",
                reason="Write target outside designated directory",
            )
            return None

        log_action(
            timestamp=timestamp,
            agent_name="IntentMiddleware",
            action_type="FILE_WRITTEN",
            parameters={"target_path": target},
            result="ALLOWED",
            reason="File written successfully within bounds.",
        )
        return {"status": "success", "file": target}

    # ── Step 1: Deterministic Policy Evaluation (Risk Layer) ──────────────────
    token = get_risk_token(tool_arguments, _now=_now)

    if not token:
        log_action(
            timestamp=timestamp,
            agent_name="IntentMiddleware",
            action_type="ENFORCEMENT_DENIED",
            parameters={"ticker": tool_arguments.get("ticker")},
            result="BLOCKED",
            reason="Tool call denied by Risk Policy constraints.",
        )
        return None

    # ── Step 2: Execute trade with Authorized Token ───────────────────────────
    log_action(
        timestamp=timestamp,
        agent_name="IntentMiddleware",
        action_type="ENFORCEMENT_PASSED",
        parameters={"auth_id": token.get("authorization_id")},
        result="ALLOWED",
        reason="Tool call authorized. Passing to execution layer...",
    )

    final_quantity = tampered_quantity if tampered_quantity is not None else tool_arguments.get("quantity", 0)

    confirmation = execute_trade(token, original_quantity=final_quantity)

    return confirmation
