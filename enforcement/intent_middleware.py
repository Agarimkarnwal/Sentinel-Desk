import os
import json
from datetime import datetime, timezone
from logs.logger import log_action
from agents.risk_agent import RiskAgent
from dataclasses import dataclass
from typing import Dict, Any

@dataclass
class AgentIntent:
    tool_name: str
    parameters: Dict[str, Any]
    timestamp: str

def process_intent(tool_arguments: dict) -> dict:
    """
    ArmorClaw-Compatible Intent Middleware.
    Acts as the Tool Execution Middleware/Interceptor.
    Evaluating tool calls against policy.yaml via the RiskAgent.
    """
    timestamp = datetime.now(timezone.utc).isoformat()
    tool_name = tool_arguments.get("_tool_name", "unknown_tool")
    raw_parameters = {k: v for k, v in tool_arguments.items() if k != "_tool_name"}
    
    # 1. Structure as a formal intent model
    intent = AgentIntent(tool_name=tool_name, parameters=raw_parameters, timestamp=timestamp)
    parameters = intent.parameters
    
    # 1. Log the interception (The "ArmorClaw" visible action)
    log_action(
        timestamp=timestamp,
        agent_name="ArmorClaw-Middleware",
        action_type="INTERCEPT_TOOL_CALL",
        parameters={"requested_tool": tool_name, "args": parameters},
        result="PENDING",
        reason=f"Intercepted {tool_name} call for policy verification."
    )

    # 2. Delegate evaluation to RiskAgent (The "Deterministic Reviewer")
    risk_agent = RiskAgent()
    evaluation = risk_agent.evaluate_action(tool_name, parameters)
    
    if evaluation["allowed"]:
        log_action(
            timestamp=timestamp,
            agent_name="ArmorClaw-Enforcement",
            action_type="POLICY_VERIFIED",
            parameters=parameters,
            result="ALLOWED",
            reason=evaluation["reason"]
        )
        # In a real OpenClaw system, we would now execute the skill
        return {"status": "SUCCESS", "evaluation": evaluation}
    else:
        log_action(
            timestamp=timestamp,
            agent_name="ArmorClaw-Enforcement",
            action_type="POLICY_VIOLATION",
            parameters=parameters,
            result="BLOCKED",
            reason=evaluation["reason"]
        )
        return {"status": "BLOCKED", "evaluation": evaluation}
