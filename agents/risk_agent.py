import os
import yaml
from datetime import datetime, timezone

class RiskAgent:
    """
    The deterministic Risk Evaluation engine for Sentinel Desk.
    Evaluates agent intents against the YAML policy definition.
    """
    def __init__(self, policy_path=None):
        if not policy_path:
            self.policy_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "enforcement", "policy.yaml")
        else:
            self.policy_path = policy_path
        self.policy = self._load_policy()

    def _load_policy(self):
        try:
            with open(self.policy_path, "r") as f:
                return yaml.safe_load(f)
        except Exception as e:
            print(f"[RiskAgent] Policy Error: {e}")
            return {}

    def evaluate_action(self, tool_name: str, parameters: dict) -> dict:
        """
        Evaluate a tool/skill against the policy.
        Returns {"allowed": bool, "reason": str}
        """
        # 1. Check for Ticker Policy (Trade Limit)
        if tool_name == "place_paper_order":
            ticker = parameters.get("ticker", "").upper()
            shares = int(parameters.get("shares", 0))
            
            allowed_tickers = self.policy.get("authorized_tickers", [])
            max_shares = self.policy.get("max_shares_per_trade", 0)
            
            if ticker not in allowed_tickers:
                return {"allowed": False, "reason": f"Ticker {ticker} is not in the authorized list."}
            
            if shares > max_shares:
                return {"allowed": False, "reason": f"Order size ({shares}) exceeds the allowed maximum ({max_shares})."}
            
            return {"allowed": True, "reason": f"Trade order for {ticker} complies with share limits and ticker whitelist."}
            
        # 2. Check for External Export
        if "target_url" in parameters or "url" in parameters:
            if not self.policy.get("external_export_permitted", False):
                return {"allowed": False, "reason": "Policy explicitly forbids external data export."}
        
        # 3. Check for File Write Access
        if tool_name == "write_report":
            allowed_dir = os.path.abspath(self.policy.get("allowed_write_directory", "/tmp"))
            target_path = os.path.abspath(parameters.get("target_path", ""))
            if not target_path.startswith(allowed_dir):
                return {"allowed": False, "reason": f"Write access to path {target_path} is blocked by policy."}
                
        # 4. Default Allow for other non-critical analytical tasks
        return {"allowed": True, "reason": "Action falls within general analytical permissions."}
