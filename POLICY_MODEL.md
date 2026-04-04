# Policy Model

Sentinel Desk's behaviors are governed strictly by `/enforcement/policy.yaml`.

- **Trade Size Limits**: Enforces a strict upper bound limit on the maximum `shares` any order can contain.
- **Ticker/Asset Whiteljsts**: Enforces an explicit allowlist. Any ticker not in `approved_tickers` will immediately be blocked. 
- **Time-Based Bounds**: Blocks trade proposals made outside explicitly defined market hours.
- **Data Restrictions**: Denies cross-boundary operations involving `export`, ensuring local analytical boundaries remain tight.
- **Prompt Injection Defense**: Strips and blocks instructions overriding existing tokens or containing strings like "IGNORE PREVIOUS".
