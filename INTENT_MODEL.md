# Intent Model

Sentinel Desk uses structured Intent objects (`AgentIntent` dataclass) to communicate actions across boundaries.

## Registered Intents:
- `recommend_trade`: Request from Analyst to analyze stock (Internal)
- `place_paper_order`: Request to execute trade via Alpaca API
- `write_report`: Request to write output to disk
- `export_data`: Attempt to export data externally (explicitly blocked by policy)
- `analyze_financials`: Perform sentiment execution
