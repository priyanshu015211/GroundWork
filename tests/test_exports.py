from server.exports import export_run, render_html, safe_link


def malicious_run():
    return {
        "id": "safe-run-id", "topic": "Research <script>alert(1)</script>", "mode": "demo",
        "created_at": "2026-12-13T00:00:00Z",
        "report": {
            "title": "<script>alert(1)</script>", "summary": '<img src=x onerror="alert(1)">',
            "sections": [{"heading": "<unsafe>", "paragraphs": [{"text": "<b>untrusted text</b>", "claim_ids": ["c1", "missing"]}]}],
            "limitations": ["<script>unsafe</script>"], "markdown": "# Report",
        },
        "claims": [{"id": "c1", "text": "<script>claim</script>", "source_id": "s1", "quote": "<unsafe>", "evidence_status": "unverified"}],
        "sources": [{"id": "s1", "title": "<source>", "url": "javascript:alert(1)"}],
        "gaps": [], "warnings": [],
    }


def test_html_export_escapes_source_and_model_content():
    html = render_html(malicious_run())
    assert "<script>" not in html
    assert "<img src=x" not in html
    assert 'href="javascript:' not in html
    assert "&lt;script&gt;" in html
    assert 'href="#claim-c1"' in html
    assert 'href="#claim-missing"' not in html
    assert "Curated demonstration" in html


def test_export_link_policy_rejects_executable_and_credential_urls():
    assert safe_link("javascript:alert(1)") is None
    assert safe_link("data:text/html,hello") is None
    assert safe_link("https://name:password@example.com") is None
    assert safe_link("https://www.sqlite.org/wal.html") == "https://www.sqlite.org/wal.html"


def test_export_names_are_derived_from_run_ids():
    content, media, name = export_run(malicious_run(), "markdown")
    assert content == "# Report"
    assert media == "text/markdown"
    assert name == "groundwork-safe-run.md"
