"""Portable exports rendered from structured data, never untrusted raw HTML."""

from __future__ import annotations

import html
import json
from urllib.parse import urlsplit


def safe_link(value: str) -> str | None:
    try:
        parsed = urlsplit(value)
        if parsed.scheme in {"http", "https"} and parsed.hostname and not parsed.username and not parsed.password:
            return value
    except (ValueError, TypeError):
        pass
    return None


def render_html(run: dict) -> str:
    e = lambda text: html.escape(str(text), quote=True)
    report = run.get("report") or {}
    claims = {item["id"]: item for item in run.get("claims", [])}
    sources = {item["id"]: item for item in run.get("sources", [])}
    body = [
        '<header><a class="brand" href="#top">◈ GroundWork</a><span>Research you can trace</span></header>',
        f'<main id="top"><div class="eyebrow">{e(run["mode"])} research · {e(run["created_at"][:10])}</div>',
        f'<h1>{e(report.get("title", run["topic"]))}</h1>',
        f'<p class="summary">{e(report.get("summary", ""))}</p>',
    ]
    if run["mode"] == "demo":
        body.append('<p class="notice">Curated demonstration using recorded source excerpts. No live research was performed.</p>')
    for section in report.get("sections", []):
        body.append(f'<section><h2>{e(section["heading"])}</h2>')
        for paragraph in section.get("paragraphs", []):
            refs = " ".join(
                f'<a class="citation" href="#claim-{e(cid)}">[{e(cid)}]</a>'
                for cid in paragraph.get("claim_ids", []) if cid in claims
            )
            body.append(f'<p>{e(paragraph["text"])} {refs}</p>')
        body.append("</section>")
    body.append("<section><h2>Limitations and open questions</h2><ul>")
    for limitation in dict.fromkeys(report.get("limitations", []) + run.get("gaps", []) + run.get("warnings", [])):
        body.append(f"<li>{e(limitation)}</li>")
    body.append("</ul></section><section><h2>Evidence ledger</h2>")
    for cid, claim in claims.items():
        source = sources.get(claim.get("source_id"), {})
        url = safe_link(source.get("url", ""))
        link = f'<a href="{e(url)}" rel="noopener noreferrer">{e(source.get("title", "Source"))}</a>' if url else e(source.get("title", "Unknown source"))
        body.append(
            f'<article id="claim-{e(cid)}"><h3>[{e(cid)}] {e(claim["text"])}</h3>'
            f'<blockquote>{e(claim.get("quote", ""))}</blockquote><p>{link}</p>'
            f'<p class="meta">Quote presence: {e(claim.get("evidence_status", "unverified"))}. '
            'A text match is not proof of semantic support or factual accuracy.</p></article>'
        )
    body.append("</section><footer>Generated with GroundWork · Inspect original sources before relying on a conclusion.</footer></main>")
    css = """*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#f8f9f5;color:#20392f;font:16px/1.75 system-ui,sans-serif}header{border-bottom:1px solid #dce2da;padding:22px 6%;display:flex;justify-content:space-between;gap:20px}a{color:#27644e}header a{text-decoration:none;font-weight:750}main{max-width:820px;margin:64px auto;padding:0 28px}h1{font:48px/1.15 Georgia,serif;letter-spacing:-1.5px}h2{font:30px/1.2 Georgia,serif;margin-top:48px}.summary{font-size:20px;color:#4a5f51}.eyebrow,.meta,footer{font-size:13px;color:#617166}.eyebrow{text-transform:uppercase;letter-spacing:2px}.notice{padding:14px 18px;border-left:3px solid #6e9271;background:#eaf0e8}article{border-top:1px solid #dce2da;padding:16px 0}h3{font-size:16px}blockquote{margin:10px 0;padding-left:18px;border-left:2px solid #9eb39c;color:#536557}.citation{font-size:12px;white-space:nowrap}footer{margin:50px 0}@media print{body{background:white}header{padding:10px 0}main{margin:24px auto;padding:0}h1{font-size:32px}h2{font-size:23px}a{color:inherit}a[href^="http"]::after{content:" (" attr(href) ")";font-size:10px;overflow-wrap:anywhere}article{break-inside:avoid}.notice{background:none}}"""
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + e(report.get("title", run["topic"])) + "</title><style>" + css + "</style></head><body>" + "".join(body) + "</body></html>"


def export_run(run: dict, fmt: str) -> tuple[str, str, str]:
    name = f"groundwork-{run['id'][:8]}"
    if fmt == "html":
        return render_html(run), "text/html", name + ".html"
    if fmt == "json":
        return json.dumps(run, ensure_ascii=False, indent=2), "application/json", name + ".json"
    if fmt == "markdown":
        report = run.get("report") or {}
        return report.get("markdown", ""), "text/markdown", name + ".md"
    raise ValueError("Unsupported export format.")
