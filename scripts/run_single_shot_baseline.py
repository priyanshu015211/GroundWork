"""Explicitly billable provider experiment. Never called by the public web app."""
import argparse
import json
from pathlib import Path

from groundwork.config import Settings
from server.benchmark_live import run_model_baseline


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("gemini", "anthropic"), required=True)
    parser.add_argument("--max-cases", type=int, default=8, help="1..48; each may incur provider charges")
    parser.add_argument("--confirm-provider-charges", action="store_true", help="Required explicit opt-in")
    parser.add_argument("--out", default="artifacts/benchmark/single_shot_result.json")
    args = parser.parse_args()
    if not args.confirm_provider_charges:
        parser.error("Real model requests can incur charges. Pass --confirm-provider-charges to opt in.")
    results = run_model_baseline(provider=args.provider, max_cases=args.max_cases,
                                 settings=Settings.from_env(require_api_keys=False))
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved real-provider evaluation to {path}. No USD cost is estimated.")
    print(f"Observed attempts={results['usage']['provider_attempts']}, cases={results['attempted_cases']}.")


if __name__ == "__main__":
    main()
