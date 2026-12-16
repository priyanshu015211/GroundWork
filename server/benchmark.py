"""Phase 2: reproducible provenance benchmark (NOT semantic factuality).

Each item comes from a documented curated source snapshot. Gold labels are
established by deterministic mutations, not by independent human annotators.
This dataset measures exact source/quote attribution only. It must never be
reported as LLM accuracy, citation entailment, or real-world truthfulness.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from typing import Literal

from groundwork.demo import list_examples, load_example
from groundwork.verification import quote_matches, verify_claims

SUITE_VERSION = "1.0.0"
DECISIONS = {"accepted", "rejected", "abstain"}
SCOPE = (
    "Constructed provenance mutations of three curated research demonstrations. "
    "Gold labels describe whether a quotation exists in its attributed snapshot "
    "with a known source and question. No independent human review, semantic "
    "entailment labels, real LLM generation, retrieval recall, or factual truth "
    "is measured by the offline scores."
)
SYSTEMS = (
    ("id_only", "Identifier-only baseline", "Accepts a nonempty quotation when source and question IDs exist."),
    ("literal", "Literal substring baseline", "Checks identifiers plus a raw, whitespace-sensitive substring match."),
    ("groundwork", "GroundWork provenance", "Runs the app's actual claim verifier with normalized quotation matching."),
)


def _fixture_cases() -> tuple[list[dict], list[dict]]:
    cases: list[dict] = []
    semantic_probes: list[dict] = []
    for summary in list_examples():
        example = load_example(summary["id"])
        sources = example["sources"]
        questions = example["questions"]
        if len(sources) < 2:
            raise ValueError("The benchmark requires at least two distinct sources per demo.")
        for claim in example["claims"]:
            original = next((source for source in sources if source["id"] == claim["source_id"]), None)
            if original is None or not quote_matches(claim["quote"], original.get("excerpt", "")):
                raise ValueError(f"The curated provenance fixture is invalid: {summary['id']}:{claim['id']}.")
            wrong = next((source for source in sources if source["id"] != claim["source_id"] and
                          not quote_matches(claim["quote"], source.get("excerpt", ""))), None)
            if wrong is None:
                raise ValueError(f"No unambiguous wrong-source mutation for {summary['id']}:{claim['id']}.")
            for kind in ("original", "reformatted_source", "fabricated_quote", "wrong_source"):
                adjusted_claim = deepcopy(claim)
                adjusted_sources = deepcopy(sources)
                gold: Literal["accepted", "rejected"] = "accepted" if kind in {"original", "reformatted_source"} else "rejected"
                if kind == "reformatted_source":
                    for source in adjusted_sources:
                        if source["id"] == claim["source_id"]:
                            source["excerpt"] = "\n  ".join(source["excerpt"].split())
                if kind == "fabricated_quote":
                    adjusted_claim["quote"] = "THIS FABRICATED QUOTATION IS ABSENT FROM ALL RETAINED SOURCES."
                if kind == "wrong_source":
                    adjusted_claim["source_id"] = wrong["id"]
                identifier = f"{example['id']}--{claim['id']}--{kind}"
                cases.append({
                    "case_id": identifier,
                    "topic_id": example["id"], "topic": example["title"],
                    "kind": kind,
                    "question": next(item["text"] for item in questions if item["id"] == claim["question_id"]),
                    "claim": adjusted_claim,
                    "sources": adjusted_sources,
                    "questions": deepcopy(questions),
                    "gold": gold,
                    "gold_method": "deterministic_fixture_mutation",
                })
            semantic_probes.append({
                "case_id": f"{example['id']}--{claim['id']}--semantic_inversion",
                "topic": example["title"],
                "original_claim": claim["text"],
                "mutated_claim": "This quoted passage proves the opposite of the original assertion, without further context.",
                "unchanged_quote": claim["quote"],
                "risk": "Quotation presence cannot detect an unsupported interpretation.",
                "ground_truth": "not_human_adjudicated",
            })
    return cases, semantic_probes


def build_suite() -> dict:
    cases, blindspots = _fixture_cases()
    stable = [{"id": item["case_id"], "topic": item["topic_id"], "kind": item["kind"],
               "claim": item["claim"], "sources": item["sources"], "questions": item["questions"],
               "gold": item["gold"]} for item in cases]
    canonical = json.dumps(stable, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return {
        "version": SUITE_VERSION,
        "sha256": sha256(canonical.encode("utf-8")).hexdigest(),
        "cases": cases,
        "blindspot_probes": blindspots,
        "topics": len({item["topic_id"] for item in cases}),
        "scope": SCOPE,
        "label_provenance": "generated_from_documented_fixture_mutations",
        "human_reviewed": False,
    }


def case_input(case: dict) -> dict:
    """Return only input features, never gold or mutation kind (for blinded model prompts)."""
    return {
        "question": case["question"],
        "claim": case["claim"]["text"],
        "quoted_passage": case["claim"]["quote"],
        "claimed_source_id": case["claim"]["source_id"],
        "research_question_id": case["claim"]["question_id"],
        "sources": [{"id": s["id"], "title": s["title"], "text": s.get("excerpt", "")}
                    for s in case["sources"]],
        "known_research_question_ids": [q["id"] for q in case["questions"]],
    }


def _decide(case: dict, system: str) -> str:
    claim = case["claim"]
    source_ids = {s["id"] for s in case["sources"]}
    question_ids = {q["id"] for q in case["questions"]}
    identifiers_ok = (claim.get("source_id") in source_ids and
                      claim.get("question_id") in question_ids and
                      bool(str(claim.get("quote", "")).strip()))
    if system == "id_only":
        accepted = identifiers_ok
    elif system == "literal":
        source = next((s for s in case["sources"] if s["id"] == claim["source_id"]), {})
        accepted = identifiers_ok and claim["quote"] in source.get("excerpt", "")
    elif system == "groundwork":
        verified = verify_claims([claim], case["sources"], case["questions"])
        accepted = len(verified) == 1 and verified[0].get("evidence_status") == "verified"
    else:
        raise ValueError("Unknown benchmark system.")
    return "accepted" if accepted else "rejected"


def score_predictions(suite: dict, responses: list[dict]) -> dict:
    """Compute abstention-aware provenance metrics; omitted cases are abstentions."""
    if not isinstance(responses, list):
        raise ValueError("Predictions must be a list.")
    cases = suite["cases"]
    known = {case["case_id"]: case for case in cases}
    if len(known) != len(cases):
        raise ValueError("Benchmark case identifiers are not unique.")
    seen: dict[str, str] = {}
    for row in responses:
        if not isinstance(row, dict):
            raise ValueError("Every prediction must be an object.")
        case_id, decision = row.get("case_id"), row.get("decision")
        if not isinstance(case_id, str) or case_id not in known:
            raise ValueError("Unknown benchmark case ID.")
        if case_id in seen:
            raise ValueError("Duplicate benchmark case ID.")
        if decision not in DECISIONS:
            raise ValueError("Decision must be accepted, rejected, or abstain.")
        seen[case_id] = decision
    counted = Counter()
    rows = []
    for case in cases:
        gold = case["gold"]
        guess = seen.get(case["case_id"], "abstain")
        if guess == "abstain":
            bucket = "abstain_positive" if gold == "accepted" else "abstain_negative"
        elif guess == "accepted":
            bucket = "tp" if gold == "accepted" else "fp"
        else:
            bucket = "tn" if gold == "rejected" else "fn"
        counted[bucket] += 1
        rows.append({"case_id": case["case_id"], "expected": gold,
                     "predicted": guess, "correct": guess == gold})
    total = len(cases)
    if not total:
        raise ValueError("The benchmark dataset is empty.")
    tp, fp, fn, tn = [counted[name] for name in ("tp", "fp", "fn", "tn")]
    abstentions = counted["abstain_positive"] + counted["abstain_negative"]
    predicted = total - abstentions
    n_positive = tp + fn + counted["abstain_positive"]
    n_negative = tn + fp + counted["abstain_negative"]
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / n_positive if n_positive else None
    f1 = (2 * precision * recall / (precision + recall)) if precision is not None and recall is not None and precision + recall else (0.0 if precision is not None and recall is not None else None)
    return {
        "total": total, "predicted": predicted, "abstentions": abstentions,
        "coverage": predicted / total,
        "accuracy_all_cases": (tp + tn) / total,
        "accuracy_on_answered": (tp + tn) / predicted if predicted else None,
        "precision": precision, "recall": recall, "f1": f1,
        "false_acceptance_rate": fp / n_negative if n_negative else None,
        "confusion": {name: counted[name] for name in
                      ("tp", "tn", "fp", "fn", "abstain_positive", "abstain_negative")},
        "rows": rows,
    }


def evaluate_benchmark(*, include_inputs: bool = False) -> dict:
    suite = build_suite()
    system_outputs = {}
    rows_by_id = {}
    for identifier, label, description in SYSTEMS:
        predictions = [{"case_id": case["case_id"], "decision": _decide(case, identifier)}
                       for case in suite["cases"]]
        result = score_predictions(suite, predictions)
        system_outputs[identifier] = {"id": identifier, "name": label, "description": description,
                                      "metrics": {key: value for key, value in result.items() if key != "rows"}}
        rows_by_id[identifier] = {row["case_id"]: row for row in result["rows"]}
    return {
        "dataset": {
            "name": "GroundWork constructed provenance suite",
            "version": suite["version"], "sha256": suite["sha256"],
            "total": len(suite["cases"]), "topics": suite["topics"],
            "distribution": dict(Counter(c["kind"] for c in suite["cases"])),
            "positive": sum(c["gold"] == "accepted" for c in suite["cases"]),
            "negative": sum(c["gold"] == "rejected" for c in suite["cases"]),
            "label_provenance": suite["label_provenance"], "human_reviewed": False,
        },
        "scope": suite["scope"],
        "systems": list(system_outputs.values()),
        "case_rows": [{
            "case_id": case["case_id"], "topic": case["topic"],
            "kind": case["kind"], "claim": case["claim"]["text"],
            "quote": case["claim"]["quote"], "source_id": case["claim"]["source_id"],
            "source_excerpt": next((s.get("excerpt", "") for s in case["sources"]
                                    if s["id"] == case["claim"]["source_id"]), ""),
            "gold": case["gold"],
            "predictions": {system_id: rows[case["case_id"]]["predicted"]
                            for system_id, rows in rows_by_id.items()},
        } for case in suite["cases"]],
        "semantic_limitations": {
            "unscored_probes": len(suite["blindspot_probes"]),
            "examples": suite["blindspot_probes"][:3],
            "notice": "Meaning-inversion demonstrations are excluded from scores because source-presence validation cannot resolve their semantics.",
        },
        "not_measured": [
            "factual accuracy or semantic entailment",
            "quality of independently retrieved sources",
            "answer-level completeness or generation quality",
            "single-shot model performance (requires a separate real provider run)",
            "model token cost or end-to-end latency",
        ],
    }


def review_template() -> dict:
    """Blank semantic adjudication worksheet. Contains no automatic gold labels."""
    suite = build_suite()
    return {
        "suite_sha256": suite["sha256"], "version": suite["version"],
        "instructions": (
            "Independent reviewers: inspect the original page and complete context, "
            "not only the excerpt. Use supported/contradicted/insufficient_evidence; "
            "include reviewer initials, dated justification and a source reference. "
            "These labels are NOT used in the automatic provenance score."
        ),
        "annotations": [{
            "case_id": case["case_id"], "claim": case["claim"]["text"],
            "source_url": next((s["url"] for s in case["sources"] if s["id"] == case["claim"]["source_id"]), None),
            "reviewer": None, "reviewed_at": None, "semantic_label": None, "justification": "",
        } for case in suite["cases"]],
    }


def summarize_session_runs(runs: list[dict]) -> dict:
    """Telemetry for the current browser owner only; never aggregate other users."""
    summary = []
    for mode in ("demo", "live"):
        matched = [item for item in runs if item.get("mode") == mode]
        completed = [item for item in matched if item.get("status") == "completed"]
        timings = [r["metrics"]["duration_ms"] for r in completed
                   if isinstance(r.get("metrics"), dict)
                   and isinstance(r["metrics"].get("duration_ms"), (int, float))
                   and not isinstance(r["metrics"]["duration_ms"], bool)
                   and r["metrics"]["duration_ms"] >= 0]
        covered = [r["metrics"]["coverage"] for r in completed
                   if isinstance(r.get("metrics"), dict)
                   and isinstance(r["metrics"].get("coverage"), (int, float))
                   and not isinstance(r["metrics"]["coverage"], bool)
                   and 0 <= r["metrics"]["coverage"] <= 1]
        summary.append({
            "mode": mode, "runs_seen": len(matched), "completed": len(completed),
            "failed": sum(r.get("status") == "failed" for r in matched),
            "duration_observed": len(timings),
            "mean_run_duration_ms": round(sum(timings) / len(timings), 1) if timings else None,
            "plan_question_coverage_observed": len(covered),
            "mean_plan_question_coverage": round(sum(covered) / len(covered), 4) if covered else None,
            "cost_usd": None,
        })
    return {
        "scope": "Only recent runs belonging to this browser session; not the public benchmark dataset.",
        "history_rows_sampled": len(runs), "groups": summary,
        "notes": [
            "Run duration is the recorded backend job duration, not page load or model-only latency.",
            "Plan-question coverage is a workflow progress measure, not answer accuracy.",
            "No USD cost is computed without provider-specific, dated pricing information.",
            "Free hosted SQLite storage may reset between redeployments.",
        ],
    }
