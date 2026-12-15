"""Evidence Integrity Lab: assertions about real behavior, not a truth score."""

from copy import deepcopy
import json
import time

import pytest
from fastapi.testclient import TestClient

from groundwork.config import Settings
from server.app import ServerConfig, create_app
from server.integrity_lab import audit_run


def completed(client, example_id="rag-vs-finetuning"):
    response = client.post("/api/runs", json={"mode": "demo", "example_id": example_id})
    assert response.status_code == 202
    run_id = response.json()["id"]
    for _ in range(300):
        item = client.get(f"/api/runs/{run_id}").json()
        if item["status"] == "completed":
            return item
        if item["status"] in {"failed", "cancelled"}:
            pytest.fail(f"Demo did not complete: {item.get('error')}")
        time.sleep(.01)
    pytest.fail("Demo did not complete")


@pytest.mark.parametrize("example_id", ["rag-vs-finetuning", "sqlite-vs-postgres", "agents-vs-workflows"])
def test_audit_reproduces_consistent_provenance_checks(tmp_path, example_id):
    app = create_app(settings=Settings(demo_step_delay=0), config=ServerConfig(data_dir=tmp_path))
    with TestClient(app) as client:
        run = completed(client, example_id)
        result = client.get(f"/api/runs/{run['id']}/audit")
        assert result.status_code == 200, result.text
        audit = result.json()
        assert audit["run_id"] == run["id"]
        assert audit["scope"] and "not" in audit["scope"].lower()
        assert audit["summary"]["total_claims"] == len(run["claims"])
        assert audit["summary"]["quote_matches"] == len(run["claims"])
        assert audit["summary"]["checks_passed"] == audit["summary"]["checks_total"]
        assert audit["summary"]["tampering_detected"] == audit["summary"]["tampering_tested"]
        assert audit["summary"]["tampering_tested"] >= 3
        assert len(audit["review_queue"]) >= len(run["claims"])
        inversion = next(a for a in audit["attacks"] if a["id"] == "semantic-inversion")
        assert inversion["expected_detection"] is False
        assert inversion["detected"] is False
        assert len(audit["summary"]["source_domains"]) >= 1
        exported = client.get(f"/api/runs/{run['id']}/audit?download=true")
        assert exported.status_code == 200
        assert json.loads(exported.content)["run_id"] == run["id"]
        assert exported.headers["content-disposition"].startswith("attachment;")
        assert "no-store" == result.headers["cache-control"]


def test_audit_does_not_mutate_saved_run(tmp_path):
    app = create_app(settings=Settings(demo_step_delay=0), config=ServerConfig(data_dir=tmp_path))
    with TestClient(app) as client:
        before = completed(client)
        for _ in range(3):
            assert client.get(f"/api/runs/{before['id']}/audit").status_code == 200
        after = client.get(f"/api/runs/{before['id']}").json()
        assert after == before


def test_audit_rechecks_tampered_data_not_stored_status_flags(tmp_path):
    app = create_app(settings=Settings(demo_step_delay=0), config=ServerConfig(data_dir=tmp_path))
    with TestClient(app) as client:
        baseline = completed(client)
    tampered = deepcopy(baseline)
    tampered["claims"][0]["quote"] = "This is not present in the saved source."
    tampered["claims"][0]["evidence_status"] = "verified"
    audit = audit_run(tampered)
    assert next(c for c in audit["checks"] if c["id"] == "quotes")["passed"] is False
    assert next(c for c in audit["checks"] if c["id"] == "report")["passed"] is False
    assert any(item["kind"] == "mechanical" for item in audit["review_queue"])


def test_report_citation_and_limitations_downgrade_audit(tmp_path):
    app = create_app(settings=Settings(demo_step_delay=0), config=ServerConfig(data_dir=tmp_path))
    with TestClient(app) as client:
        baseline = completed(client)
    tampered = deepcopy(baseline)
    tampered["report"]["sections"][0]["paragraphs"][0]["claim_ids"] = ["not-a-claim"]
    tampered["report"]["limitations"] = []
    audit = audit_run(tampered)
    checks = {entry["id"]: entry["passed"] for entry in audit["checks"]}
    assert checks["quotes"] is True
    assert checks["report"] is False
    assert checks["limitations"] is False


def test_session_isolation_and_incomplete_run_protections(tmp_path):
    app = create_app(settings=Settings(demo_step_delay=0), config=ServerConfig(data_dir=tmp_path))
    with TestClient(app) as owner:
        run = completed(owner)
        stranger = TestClient(app)
        try:
            assert stranger.get(f"/api/runs/{run['id']}/audit").status_code == 404
            assert stranger.get(f"/api/runs/{run['id']}/audit?download=true").status_code == 404
        finally:
            stranger.close()
        def mark_running(item):
            item["status"] = "running"
        app.state.store.update(run["id"], mark_running)
        assert owner.get(f"/api/runs/{run['id']}/audit").status_code == 409


def test_missing_run_is_404(tmp_path):
    app = create_app(settings=Settings(demo_step_delay=0), config=ServerConfig(data_dir=tmp_path))
    with TestClient(app) as client:
        assert client.get("/api/runs/not-real/audit").status_code == 404
