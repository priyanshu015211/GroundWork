"""Run-scoped provenance audit and non-destructive adversarial probes.

This measures deterministic link/quote consistency, not factual truth or
whether a quotation semantically entails its associated claim.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from urllib.parse import urlsplit

from groundwork.verification import quote_matches, validate_report, verify_claims


SCOPE = (
    "These are mechanical provenance checks over retained source snapshots. "
    "They do not validate source credibility, factual accuracy, semantic "
    "entailment, timeliness, or the completeness of retrieval."
)


def _check(identifier: str, title: str, passed: bool, detail: str) -> dict:
    return {"id": identifier, "title": title, "passed": bool(passed), "detail": detail}


def _paragraphs(report: dict) -> list[dict]:
    return [paragraph for section in report.get("sections", []) if isinstance(section, dict)
            for paragraph in section.get("paragraphs", []) if isinstance(paragraph, dict)]


def _domains(sources: list[dict]) -> dict[str, int]:
    # Domains are an observable distribution, not a measure of independence.
    counts: Counter[str] = Counter()
    for source in sources:
        try:
            host = urlsplit(str(source.get("url") or "")).hostname
        except ValueError:
            host = None
        if host:
            counts[host.lower().removeprefix("www.")] += 1
    return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))


def _attack(identifier: str, title: str, note: str, *, detected: bool,
            expected: bool = True, applicable: bool = True) -> dict:
    return {
        "id": identifier, "title": title,
        "detected": bool(detected), "expected_detection": expected,
        "applicable": applicable, "explanation": note,
    }


def _attacks(run: dict, claims: list[dict], report: dict) -> list[dict]:
    """Recheck deep-copied, tampered data; never update the saved run."""
    sources, questions = run.get("sources") or [], run.get("questions") or []
    attacks: list[dict] = []
    if claims:
        forged = deepcopy(claims)
        forged[0]["quote"] = "GroundWork audit probe: nonexistent fabricated source passage 7f93ab."
        checked = verify_claims(forged, sources, questions)
        detected = checked[0].get("evidence_status") == "unverified"
        attacks.append(_attack(
            "fabricated-quote", "Fabricate a source quotation",
            "Replace a stored quote with an invented passage. The verifier must reject its source match.",
            detected=detected,
        ))

        first = claims[0]
        wrong = next((src for src in sources if src.get("id") != first.get("source_id") and
                      not quote_matches(first.get("quote", ""), src.get("content") or src.get("excerpt", ""))), None)
        if wrong is not None:
            swapped = deepcopy(claims)
            swapped[0]["source_id"] = wrong["id"]
            checked = verify_claims(swapped, sources, questions)
            attacks.append(_attack(
                "swapped-source", "Reattribute a quote to another source",
                "A real quotation is assigned to a different source that does not contain it.",
                detected=checked[0].get("evidence_status") == "unverified",
            ))
        else:
            attacks.append(_attack(
                "swapped-source", "Reattribute a quote to another source",
                "Not tested: this run has no alternate source without the same quotation.",
                detected=False, applicable=False,
            ))

        # Inverting the claim's interpretation leaves the quote intact. The
        # verifier is intentionally NOT an entailment model; display this miss.
        reversed_claim = deepcopy(claims)
        reversed_claim[0]["text"] = "It is false that " + reversed_claim[0]["text"]
        checked = verify_claims(reversed_claim, sources, questions)
        attacks.append(_attack(
            "semantic-inversion", "Invert a claim without changing its quote",
            "Known blind spot: valid source text can be attached to a misleading interpretation. "
            "A reviewer must assess whether the quote actually supports the claim.",
            detected=checked[0].get("evidence_status") == "unverified", expected=False,
        ))

    paragraphs = _paragraphs(report)
    if paragraphs:
        broken = deepcopy(report)
        _paragraphs(broken)[0]["claim_ids"] = ["__invalid_audit_citation__"]
        attacks.append(_attack(
            "broken-citation", "Point a paragraph to a missing claim",
            "The report validator must flag a reference to a nonexistent or unmatched claim.",
            detected=bool(validate_report(broken, verify_claims(claims, sources, questions))),
        ))
        uncited = deepcopy(report)
        _paragraphs(uncited)[0]["claim_ids"] = []
        attacks.append(_attack(
            "citation-removed", "Remove citations from a report paragraph",
            "The report validator must reject a paragraph with no claim references.",
            detected=bool(validate_report(uncited, verify_claims(claims, sources, questions))),
        ))
    return attacks


def audit_run(run: dict) -> dict:
    """Create a read-only, deterministic report for a saved research run."""
    sources = run.get("sources") or []
    claims = run.get("claims") or []
    questions = run.get("questions") or []
    report = run.get("report") if isinstance(run.get("report"), dict) else {}
    checked = verify_claims(claims, sources, questions)
    matched = [claim for claim in checked if claim.get("evidence_status") == "verified"]
    issues = validate_report(report, checked)
    paragraphs = _paragraphs(report)
    references = [reference for p in paragraphs for reference in (p.get("claim_ids") or [])
                  if isinstance(reference, str)]
    known = {claim.get("id") for claim in matched}
    cited = {ref for ref in references if ref in known}
    source_counts = Counter(claim.get("source_id") for claim in matched)
    dominant = max(source_counts.values(), default=0)
    question_ids = [item.get("id") for item in questions]
    claim_ids = [item.get("id") for item in claims]
    source_ids = [item.get("id") for item in sources]

    def unique_ids(values: list) -> bool:
        return all(isinstance(item, str) and item.strip() for item in values) and len(values) == len(set(values))

    checks = [
        _check("unique-ids", "Unambiguous identifiers",
               bool(questions and sources and claims) and all(unique_ids(x) for x in (question_ids, source_ids, claim_ids)),
               "Question, source, and claim identifiers must be unique and nonempty."),
        _check("quotes", "Source quotations are present",
               bool(claims) and len(matched) == len(claims),
               f"{len(matched)} of {len(claims)} claims match stored source text and have valid references."),
        _check("report", "Report citations resolve",
               bool(report) and not issues,
               "All report paragraphs have known, quote-matched references." if not issues else "; ".join(issues[:3])),
        _check("limitations", "Research limits are disclosed",
               bool(report.get("limitations")),
               "The report lists its limitations." if report.get("limitations") else "No explicit limitations were recorded."),
    ]

    review_queue = []
    for claim in checked:
        if claim.get("evidence_status") != "verified":
            review_queue.append({
                "id": f"unmatched-{claim.get('id')}", "kind": "mechanical", "priority": "high",
                "title": f"Unmatched provenance: {claim.get('id', 'unknown')}",
                "detail": claim.get("reason", "The quote or its reference did not validate."),
                "claim_id": claim.get("id"), "source_id": claim.get("source_id"),
            })
        else:
            review_queue.append({
                "id": f"meaning-{claim.get('id')}", "kind": "human-review", "priority": "review",
                "title": f"Does the quotation support {claim.get('id', 'the claim')}?",
                "detail": "The quote matches, but its meaning, context, and source credibility need human review.",
                "claim_id": claim.get("id"), "source_id": claim.get("source_id"),
            })
    if dominant and len(matched) > 1 and dominant / len(matched) >= 0.6:
        review_queue.insert(0, {
            "id": "concentration", "kind": "concentration", "priority": "review",
            "title": "Most claims rely on one source",
            "detail": f"{dominant} of {len(matched)} quote-matched claims link to one stored source. "
                      "Check whether other sources independently corroborate the key conclusions.",
            "claim_id": None, "source_id": source_counts.most_common(1)[0][0],
        })
    for idx, gap in enumerate(run.get("gaps") or []):
        review_queue.append({
            "id": f"gap-{idx}", "kind": "open-question", "priority": "review",
            "title": "Unresolved research question", "detail": str(gap),
            "claim_id": None, "source_id": None,
        })

    attacks = _attacks(run, claims, report)
    counts = _domains(sources)
    return {
        "schema_version": "1.0", "run_id": run.get("id"), "topic": run.get("topic"),
        "mode": run.get("mode"), "generated_at": datetime.now(timezone.utc).isoformat(),
        "scope": SCOPE,
        "summary": {
            "checks_passed": sum(item["passed"] for item in checks),
            "checks_total": len(checks),
            "quote_matches": len(matched), "total_claims": len(claims),
            "report_paragraphs": len(paragraphs),
            "cited_paragraphs": sum(bool(p.get("claim_ids")) for p in paragraphs),
            "cited_claims": len(cited), "total_sources": len(sources),
            "distinct_domains": len(counts), "source_domains": counts,
            "unresolved_gaps": len(run.get("gaps") or []),
            "tampering_detected": sum(a["detected"] for a in attacks if a["applicable"] and a["expected_detection"]),
            "tampering_tested": sum(a["applicable"] and a["expected_detection"] for a in attacks),
        },
        "checks": checks, "review_queue": review_queue, "attacks": attacks,
        "known_limitations": [
            "Quote presence is not semantic entailment or a fact check.",
            "Source domains do not demonstrate independence or reliability.",
            "Saved excerpts may omit context from the original web page.",
            "This audit has no external verification, live fetch, or model judgement.",
        ],
    }
