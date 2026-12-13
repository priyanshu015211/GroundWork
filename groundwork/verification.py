"""Deterministic provenance checks, deliberately separate from model judgment.

These checks establish quote presence and reference integrity. They do NOT
establish truth, semantic entailment, source quality, or answer correctness.
"""

from copy import deepcopy
from collections import Counter
import re
import unicodedata

from groundwork.clients.search import canonicalize_url


def normalize_text(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split())


def quote_matches(quote: str, content: str) -> bool:
    if not isinstance(quote, str) or not isinstance(content, str):
        return False
    normalized = normalize_text(quote)
    return bool(normalized) and normalized in normalize_text(content)


def verify_claims(claims: list[dict], sources: list[dict], questions: list[dict] | None = None) -> list[dict]:
    source_counts = Counter(source.get("id") for source in sources if isinstance(source.get("id"), str))
    claim_counts = Counter(claim.get("id") for claim in claims if isinstance(claim.get("id"), str))
    by_id = {source.get("id"): source for source in sources if isinstance(source.get("id"), str)}
    known_questions = {q.get("id") for q in questions} if questions is not None else None
    result = []
    for original in claims:
        item = deepcopy(original)
        source_id = item.get("source_id")
        source = by_id.get(source_id) if isinstance(source_id, str) else None
        reason = "Quote is present in the stored source text after whitespace normalization."
        valid = True
        if not isinstance(item.get("id"), str) or claim_counts[item["id"]] != 1:
            valid, reason = False, "Claim identifier is missing or duplicated."
        elif not isinstance(item.get("text"), str) or not item["text"].strip():
            valid, reason = False, "Claim text is empty."
        elif not source:
            valid, reason = False, "Referenced source does not exist."
        elif source_counts[source_id] != 1:
            valid, reason = False, "Referenced source identifier is duplicated."
        elif not canonicalize_url(source.get("url")):
            valid, reason = False, "Source URL is not a public HTTP(S) link."
        elif known_questions is not None and item.get("question_id") not in known_questions:
            valid, reason = False, "Referenced research question does not exist."
        elif not quote_matches(item.get("quote"), source.get("content") or source.get("excerpt", "")):
            valid, reason = False, "Quote could not be found in the stored source text."
        item["evidence_status"] = "verified" if valid else "unverified"
        item["reason"] = reason
        result.append(item)
    return result


def validate_report(report: dict, claims: list[dict]) -> list[str]:
    """Return structural/citation errors; do not treat a valid ID as entailment."""
    errors = []
    known = {c["id"] for c in claims if c.get("evidence_status") == "verified"}
    if not isinstance(report, dict):
        return ["Report must be a JSON object."]
    if not isinstance(report.get("title"), str) or not report["title"].strip():
        errors.append("Report title is missing.")
    sections = report.get("sections")
    if not isinstance(sections, list) or not sections:
        return errors + ["Report must contain at least one cited section."]
    for index, section in enumerate(sections):
        if not isinstance(section, dict) or not isinstance(section.get("heading"), str):
            errors.append(f"Section {index + 1} has no heading.")
            continue
        paragraphs = section.get("paragraphs")
        if not isinstance(paragraphs, list) or not paragraphs:
            errors.append(f"Section {index + 1} has no paragraphs.")
            continue
        for paragraph in paragraphs:
            if not isinstance(paragraph, dict) or not isinstance(paragraph.get("text"), str) or not paragraph["text"].strip():
                errors.append(f"Section {index + 1} contains an empty paragraph.")
                continue
            citations = paragraph.get("claim_ids")
            if not isinstance(citations, list) or not citations:
                errors.append(f"Section {index + 1} contains a paragraph without claim citations.")
            elif any(not isinstance(cid, str) or cid not in known for cid in citations):
                errors.append(f"Section {index + 1} cites an unknown or unmatched claim.")
            if re.search(r"\[(?:\d+|[cs]\d+)\]", paragraph["text"]):
                errors.append(f"Section {index + 1} contains inline citation markers; use claim_ids only.")
    return list(dict.fromkeys(errors))


def calculate_metrics(result: dict, *, llm_calls: int = 0, search_calls: int = 0,
                      input_tokens: int = 0, output_tokens: int = 0, duration_ms: int = 0) -> dict:
    claims = result.get("claims", [])
    verified = [c for c in claims if c.get("evidence_status") == "verified"]
    questions = result.get("questions", [])
    known = {c["id"] for c in verified}
    citations = []
    for section in (result.get("report") or {}).get("sections", []):
        for paragraph in section.get("paragraphs", []):
            refs = paragraph.get("claim_ids", [])
            if isinstance(refs, list):
                citations.extend(refs)
    answered = sum(q.get("status") == "answered" for q in questions)
    return {
        "sources": len(result.get("sources", [])), "claims": len(claims),
        "verified_claims": len(verified),
        "quote_match_rate": len(verified) / len(claims) if claims else 0.0,
        "citation_validity": sum(isinstance(c, str) and c in known for c in citations) / len(citations) if citations else 0.0,
        "coverage": answered / len(questions) if questions else 0.0,
        "duration_ms": max(0, int(duration_ms)), "llm_calls": llm_calls,
        "search_calls": search_calls, "input_tokens": input_tokens, "output_tokens": output_tokens,
    }


def render_markdown(report: dict, claims: list[dict], sources: list[dict], *, mode: str = "live") -> str:
    """Create a portable report with deterministic source numbering."""
    claim_map = {c["id"]: c for c in claims}
    numbers = {source["id"]: index + 1 for index, source in enumerate(sources)}
    label = "Curated demo · stored source excerpts; no live searches" if mode == "demo" else "Live research · model-generated synthesis"
    lines = [f"# {_plain(report['title'])}", "", f"> {label}", "", _plain(report.get("summary", "")), ""]
    for section in report.get("sections", []):
        lines.extend([f"## {_plain(section['heading'])}", ""])
        for paragraph in section.get("paragraphs", []):
            refs = sorted({numbers[claim_map[cid]["source_id"]] for cid in paragraph.get("claim_ids", [])
                           if cid in claim_map and claim_map[cid]["source_id"] in numbers})
            lines.extend([f"{_plain(paragraph['text'])} {' '.join(f'[{n}]' for n in refs)}".strip(), ""])
    lines.extend(["## Limitations", ""])
    for limitation in report.get("limitations", []):
        lines.append(f"- {_plain(limitation)}")
    lines.extend(["- Quote matching checks text presence; it does not prove a claim is true or that its source supports the interpretation.", "", "## Sources", ""])
    for source in sources:
        url = canonicalize_url(source.get("url"))
        if url:
            lines.append(f"{numbers[source['id']]}. {_plain(source['title'])} — <{url}> (snapshot: {_plain(source.get('retrieved_at', 'unknown'))})")
    lines.extend(["", "## Evidence ledger", ""])
    for claim in claims:
        lines.append(f"- **{_plain(claim['id'])}**: {_plain(claim['text'])} | Source [{numbers.get(claim.get('source_id'), '?')}] | {'quote matched' if claim.get('evidence_status') == 'verified' else 'unmatched; excluded from writing'}")
    return "\n".join(lines).strip() + "\n"


def _plain(value: str) -> str:
    # Generated prose is plain text, not trusted markdown or HTML.
    value = str(value).replace("\r", " ").replace("\n", " ")
    return re.sub(r"([\\`*_{}\[\]<>])", r"\\\1", value)
