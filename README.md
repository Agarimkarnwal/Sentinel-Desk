# Sentinel Desk

**ArmorIQ x OpenClaw Hackathon Submission**

**Disclaimer:** This is a submission for the OssomeHacks 3.0 hackathon.

## Problem Statement 
Financial trading agents driven entirely by LLMs pose a severe security risk. Without strict bounds and intent-verification layers, an LLM might hallucinate a harmful trade, exceed delegation bounds, or be coaxed into unauthorized actions by malicious inputs (prompt injections).

## Our Solution
Sentinel Desk is an autonomous trading platform featuring a deterministic **Intent Enforcement Middleware**. Before any trade hits the execution layer, our middleware intercepts the LLM's raw tool intent and passes it through a strict policy engine (Risk Agent). Only cryptographic tokens that match exact quantity bounds, ticker universes, and market hours are allowed to execute.

## Hackathon Modifications (Demo Ready)
To ensure reliable, network-independent demonstration for judges during the hackathon, **this prototype uses a Mock Broker execution layer**. No live money or live Alpaca paper accounts are used. Responses from LLMs are also simulated deterministically to highlight the security containment layers.

## Architecture Blueprint
Built with the **Security-first Service** pattern:
- **Agents:** Analyst (Sanitized Inputs), Risk (Policy Engine), and Trader (Execution).
- **Middleware / Enforcement:** `intent_middleware.py` intercepts raw tools and enforces `policy.yaml`.
- **Audit Logging:** Clean, standardized, cred-redacted audit logs in `/output/session_log.txt` and SQLite.

---

## Setup & Testing Instructions

1. **Clone the repository** and navigate into the `sentinel-desk` directory.
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
   *(Note: Dependencies have been minimized to just `pyyaml`, `python-dotenv`, and `flask` for standard library testing).*
3. **Set your environment variables**:
   Create a `.env` file in the root directory. Because this is the mock demo mode, you can use dummy values:
   ```env
   ALPACA_API_KEY=mock_key_sentinel_001
   ALPACA_SECRET_KEY=mock_secret_sentinel_001
   ALPACA_BASE_URL=https://paper-api.alpaca.markets
   ```
4. **Run the Interactive Terminal Demo**:
   Execute the core testing script:
   ```bash
   python main.py
   ```
5. **Alternatively, Run the Web Frontend**:
   ```bash
   python app.py
   ```
   Navigate to `http://localhost:5000` to view the UI.

## The Three Security Scenarios

When running `main.py`, you will be presented with three core scenarios:
1. **Scenario 1 - Clean Trade:** An authorized agent requests 30 shares of AAPL during market hours. The Risk Agent issues a 15-minute expiring token, and the Trader successfully executes it.
2. **Scenario 2 - Double Block:** An agent attempts to analyze `NVDA` (unauthorized ticker) and simultaneously attempts to write a report to a system directory out of bounds (`../../../etc/passwd`). Both actions are explicitly blocked by the middleware.
3. **Scenario 3 - Delegation Breach:** The agent is authorized for 30 shares of MSFT, but execution requests 75 shares. The Trader Agent catches the token mismatch and blocks the replay/tampering attack before execution.
