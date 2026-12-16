"""Reproduce Phase 2 offline scores and prepare human-review worksheets.

Usage: python -m scripts.benchmark [--output path] [--review-template path]
       python -m scripts.benchmark --predictions path [--output path]
"""
import argparse
import json
from pathlib import Path

from server.benchmark import build_suite, evaluate_benchmark, review_template, score_predictions


def write_json(path: str, data: dict) -> None:
    location = Path(path)
    location.parent.mkdir(parents=True, exist_ok=True)
    location.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="Write JSON evaluation report to this file")
    parser.add_argument("--review-template", help="Write a blank human annotation worksheet")
    parser.add_argument("--predictions", help="Read JSON array of {case_id, decision} predictions to score")
    args = parser.parse_args()
    if args.review_template:
        write_json(args.review_template, review_template())
    if args.predictions:
        data = json.loads(Path(args.predictions).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            suite = build_suite()
            if data.get("dataset_sha256") != suite["sha256"]:
                parser.error("Prediction file missing matching dataset_sha256; refuse scoring against a different suite.")
            data = data.get("predictions")
        else:
            parser.error("Prediction file must include dataset_sha256 and predictions to prevent dataset mix-ups.")
        result = {"dataset_sha256": build_suite()["sha256"], "metrics": score_predictions(build_suite(), data)}
    else:
        result = evaluate_benchmark()
    if args.output:
        write_json(args.output, result)
    compact = result.get("systems")
    if compact:
        for system in compact:
            score = system["metrics"]
            print(f"{system['name']}: accuracy={score['accuracy_all_cases']:.1%} "
                  f"F1={score['f1']:.1%} false-acceptance={score['false_acceptance_rate']:.1%} "
                  f"coverage={score['coverage']:.1%}")
        print("These scores cover constructed quotation-provenance mutations, NOT factual truth.")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
