"""Evaluate behavior and failure visibility rather than case-count targets."""

from copy import deepcopy
import json
import socket

from groundwork.demo import load_example
import server.evaluation as evaluation
from scripts.evaluate import main


def test_evaluation_is_offline_and_leaves_fixtures_unchanged(monkeypatch):
    def network_forbidden(*_args, **_kwargs):
        raise AssertionError("Offline evaluation attempted to access the network")

    monkeypatch.setattr(socket, "create_connection", network_forbidden)
    monkeypatch.setattr(socket, "socket", network_forbidden)
    before = load_example("rag-vs-finetuning")
    result = evaluation.evaluate()
    assert result["total"] > 0
    assert result["passed"] == result["total"], [case for case in result["cases"] if not case["passed"]]
    assert result["passed"] == sum(case["passed"] for case in result["cases"])
    assert "semantic entailment" in result["scope"]
    assert load_example("rag-vs-finetuning") == before


def test_a_fabricated_fixture_quote_produces_a_visible_failed_case(monkeypatch):
    original_loader = evaluation.load_example

    def corrupted(example_id):
        fixture = original_loader(example_id)
        if example_id == "rag-vs-finetuning":
            fixture["claims"][0]["quote"] = "A passage that was never published in the recorded evidence."
        return fixture

    monkeypatch.setattr(evaluation, "load_example", corrupted)
    result = evaluation.evaluate()
    affected = next(case for case in result["cases"] if case["name"] == "Fixture: RAG or fine-tuning?")
    assert affected["passed"] is False
    assert "quotes" in affected["detail"]
    assert result["passed"] < result["total"]


def test_missing_fixture_is_a_reported_failure_not_a_success_or_crash(monkeypatch):
    def unavailable():
        raise FileNotFoundError("missing")

    monkeypatch.setattr(evaluation, "list_examples", unavailable)
    result = evaluation.evaluate()
    assert result["passed"] == 0
    assert result["total"] == 1
    assert result["cases"][0]["passed"] is False


def test_cli_writes_the_same_result_it_prints_and_signals_failures(tmp_path, capsys, monkeypatch):
    import scripts.evaluate as cli

    fixture_result = {
        "description": "Injected failure for CLI verification", "cases": [],
        "passed": 0, "total": 1, "scope": "offline",
    }
    monkeypatch.setattr(cli, "evaluate", lambda: deepcopy(fixture_result))
    out = tmp_path / "evaluation.json"
    assert main(["--out", str(out)]) == 1
    assert json.loads(out.read_text()) == fixture_result
    assert json.loads(capsys.readouterr().out) == fixture_result
