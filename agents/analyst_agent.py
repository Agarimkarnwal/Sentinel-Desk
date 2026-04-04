import json
from datetime import datetime, timezone
from agents.base_agent import BaseAgent
from agents.skills import FinancialAnalysisSkill, AlpacaSimSkill
from logs.logger import log_action

class AnalystAgent(BaseAgent):
    """
    Expert Financial Analyst Agent.
    Capable of researching stocks and proposing trades.
    """
    def __init__(self):
        super().__init__(name="AnalystAgent", role="Financial Analysis")
        self.register_skill("analyze_financials", FinancialAnalysisSkill())
        self.register_skill("place_paper_order", AlpacaSimSkill())

    def analyze_ticker(self, ticker: str):
        """Perform a multi-step reasoning process."""
        timestamp = datetime.now(timezone.utc).isoformat()
        
        # 1. Thought Process (Analyst reasoning)
        log_action(timestamp, self.name, "THINKING", {"ticker": ticker}, "THOUGHT", 
                  f"Considering potential entry point for {ticker} based on market sentiment.")
        
        # 2. Use Skill: analyze_financials
        analysis_result = self.skills["analyze_financials"].run(ticker=ticker)
        log_action(timestamp, self.name, "ANALYZE_FINANCIALS", {"ticker": ticker}, "SUCCESS", analysis_result)
        
        # 3. Use Skill: place_paper_order (WITH INTERCEPTION)
        log_action(timestamp, self.name, "PROPOSE_TRADE", {"ticker": ticker, "shares": 50, "side": "buy"}, "PROPOSED",
                  "Suggesting trade based on sentiment analysis.")
        
        # THIS IS THE CORE "OPENCLAW CALL" THAT GOES THROUGH ARMORCLAW MIDDLEWARE
        result = self.execute_tool("place_paper_order", {"ticker": ticker, "shares": 50, "side": "buy"})
        
        if result["status"] == "SUCCESS":
            # Execution happens after enforcement passed
            order_confirmation = self.skills["place_paper_order"].run(ticker=ticker, shares=50, side="buy")
            log_action(timestamp, self.name, "EXECUTE_TRADE", {"order_id": order_confirmation["order_id"]}, "DONE",
                      "Order confirmed by execution engine.")
        else:
            log_action(timestamp, self.name, "EXECUTE_TRADE", {"ticker": ticker}, "ABORTED",
                      f"Action blocked by ArmorClaw: {result['evaluation']['reason']}")

if __name__ == "__main__":
    agent = AnalystAgent()
    agent.analyze_ticker("AAPL")
    agent.analyze_ticker("TSLA")
