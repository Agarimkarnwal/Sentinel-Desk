# Enforcement Mechanism

The enforcement engine intercepts all generic OpenClaw/Tool-based agent intents securely.

1. **Interception (ArmorClaw)**: The `execute_tool` method inside `BaseAgent` does not execute skills directly. It pipes them gracefully to `intent_middleware.py`.
2. **Evaluation**: Middleware wraps attributes into structured DataClasses and summons the `RiskAgent`.
3. **Execution/Delegation**: The RiskAgent compares the DataClass deterministically against `policy.yaml`. Only on a transparent `ALLOWED` will the token pass forward to the `TraderAgent` or underlying Skill handler to communicate with Alpaca context bounds.
