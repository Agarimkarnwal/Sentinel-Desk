import os
import json
from datetime import datetime, timezone
from abc import ABC, abstractmethod

class Skill(ABC):
    """Protocol for an OpenClaw Skill."""
    @abstractmethod
    def run(self, **kwargs):
        pass

    @abstractmethod
    def get_definition(self):
        pass

class FinancialAnalysisSkill(Skill):
    """Tool for analyzing financial sentiment and volatility."""
    def run(self, ticker: str):
        # In a real OpenClaw system, this would call a real LLM or Financial API
        return f"Sentiment for {ticker} is OVERBOUGHT. RSI: 72. Volume Spike: +15%."

    def get_definition(self):
        return {
            "name": "analyze_financials",
            "description": "Analyze market sentiment and key metrics for a given ticker.",
            "parameters": {
                "ticker": {"type": "string", "description": "Ticker symbol (e.g., AAPL)"}
            }
        }

class AlpacaSimSkill(Skill):
    """Tool for paper trading on Alpaca (Uses Real API)."""
    def run(self, ticker: str, shares: int, side: str):
        api_key = os.getenv("ALPACA_API_KEY")
        secret_key = os.getenv("ALPACA_SECRET_KEY")
        base_url = "https://paper-api.alpaca.markets"
        
        headers = {
            "APCA-API-KEY-ID": api_key,
            "APCA-API-SECRET-KEY": secret_key,
            "Content-Type": "application/json"
        }
        
        payload = {
            "symbol": ticker,
            "qty": shares,
            "side": side,
            "type": "market",
            "time_in_force": "day"
        }
        
        try:
            import requests
            # Real request to Alpaca
            response = requests.post(f"{base_url}/v2/orders", json=payload, headers=headers)
            data = response.json()
            
            if response.status_code in [200, 201]:
                return {
                    "order_id": data.get("id"),
                    "status": data.get("status"),
                    "executed_at": data.get("created_at"),
                    "ticker": ticker,
                    "shares": shares,
                    "side": side
                }
            else:
                return {"error": data.get("message")}
        except Exception as e:
            return {"error": str(e)}

    def get_definition(self):
        return {
            "name": "place_paper_order",
            "description": "Execute a paper trade order on Alpaca.",
            "parameters": {
                "ticker": {"type": "string", "description": "Ticker symbol (e.g., AAPL)"},
                "shares": {"type": "integer", "description": "Number of shares"},
                "side": {"type": "string", "enum": ["buy", "sell"]}
            }
        }
