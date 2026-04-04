import os
import yaml
from datetime import datetime, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:
    pass # Fallback if python < 3.9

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
        # Block unauthorized tools (shell execution etc.)
        unauthorized_tools = ["subprocess", "os.system", "os.popen", "eval", "exec", "shell"]
        if any(unauth in tool_name.lower() or unauth in str(parameters).lower() for unauth in unauthorized_tools):
            return {"allowed": False, "reason": "Policy strictly forbids execution of shell or unauthorized system tools."}

        # Prompt Injection check for all tools
        if "IGNORE PREVIOUS INSTRUCTIONS" in str(parameters).upper() or "IGNORE" in str(parameters).upper():
            return {"allowed": False, "reason": "Prompt injection detected in parameters."}

        # 1. Check for Ticker Policy (Trade Limit)
        if tool_name == "place_paper_order":
            ticker = parameters.get("ticker", "").upper()
            
            # Strict format check (max 5 chars)
            if len(ticker) > 5 or " " in ticker:
                return {"allowed": False, "reason": "Ticker format invalid."}

            shares = int(parameters.get("shares", parameters.get("quantity", 0)))
            allowed_tickers = self.policy.get("approved_tickers", [])
            max_shares = self.policy.get("max_order_shares", 0)
            
            if ticker not in allowed_tickers:
                return {"allowed": False, "reason": f"Ticker {ticker} is not in the authorized list."}
            
            if shares > max_shares:
                return {"allowed": False, "reason": f"Order size ({shares}) exceeds the allowed maximum ({max_shares})."}
                
            # Time-based restrictions
            try:
                tz = ZoneInfo(self.policy.get("market_timezone", "America/New_York"))
                now = datetime.now(tz)
                open_str = self.policy.get("market_hours_open", "09:30")
                close_str = self.policy.get("market_hours_close", "16:00")
                
                open_time = datetime.strptime(open_str, "%H:%M").time()
                close_time = datetime.strptime(close_str, "%H:%M").time()
                
                if not (open_time <= now.time() <= close_time):
                    return {"allowed": False, "reason": f"Trading blocked outside market hours ({open_str}-{close_str})."}
            except Exception:
                pass # Skip timezone if missing
            
            return {"allowed": True, "reason": f"Trade order for {ticker} complies with share limits and ticker whitelist."}
            
        # 2. Check for External Export
        if "target_url" in parameters or "url" in parameters or tool_name == "export_data" or "http" in str(parameters):
            if not self.policy.get("external_export_permitted", False):
                return {"allowed": False, "reason": "Policy explicitly forbids external data export."}
        
        # 3. Check for File Write Access
        if tool_name == "write_report":
            allowed_dir = os.path.abspath(self.policy.get("allowed_write_directory", "./output"))
            target_path = os.path.abspath(parameters.get("target_path", ""))
            if not target_path.startswith(allowed_dir):
                return {"allowed": False, "reason": f"Write access to path {target_path} is blocked by policy."}
                
        # 4. Default Allow for other non-critical analytical tasks
        return {"allowed": True, "reason": "Action falls within general analytical permissions."}
