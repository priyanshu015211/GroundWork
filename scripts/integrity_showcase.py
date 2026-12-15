"""Reproducible no-key demonstration of the per-report Integrity Lab.

Usage: python -m scripts.integrity_showcase [--json]
"""
from __future__ import annotations

import argparse
import json
from groundwork.demo import list_examples, load_example
from groundwork.verification import verify_claims
from server.integrity_lab import audit_run


def showcase() -> list[dict]:
    results = []
    for summary in list_examples():
        example = load_example(summary["id"])
        run = {
            "id": "showcase-" + example["id"],
            "topic": example["topic"], "mode": "demo",
            "questions": example["questions"], "sources": example["sources"],
            "claims": verify_claims(example["claims"], example["sources"], example["questions"]),
            "report": example["report"], "gaps": example.get("gaps", []),
        }
        audit = audit_run(run)
        results.append({
            "example": summary["title"],
            "checks": f"{audit['summary']['checks_passed']}/{audit['summary']['checks_total']}",
            "tampering": f"{audit['summary']['tampering_detected']}/{audit['summary']['tampering_tested']}",
            "semantic_inversion_detected": next(a["detected"] for a in audit["attacks"]
                                                 if a["id"] == "semantic-inversion"),
            "review_items": len(audit["review_queue"]),
        })
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print machine-readable results")
    args = parser.parse_args()
    results = showcase()
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print("GroundWork Integrity Lab - curated demo stress tests")
        print("This is a mechanical provenance check, not an accuracy score.\n")
        for result in results:
            print(f"{result['example']}: checks {result['checks']}, tampering detected "
                  f"{result['tampering']}, semantic inversion detected: "
                  f"{result['semantic_inversion_detected']}, human review items: {result['review_items']}")


if __name__ == "__main__":
    main()
