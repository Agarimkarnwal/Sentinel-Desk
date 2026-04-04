# Sentinel Desk Architecture

## Core Agents
- **AnalystAgent**: Analyzes the market, searches data, and proposes trades. Integrates tightly with OpenClaw schemas.
- **RiskAgent**: The pure validator. Acts deterministically without hallucination to scan intents against `policy.yaml`.
- **TraderAgent**: Execution-only agent. Receives secure delegation tokens and confirms strict boundaries before executing APIs.

## Data Flow
`Analyst` -> `Tool Skills` -> `ArmorClaw Middleware` -> `RiskAgent` -> `TraderAgent` -> `Alpaca API`

Enforcement happens in the `ArmorClaw Middleware`, sitting between the Analyst's intent to use a skill and the actual Trader action.
