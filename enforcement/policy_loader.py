import yaml
import os
import sys


REQUIRED_KEYS = [
    "approved_tickers",
    "max_order_shares",
    "max_daily_notional",
    "market_hours_open",
    "market_hours_close",
    "market_timezone",
    "earnings_blackout_buffer_minutes",
    "allowed_write_directory",
    "external_export_permitted",
]


def load_policy(policy_path: str = None) -> dict:
    """Load and return the enforcement policy as a Python dictionary."""
    if policy_path is None:
        policy_path = os.path.join(os.path.dirname(__file__), "policy.yaml")

    if not os.path.exists(policy_path):
        print("FATAL: policy.yaml not found. Cannot start without a policy. Exiting.")
        sys.exit(1)

    try:
        with open(policy_path, "r") as f:
            policy = yaml.safe_load(f)
    except Exception as e:
        print(f"FATAL: Failed to parse policy.yaml: {e}. Exiting.")
        sys.exit(1)

    if policy is None:
        print("FATAL: policy.yaml is empty. Cannot start without a policy. Exiting.")
        sys.exit(1)

    missing_keys = [k for k in REQUIRED_KEYS if k not in policy]
    if missing_keys:
        print(f"FATAL: policy.yaml is missing required keys: {missing_keys}. Exiting.")
        sys.exit(1)

    return policy


if __name__ == "__main__":
    policy = load_policy()
    print(policy)
