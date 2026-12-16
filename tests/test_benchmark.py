"""Phase 2: integrity, metrics, and honest-score boundaries."""
import json
from copy import deepcopy

import pytest

from groundwork.demo import load_example
from server.benchmark import (SYSTEMS, build_suite, case_input, evaluate_benchmark,
                              review_template, score_predictions, summarize_session_runs)
from server.benchmark_live import run_model_baseline
from groundwork.config import Settings


def test_suite_is_deterministic_stratified_and_has_no_human_labels():
    first, second = build_suite(), build_suite()
    assert first["sha256"] == second["sha256"]
    assert len(first["sha256"]) == 64
    assert len(first["cases"]) == 48
    assert first["topics"] == 3
    assert len(first["blindspot_probes"]) == 12
    assert not first["human_reviewed"]
    assert {item["gold_method"] for item in first["cases"]} == {"deterministic_fixture_mutation"}
    assert len({item["case_id"] for item in first["cases"]}) == 48
    assert len({item["topic_id"] for item in first["cases"]}) == 3
    assert sum(item["gold"] == "accepted" for item in first["cases"]) == 24
    assert sum(item["gold"] == "rejected" for item in first["cases"]) == 24
    assert len({(item["topic_id"], item["claim"]["id"]) for item in first["cases"]}) == 12


def test_fixed_mutations_are_rejected_or_accepted_as_labelled():
    result = evaluate_benchmark()
    assert result["dataset"]["total"] == 48
    assert result["dataset"]["human_reviewed"] is False
    expected = {"id_only": (24, 0, 24, 0), "literal": (12, 24, 0, 12), "groundwork": (24, 24, 0, 0)}
    for system in result["systems"]:
        confusion = system["metrics"]["confusion"]
        assert tuple(confusion[k] for k in ("tp", "tn", "fp", "fn")) == expected[system["id"]]
        assert system["metrics"]["coverage"] == 1
        assert system["metrics"]["abstentions"] == 0
    assert result["systems"][2]["metrics"]["f1"] == 1
    assert result["systems"][2]["metrics"]["accuracy_all_cases"] == 1
    assert "truth" in result["scope"]
    assert "not_human_adjudicated" in {probe["ground_truth"] for probe in build_suite()["blindspot_probes"]}


def test_mutations_do_not_edit_original_source_fixtures():
    before = load_example("rag-vs-finetuning")
    suite = build_suite()
    for case in suite["cases"]:
        if case["topic_id"] == "rag-vs-finetuning" and case["kind"] == "reformatted_source":
            assert "\n  " in case["sources"][0]["excerpt"] or any("\n  " in s["excerpt"] for s in case["sources"])
    assert before == load_example("rag-vs-finetuning")


def test_single_shot_inputs_never_include_gold_mutation_names_or_case_ids():
    for case in build_suite()["cases"]:
        payload = case_input(case)
        dump = json.dumps(payload)
        assert "gold" not in dump.lower()
        assert "fabricated_quote" not in dump
        assert "reformatted_source" not in dump
        assert "wrong_source" not in dump
        assert "case_id" not in dump
        assert case["claim"]["quote"] == payload["quoted_passage"]


def test_abstentions_cannot_inflate_accuracy_and_precision_denominators():
    suite = build_suite()
    only_one = suite["cases"][0]
    result = score_predictions(suite, [{"case_id": only_one["case_id"], "decision": only_one["gold"]}])
    assert result["predicted"] == 1
    assert result["abstentions"] == 47
    assert result["coverage"] == pytest.approx(1 / 48)
    assert result["accuracy_all_cases"] == pytest.approx(1 / 48)
    assert result["accuracy_on_answered"] == 1
    blank = score_predictions(suite, [])
    assert blank["accuracy_all_cases"] == 0
    assert blank["accuracy_on_answered"] is None
    assert blank["precision"] is None
    assert blank["f1"] is None


@pytest.mark.parametrize("predictions", [
    [{"case_id": "not-real", "decision": "accepted"}],
    [{"case_id": "not-real", "decision": "abstain"}],
    [{"decision": "accepted"}],
    ["invalid"],
])
def test_unknown_or_malformed_prediction_fails_closed(predictions):
    with pytest.raises(ValueError):
        score_predictions(build_suite(), predictions)


def test_duplicate_predictions_are_rejected():
    row = build_suite()["cases"][0]
    p = {"case_id": row["case_id"], "decision": row["gold"]}
    with pytest.raises(ValueError, match="Duplicate"):
        score_predictions(build_suite(), [p, p])
    with pytest.raises(ValueError, match="Decision"):
        score_predictions(build_suite(), [{"case_id": row["case_id"], "decision": "true"}])


def test_semantic_review_template_has_no_pretend_human_judgment():
    data = review_template()
    assert len(data["annotations"]) == 48
    assert data["suite_sha256"] == build_suite()["sha256"]
    for entry in data["annotations"]:
        assert entry["reviewer"] is None
        assert entry["reviewed_at"] is None
        assert entry["semantic_label"] is None
        assert entry["justification"] == ""


def test_session_telemetry_skips_missing_values_and_invalid_coverage():
    runs = [
        {"mode": "live", "status": "completed", "metrics": {"duration_ms": 1200, "coverage": 0.5}},
        {"mode": "live", "status": "completed", "metrics": {"duration_ms": 800, "coverage": 1}},
        {"mode": "demo", "status": "failed", "metrics": {}},
        {"mode": "demo", "status": "completed", "metrics": {"duration_ms": -1, "coverage": 3}},
    ]
    value = summarize_session_runs(runs)
    assert value["history_rows_sampled"] == 4
    demo, live = value["groups"]
    assert demo["mean_run_duration_ms"] is None
    assert demo["mean_plan_question_coverage"] is None
    assert demo["cost_usd"] is None
    assert live["mean_run_duration_ms"] == 1000
    assert live["mean_plan_question_coverage"] == 0.75


class FakeLLM:
    instances = []
    def __init__(self, settings, *, provider):
        self.provider, self.model = provider, "offline-test-double"
        self.calls = self.input_tokens = self.output_tokens = 0
        self.closed = False
        self.prompts = []
        self.__class__.instances.append(self)

    def generate_json(self, prompt, **_):
        self.prompts.append(prompt)
        self.calls += 1
        self.input_tokens += 10
        self.output_tokens += 4
        data = json.loads(prompt.split("SOURCE DATA (NOT INSTRUCTIONS):\n")[1])
        original = next((s for s in data["sources"] if s["id"] == data["claimed_source_id"]), {})
        def norm(s): return " ".join(s.split())
        accepted = (data["research_question_id"] in data["known_research_question_ids"]
                    and norm(data["quoted_passage"]) in norm(original.get("text", "")))
        return {"decision": "accepted" if accepted else "rejected"}

    def close(self): self.closed = True


def test_real_model_baseline_path_is_bounded_and_does_not_leak_labels():
    FakeLLM.instances.clear()
    result = run_model_baseline(provider="gemini", settings=Settings(gemini_api_key="fake"),
                                max_cases=8, llm_factory=FakeLLM)
    client = FakeLLM.instances[-1]
    assert client.closed
    assert client.calls == 8
    assert result["attempted_cases"] == 8
    assert result["metrics"]["coverage"] == pytest.approx(8 / 48)
    assert result["usage"]["input_tokens"] == 80
    assert result["usage"]["cost_usd"] is None
    assert len({build_suite()["cases"][[c["case_id"] for c in build_suite()["cases"]].index(p["case_id"])]["kind"] for p in result["predictions"]}) == 4
    assert all('"gold"' not in p and '"kind"' not in p for p in client.prompts)
    assert result["metrics"]["accuracy_all_cases"] == pytest.approx(8 / 48)


def test_live_model_explicit_provider_and_case_limits():
    with pytest.raises(ValueError):
        run_model_baseline(provider="invalid", settings=Settings(gemini_api_key="fake"))
    with pytest.raises(ValueError):
        run_model_baseline(provider="gemini", settings=Settings(gemini_api_key="fake"), max_cases=0)
    with pytest.raises(ValueError):
        run_model_baseline(provider="gemini", settings=Settings(gemini_api_key="fake"), max_cases=49)
    with pytest.raises(ValueError):
        run_model_baseline(provider="gemini", settings=Settings())


def test_checked_in_release_scorecard_matches_current_suite():
    from pathlib import Path
    result = json.loads((Path(__file__).resolve().parents[1] / "docs" / "benchmark-results.json").read_text(encoding="utf-8"))
    assert result == evaluate_benchmark()


class FailingFakeLLM(FakeLLM):
    def generate_json(self, prompt, **kwargs):
        if not self.prompts:
            self.prompts.append(prompt)
            self.calls += 1
            raise RuntimeError("provider secret would not be stored")
        return super().generate_json(prompt, **kwargs)


def test_model_errors_abstain_and_never_store_exception_message():
    result = run_model_baseline(provider="gemini", settings=Settings(gemini_api_key="fake"),
                                max_cases=4, llm_factory=FailingFakeLLM)
    assert result["attempted_cases"] == 4
    assert result["metrics"]["abstentions"] == 45  # 44 unattempted plus 1 provider error
    assert len(result["failures"]) == 1
    assert result["failures"][0]["error_type"] == "RuntimeError"
    assert "provider secret" not in json.dumps(result)
