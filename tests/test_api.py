"""Exercise real HTTP boundaries and the offline research pipeline."""

import json
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from groundwork.config import Settings
from groundwork.engine import ResearchCancelled
from server.app import ServerConfig, create_app
from server.store import RunStore, utcnow


def make_app(tmp_path, *, engine=None, **options):
    kwargs = {
        "settings": Settings(demo_step_delay=0),
        "config": ServerConfig(data_dir=tmp_path, frontend_dir=tmp_path / "frontend", **options),
    }
    if engine is not None:
        kwargs["engine"] = engine
    return create_app(**kwargs)


def wait_for_run(client, run_id, *, terminal=True):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        response = client.get(f"/api/runs/{run_id}")
        assert response.status_code == 200
        run = response.json()
        if run["status"] in {"completed", "failed", "cancelled"} or not terminal:
            return run
        time.sleep(0.01)
    pytest.fail("Research did not finish within the offline test budget.")


def start_demo(client, example_id="rag-vs-finetuning"):
    response = client.post("/api/runs", json={"mode": "demo", "example_id": example_id})
    assert response.status_code == 202, response.text
    return response.json()


def test_health_does_not_expose_keys_and_sets_private_cookie(tmp_path):
    settings = Settings(gemini_api_key="secret-gemini", anthropic_api_key="secret-claude", tavily_api_key="secret-tavily")
    app = create_app(settings=settings, config=ServerConfig(data_dir=tmp_path))
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert "secret-" not in response.text
        assert response.json()["live_enabled"] is False
        assert response.json()["providers"]["gemini"]["configured"] is True
        assert "HttpOnly" in response.headers["set-cookie"]
        assert "SameSite=lax" in response.headers["set-cookie"]
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("example_id", ["rag-vs-finetuning", "sqlite-vs-postgres", "agents-vs-workflows"])
def test_demo_pipeline_complete_and_exportable(tmp_path, example_id):
    with TestClient(make_app(tmp_path)) as client:
        run = wait_for_run(client, start_demo(client, example_id)["id"])
        assert run["status"] == "completed", run.get("error")
        assert run["progress"] == 100
        assert run["report"]["sections"]
        assert run["report"]["markdown"]
        assert run["claims"] and run["sources"]
        assert run["metrics"]["llm_calls"] == run["metrics"]["search_calls"] == 0
        assert run["metrics"]["quote_match_rate"] == 1
        assert run["metrics"]["coverage"] < 1
        assert all(c["evidence_status"] == "verified" for c in run["claims"])
        stages = {e["stage"] for e in run["events"]}
        assert {"planning", "searching", "extracting", "reviewing", "writing", "completed"} <= stages
        for fmt in ["markdown", "html", "json"]:
            response = client.get(f"/api/runs/{run['id']}/export", params={"format": fmt})
            assert response.status_code == 200
            assert "attachment;" in response.headers["content-disposition"]
            assert len(response.content) > 300
        exported = client.get(f"/api/runs/{run['id']}/export?format=json").json()
        assert exported["id"] == run["id"]
        assert client.get("/api/runs").json()["runs"][0]["id"] == run["id"]


def test_history_persists_across_app_restart(tmp_path):
    with TestClient(make_app(tmp_path)) as client:
        run_id = start_demo(client)["id"]
        assert wait_for_run(client, run_id)["status"] == "completed"
        cookies = dict(client.cookies)
    with TestClient(make_app(tmp_path)) as restarted:
        restarted.cookies.update(cookies)
        assert restarted.get(f"/api/runs/{run_id}").status_code == 200
        assert restarted.get("/api/runs").json()["runs"][0]["id"] == run_id


def test_sessions_cannot_read_mutate_or_export_each_others_runs(tmp_path):
    app = make_app(tmp_path)
    with TestClient(app) as owner:
        run_id = start_demo(owner)["id"]
        wait_for_run(owner, run_id)
        stranger = TestClient(app)
        try:
            assert stranger.get("/api/runs").json() == {"runs": []}
            assert stranger.get(f"/api/runs/{run_id}").status_code == 404
            assert stranger.get(f"/api/runs/{run_id}/export").status_code == 404
            assert stranger.post(f"/api/runs/{run_id}/cancel").status_code == 404
            assert stranger.delete(f"/api/runs/{run_id}").status_code == 404
            assert owner.get(f"/api/runs/{run_id}").status_code == 200
        finally:
            stranger.close()


def cancellable_engine(request, *, settings, emit, cancelled):
    emit({"stage": "planning", "progress": 5, "message": "Waiting in test engine."})
    deadline = time.monotonic() + 3
    while not cancelled() and time.monotonic() < deadline:
        time.sleep(0.005)
    raise ResearchCancelled("Cancelled.")


def test_running_jobs_cancel_and_cannot_be_deleted_or_exported_early(tmp_path):
    with TestClient(make_app(tmp_path, engine=cancellable_engine)) as client:
        run_id = start_demo(client)["id"]
        assert client.delete(f"/api/runs/{run_id}").status_code == 409
        assert client.get(f"/api/runs/{run_id}/export").status_code == 409
        assert client.post("/api/runs", json={"mode": "demo", "example_id": "rag-vs-finetuning"}).status_code == 409
        time.sleep(0.02)
        cancelled_run = client.post(f"/api/runs/{run_id}/cancel").json()
        assert cancelled_run["status"] == "cancelled"
        assert cancelled_run["metrics"]["duration_ms"] > 0
        assert client.delete(f"/api/runs/{run_id}").status_code == 204
        assert client.get(f"/api/runs/{run_id}").status_code == 404


def test_input_validation_prevents_ambiguous_demo_and_unbounded_work(tmp_path):
    with TestClient(make_app(tmp_path)) as client:
        payloads = [
            {"mode": "demo", "topic": "This is an arbitrary topic"},
            {"mode": "demo", "example_id": "not-a-fixture"},
            {"mode": "demo", "example_id": "rag-vs-finetuning", "max_rounds": 100},
            {"mode": "demo", "example_id": "rag-vs-finetuning", "max_sources": True},
            {"mode": "demo", "example_id": "rag-vs-finetuning", "extra": "not allowed"},
        ]
        for payload in payloads:
            assert client.post("/api/runs", json=payload).status_code == 422


def test_live_requires_explicit_enable_and_owner_authorization(tmp_path):
    calls = []
    def engine(*args, **kwargs):
        calls.append(True)
        raise RuntimeError("This test must not invoke an engine.")
    with TestClient(make_app(tmp_path, engine=engine)) as client:
        live = {"mode": "live", "provider": "gemini", "topic": "What does source grounding mean?"}
        assert client.post("/api/runs", json=live).status_code == 403
        assert calls == []
    app = create_app(
        settings=Settings(gemini_api_key="test", tavily_api_key="test"),
        config=ServerConfig(data_dir=tmp_path, owner_token="a-valid-owner-token", allow_live=True),
        engine=engine,
    )
    with TestClient(app) as client:
        assert client.get("/api/health").json()["live_enabled"] is True
        assert client.post("/api/runs", json=live).status_code == 401
        assert client.post("/api/runs", json=live, headers={"X-GroundWork-Token": "wrong"}).status_code == 401
        assert calls == []


def test_authorized_live_request_passes_selected_provider_to_engine(tmp_path):
    calls = []
    def engine(request, **kwargs):
        calls.append(request.copy())
        return {"report": {"title": "Synthetic test report", "summary": "", "sections": [], "limitations": [], "markdown": "# Test"}, "metrics": {"duration_ms": 0}}
    app = create_app(
        settings=Settings(gemini_api_key="test", tavily_api_key="test"),
        config=ServerConfig(data_dir=tmp_path, owner_token="a-valid-owner-token", allow_live=True),
        engine=engine,
    )
    with TestClient(app) as client:
        response = client.post(
            "/api/runs",
            json={"mode": "live", "provider": "gemini", "topic": "A valid test research question"},
            headers={"X-GroundWork-Token": "a-valid-owner-token"},
        )
        assert response.status_code == 202
        assert wait_for_run(client, response.json()["id"])["status"] == "completed"
        assert calls[0]["provider"] == "gemini" and calls[0]["mode"] == "live"


def test_foreign_origins_and_oversized_payloads_are_rejected(tmp_path):
    with TestClient(make_app(tmp_path)) as client:
        payload = {"mode": "demo", "example_id": "rag-vs-finetuning"}
        assert client.post("/api/runs", json=payload, headers={"Origin": "https://unrelated.invalid"}).status_code == 403
        assert client.post("/api/runs", content="a" * 20000, headers={"Content-Type": "application/json"}).status_code == 413
        assert client.post("/api/runs", json=payload, headers={"Origin": "http://localhost:5173"}).status_code == 202


def test_rate_limit_and_history_limit_are_visible_errors(tmp_path):
    with TestClient(make_app(tmp_path, runs_per_minute=1)) as client:
        wait_for_run(client, start_demo(client)["id"])
        response = client.post("/api/runs", json={"mode": "demo", "example_id": "rag-vs-finetuning"})
        assert response.status_code == 429 and response.headers["retry-after"] == "60"
    with TestClient(make_app(tmp_path / "history", max_history=1)) as client:
        run = wait_for_run(client, start_demo(client)["id"])
        assert client.post("/api/runs", json={"mode": "demo", "example_id": "rag-vs-finetuning"}).status_code == 409
        assert client.delete(f"/api/runs/{run['id']}").status_code == 204
        assert client.post("/api/runs", json={"mode": "demo", "example_id": "rag-vs-finetuning"}).status_code == 202


def test_unexpected_provider_error_does_not_leak_secrets(tmp_path):
    def explode(*args, **kwargs):
        error = RuntimeError("Authorization: Bearer do-not-leak-this-secret")
        error.usage_metrics = {"llm_calls": 2, "search_calls": 1, "input_tokens": 234, "output_tokens": 56}
        raise error
    with TestClient(make_app(tmp_path, engine=explode)) as client:
        run = wait_for_run(client, start_demo(client)["id"])
        assert run["status"] == "failed"
        assert "do-not-leak" not in json.dumps(run)
        assert run["error"]
        assert run["metrics"]["llm_calls"] == 2
        assert run["metrics"]["input_tokens"] == 234


def test_unknown_api_paths_do_not_return_frontend_html(tmp_path):
    with TestClient(make_app(tmp_path)) as client:
        assert client.get("/api/does-not-exist").status_code == 404
        assert client.get("/.env").status_code == 404


def test_restart_recovery_marks_incomplete_runs(tmp_path):
    store = RunStore(tmp_path / "groundwork.sqlite3")
    now = utcnow()
    run = {
        "id": "interrupted", "status": "running", "stage": "searching",
        "created_at": now, "updated_at": now, "finished_at": None,
        "events": [{"id": 480, "at": now, "stage": "searching", "message": "Previous progress", "kind": "info"}],
    }
    store.create("owner", run)
    assert store.recover_interrupted() == 1
    recovered = store.get("interrupted", "owner")
    assert recovered["status"] == "failed"
    assert "restarted" in recovered["error"]
    assert recovered["events"][-1]["id"] == 481
    assert store.recover_interrupted() == 0
