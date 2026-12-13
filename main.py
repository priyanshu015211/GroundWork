"""GroundWork CLI: the same evidence workflow used by the web application."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

from groundwork.config import ConfigurationError, Settings
from groundwork.demo import list_examples, load_example
from groundwork.engine import run_research
from groundwork.errors import ResearchError


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="GroundWork — research you can trace")
    parser.add_argument("topic", nargs="?", help="A question for live research; also specify --provider")
    parser.add_argument("--demo", metavar="EXAMPLE_ID", help="Replay a curated, no-key example")
    parser.add_argument("--provider", choices=["gemini", "anthropic"], help="Explicitly enable a live LLM provider")
    parser.add_argument("--mode", choices=["demo", "live"], help="Optional explicit mode")
    parser.add_argument("--rounds", type=int, choices=range(1, 4), default=2)
    parser.add_argument("--sources", type=int, choices=range(3, 13), default=8)
    parser.add_argument("--revisions", type=int, choices=range(3), help="Override the bounded revision budget")
    parser.add_argument("--out", type=Path, help="Write report to a file instead of standard output")
    parser.add_argument("--json", action="store_true", help="Export the complete evidence/result JSON")
    parser.add_argument("--list-examples", action="store_true", help="List curated demo IDs and topics")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.list_examples:
        for example in list_examples():
            print(f"{example['id']}: {example['topic']}")
        return 0
    if args.demo and (args.provider or args.mode == "live"):
        print("Choose either --demo or a live provider, not both.", file=sys.stderr)
        return 2
    try:
        settings = Settings.from_env(require_api_keys=False)
        if args.revisions is not None:
            settings = replace(settings, max_revisions=args.revisions)
        mode = args.mode or ("live" if args.provider else "demo")
        if mode == "demo":
            if args.topic and not args.demo:
                raise ConfigurationError("For a custom topic, explicitly select --provider gemini or --provider anthropic. Use --demo for a curated example.")
            example = load_example(args.demo or "rag-vs-finetuning")
            topic, provider, example_id = example["topic"], "demo", example["id"]
        else:
            if not args.topic:
                raise ConfigurationError("Live research needs a topic.")
            topic, provider, example_id = args.topic, args.provider or settings.provider, None
        request = {"topic": topic, "mode": mode, "provider": provider, "example_id": example_id,
                   "max_rounds": args.rounds, "max_sources": args.sources}
        result = run_research(request, settings=settings, cancelled=lambda: False,
                              emit=lambda event: print(f"[{event['stage']}] {event['message']}", file=sys.stderr))
        output = json.dumps({"topic": topic, "mode": mode, "provider": provider, **result}, indent=2, ensure_ascii=False) + "\n" if args.json else result["report"]["markdown"]
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(output, encoding="utf-8")
            print(f"Wrote {args.out}", file=sys.stderr)
        else:
            print(output, end="")
        return 0
    except (ConfigurationError, ResearchError, ValueError) as exc:
        print(f"Research could not complete: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Research interrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
