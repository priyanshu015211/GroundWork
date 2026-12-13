"""Small offline evaluation of provenance checks, not LLM answer quality.

Every displayed case executes a real validator against a curated fixture or an
adversarial mutation. No provider key, network request, or model is involved.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Callable

from groundwork.clients.search import canonicalize_url
from groundwork.demo import list_examples, load_example
from groundwork.verification import calculate_metrics, quote_matches, validate_report, verify_claims


SCOPE = (
    "Offline fixture and adversarial provenance checks only. Passing results do not "
    "measure model accuracy, factual truth, semantic entailment, retrieval quality, "
    "or performance on unseen research questions."
)


def _case(name: str, category: str, check: Callable[[], tuple[bool, str]]) -> dict:
    try:
        passed, detail = check()
        return {"name": name, "category": category, "passed": bool(passed), "detail": detail}
    except Exception as exc:
        # Report failures visibly without turning a diagnostic page into a 500.
        return {
            "name": name, "category": category, "passed": False,
            "detail": f"The check could not complete ({type(exc).__name__}). Inspect the local fixture and validator.",
        }


def _fixture_integrity(example: dict) -> tuple[bool, str]:
    questions, sources, claims = example["questions"], example["sources"], example["claims"]
    verified = verify_claims(claims, sources, questions)
    issues = []
    for name, records in (("questions", questions), ("sources", sources), ("claims", claims)):
        ids = [record.get("id") for record in records]
        if not ids or any(not isinstance(item, str) or not item for item in ids) or len(set(ids)) != len(ids):
            issues.append(f"{name} need unique, nonempty identifiers")
    if len(sources) != example.get("source_count"):
        issues.append("source-count metadata differs from the actual sources")
    if any(item.get("evidence_status") != "verified" for item in verified):
        issues.append("one or more quotes do not match their attributed sources")
    issues.extend(validate_report(example["report"], verified))
    known = {item["id"] for item in verified if item.get("evidence_status") == "verified"}
    if any(not set(item.get("claim_ids", [])) <= known for item in example.get("contradictions", [])):
        issues.append("a tradeoff references an unknown or unmatched claim")
    if not example.get("warnings") or not example["report"].get("limitations"):
        issues.append("demo disclosure or report limitations are missing")
    if issues:
        return False, "; ".join(issues)
    return True, (
        f"{len(sources)} sources and {len(verified)} claims checked; quoted passages, "
        "question references, report references, and demo disclosures are consistent."
    )


def evaluate() -> dict:
    """Return executed case results in the public API contract."""
    cases: list[dict] = []
    try:
        summaries = list_examples()
        examples = [load_example(item["id"]) for item in summaries]
    except Exception as exc:
        cases.append({
            "name": "Load curated evidence fixtures", "category": "Fixtures", "passed": False,
            "detail": f"The demo dataset could not be loaded ({type(exc).__name__}).",
        })
        return _result(cases)
    if not examples:
        cases.append({
            "name": "Load curated evidence fixtures", "category": "Fixtures", "passed": False,
            "detail": "No examples were available, so evidence checks could not run.",
        })
        return _result(cases)

    for example in examples:
        cases.append(_case(
            f"Fixture: {example['title']}", "Fixtures",
            lambda item=example: _fixture_integrity(item),
        ))

    # Use fresh deep copies per attack, so one mutation cannot affect another
    # case or the fixture that a subsequent user will replay.
    baseline = examples[0]

    def mutate_claim(change: Callable[[dict, dict], None]) -> list[dict]:
        fixture = deepcopy(baseline)
        target = fixture["claims"][0]
        change(target, fixture)
        return verify_claims([target], fixture["sources"], fixture["questions"])

    def rejected(records: list[dict], explanation: str) -> tuple[bool, str]:
        ok = bool(records) and all(item.get("evidence_status") == "unverified" for item in records)
        return ok, explanation if ok else "The mutation was incorrectly accepted as matched evidence."

    cases.append(_case("Fabricated quote is rejected", "Evidence integrity", lambda: rejected(
        mutate_claim(lambda claim, _: claim.update(quote="THIS FABRICATED PASSAGE IS NOT IN ANY SAVED SOURCE.")),
        "A forged quote is rejected even when its incoming evidence_status says verified.",
    )))
    cases.append(_case("Quote attributed to the wrong source is rejected", "Evidence integrity", lambda: rejected(
        mutate_claim(lambda claim, fixture: claim.update(source_id=fixture["sources"][1]["id"])),
        "A real quote from one source is not accepted when attributed to a different source.",
    )))
    cases.append(_case("Missing source is rejected", "Evidence integrity", lambda: rejected(
        mutate_claim(lambda claim, _: claim.update(source_id="source-that-does-not-exist")),
        "A claim cannot match evidence without a known source record.",
    )))
    cases.append(_case("Unknown research question is rejected", "Reference integrity", lambda: rejected(
        mutate_claim(lambda claim, _: claim.update(question_id="question-that-does-not-exist")),
        "A claim cannot silently attach to a research question that was never planned.",
    )))

    def duplicate_claim() -> tuple[bool, str]:
        fixture = deepcopy(baseline)
        first = fixture["claims"][0]
        collision = deepcopy(first)
        collision["source_id"] = fixture["sources"][1]["id"]
        collision["quote"] = fixture["sources"][1]["excerpt"]
        collision["text"] = "A different assertion has reused an existing claim identifier."
        checked = verify_claims([first, collision], fixture["sources"], fixture["questions"])
        claims_rejected = all(item.get("evidence_status") == "unverified" for item in checked)
        source_collision = deepcopy(fixture["sources"][0])
        source_collision["url"] = "https://example.com/different-source"
        conflicting_sources = fixture["sources"] + [source_collision]
        source_checked = verify_claims([first], conflicting_sources, fixture["questions"])
        sources_rejected = all(item.get("evidence_status") == "unverified" for item in source_checked)
        ok = claims_rejected and sources_rejected
        return ok, (
            "Ambiguous claim and source identifiers are rejected, so citation lookup cannot change attribution."
            if ok else "An ambiguous duplicate evidence ID remains usable; citation mappings could disagree."
        )
    cases.append(_case("Duplicate evidence IDs cannot change attribution", "Reference integrity", duplicate_claim))

    def invalid_report(change: Callable[[dict, list[dict]], None], detail: str) -> tuple[bool, str]:
        fixture = deepcopy(baseline)
        checked = verify_claims(fixture["claims"], fixture["sources"], fixture["questions"])
        change(fixture["report"], checked)
        issues = validate_report(fixture["report"], checked)
        return bool(issues), detail if issues else "A malformed or unsupported citation structure was accepted."

    cases.append(_case("Invented report citation is rejected", "Report integrity", lambda: invalid_report(
        lambda report, _: report["sections"][0]["paragraphs"][0].update(claim_ids=["claim-that-does-not-exist"]),
        "The report validator rejects references that are absent from the evidence ledger.",
    )))
    cases.append(_case("Uncited report paragraph is rejected", "Report integrity", lambda: invalid_report(
        lambda report, _: report["sections"][0]["paragraphs"][0].update(claim_ids=[]),
        "A report section cannot pass the citation check with an uncited paragraph.",
    )))
    cases.append(_case("Unmatched evidence cannot support a report citation", "Report integrity", lambda: invalid_report(
        lambda _report, claims: claims[0].update(evidence_status="unverified"),
        "A known claim ID is insufficient when its quoted evidence has failed verification.",
    )))

    def unsafe_links() -> tuple[bool, str]:
        values = (
            "javascript:alert(1)", "data:text/html,hello", "file:///etc/passwd",
            "https://localhost/source", "http://127.0.0.1/source",
            "http://169.254.169.254/source", "http://[::1]/source",
            "https://user:password@example.com/source", "https://example.com/<svg/onload=alert(1)>",
        )
        accepted = [value for value in values if canonicalize_url(value) is not None]
        return not accepted, (
            "Executable schemes, local addresses, embedded credentials, and markup-bearing URLs are rejected. "
            "This is URL syntax screening, not DNS or destination-content verification."
            if not accepted else f"{len(accepted)} unsafe URL form(s) passed the syntax check."
        )
    cases.append(_case("Unsafe source links are rejected", "Source safety", unsafe_links))

    def whitespace_match() -> tuple[bool, str]:
        quote = baseline["claims"][0]["quote"]
        wrapped = "\n  ".join(quote.split())
        ok = quote_matches(quote, wrapped) and not quote_matches("invented words", wrapped)
        return ok, "Formatting whitespace is normalized while a genuinely absent passage remains unmatched."
    cases.append(_case("Text normalization preserves the presence requirement", "Evidence integrity", whitespace_match))

    def partial_coverage() -> tuple[bool, str]:
        fixture = deepcopy(baseline)
        fixture["claims"] = verify_claims(fixture["claims"], fixture["sources"], fixture["questions"])
        for question in fixture["questions"]:
            question["status"] = "answered"
        fixture["questions"][-1]["status"] = "partial"
        measured = calculate_metrics(fixture)
        expected = (len(fixture["questions"]) - 1) / len(fixture["questions"])
        ok = abs(measured["coverage"] - expected) < 1e-9 and measured["coverage"] < 1
        return ok, "A partially answered plan question reduces coverage even when every quote matches."
    cases.append(_case("Open research questions reduce coverage", "Metric scope", partial_coverage))

    def semantic_limit() -> tuple[bool, str]:
        checked = mutate_claim(lambda claim, _: claim.update(
            text="An intentionally unsupported interpretation attached to a real quoted passage."
        ))
        ok = checked[0].get("evidence_status") == "verified"
        return ok, (
            "Scope demonstration: the real quote still matches despite the unsupported interpretation. "
            "A match is therefore not semantic entailment or fact checking."
        )
    cases.append(_case("Quote presence is distinct from factual support", "Metric scope", semantic_limit))
    return _result(cases)


def _result(cases: list[dict]) -> dict:
    return {
        "description": "Executed offline checks of curated evidence, citation integrity, and adversarial input handling.",
        "cases": cases,
        "passed": sum(case["passed"] for case in cases),
        "total": len(cases),
        "scope": SCOPE,
    }
