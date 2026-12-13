"""Behavioral tests of the complete pipeline using deterministic provider doubles."""

import json
import pytest

from groundwork.config import Settings
from groundwork.demo import list_examples, load_example
from groundwork.engine import run_research
from groundwork.errors import ResearchCancelled, ResearchError
from groundwork.models import Source


QUOTE = "The documented system has a bounded queue."


class FakeSearch:
    def __init__(self):
        self.calls = 0
        self.queries = []
        self.count = 0

    def search(self, query, *, max_results):
        self.calls += 1
        self.queries.append(query)
        sources = []
        for _ in range(max_results):
            self.count += 1
            sources.append(Source(f"https://research.example/source/{self.count}", f"Source {self.count}", QUOTE, QUOTE, "documentation"))
        return sources


class FakeLLM:
    def __init__(self, *, followup=False, bad_quotes=False, bad_citations=0, critique=False):
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.tasks = []
        self.followup = followup
        self.bad_quotes = bad_quotes
        self.bad_citations = bad_citations
        self.critique = critique
        self.review_count = 0
        self.write_count = 0

    def generate_json(self, prompt, **kwargs):
        self.calls += 1
        self.input_tokens += 3
        self.output_tokens += 2
        task = prompt.splitlines()[0].removeprefix("TASK: ")
        self.tasks.append(task)
        data = json.loads(prompt.split("INPUT_DATA_JSON:\n", 1)[1])
        if task == "PLAN":
            return {"questions": [{"text": f"What is evidence question {n}?", "rationale": "Bound the question."} for n in (1, 2, 3)]}
        if task == "EXTRACT":
            n = int(data["source"]["id"][1:])
            qid = data["questions"][min(n - 1, len(data["questions"]) - 1)]["id"]
            return {"claims": [{"text": "The system has a bounded queue.", "quote": "A fabricated quotation does not exist here." if self.bad_quotes else QUOTE, "question_id": qid}]}
        if task == "REVIEW":
            self.review_count += 1
            return {"sufficient": not (self.followup and self.review_count == 1),
                    "question_statuses": [{"question_id": q["id"], "status": "answered"} for q in data["questions"]],
                    "gaps": ["Independent load measurements remain missing."], "contradictions": [],
                    "follow_up_questions": [{"text": "What targeted follow-up load evidence exists?", "rationale": "Resolve the actual gap."}] if self.followup and self.review_count == 1 else []}
        if task == "WRITE":
            self.write_count += 1
            refs = ["c999"] if self.write_count <= self.bad_citations else [data["claims"][0]["id"]]
            return {"title": "Bounded evidence report", "summary": "A brief on the collected evidence.",
                    "sections": [{"heading": "Finding", "paragraphs": [{"text": "The system has a bounded queue.", "claim_ids": refs}]}],
                    "limitations": ["No independent performance benchmark was conducted."]}
        if task == "CRITIQUE":
            return {"issues": ["Qualify the performance implications."] if self.critique else []}
        raise AssertionError(task)


def live_request(**kwargs):
    return {"topic": "What does the test evidence establish?", "mode": "live", "provider": "gemini",
            "max_rounds": 2, "max_sources": 8, **kwargs}


def cfg(**kwargs):
    return Settings(gemini_api_key="test", tavily_api_key="test", demo_step_delay=0, **kwargs)


@pytest.mark.parametrize("example_id", ["rag-vs-finetuning", "sqlite-vs-postgres", "agents-vs-workflows"])
def test_demo_complete_pipeline_without_provider_calls(example_id, monkeypatch):
    def no_provider(*args, **kwargs):
        raise AssertionError("Demo must not instantiate a live provider")
    monkeypatch.setattr("groundwork.engine.LLMClient", no_provider)
    monkeypatch.setattr("groundwork.engine.SearchClient", no_provider)
    events = []
    result = run_research({"mode": "demo", "example_id": example_id}, settings=Settings(demo_step_delay=0), emit=events.append, cancelled=lambda: False)
    assert len(result["sources"]) == 4
    assert result["metrics"]["quote_match_rate"] == 1
    assert result["metrics"]["citation_validity"] == 1
    assert result["metrics"]["coverage"] < 1
    assert result["metrics"]["llm_calls"] == 0
    assert "Curated demo" in result["report"]["markdown"]
    assert {e["stage"] for e in events} == {"planning", "searching", "extracting", "reviewing", "writing"}
    assert [e["progress"] for e in events] == sorted(e["progress"] for e in events)


def test_demo_cannot_masquerade_as_arbitrary_topic():
    with pytest.raises(ResearchError, match="curated"):
        run_research({"mode": "demo", "topic": "An unrelated brand new topic"}, settings=cfg(), emit=lambda e: None, cancelled=lambda: False)


def test_demo_fixtures_are_copied_not_mutated():
    first = load_example("rag-vs-finetuning")
    first["claims"].clear()
    assert load_example("rag-vs-finetuning")["claims"]
    assert "claims" not in list_examples()[0]


def test_live_pipeline_grounds_report_and_accounts_for_calls():
    llm, search, events = FakeLLM(), FakeSearch(), []
    result = run_research(live_request(), settings=cfg(), llm=llm, search=search, emit=events.append, cancelled=lambda: False)
    assert "PLAN" in llm.tasks and "CRITIQUE" in llm.tasks
    assert result["metrics"]["llm_calls"] == llm.calls
    assert result["metrics"]["search_calls"] == search.calls
    assert result["metrics"]["input_tokens"] == 3 * llm.calls
    assert all(c["evidence_status"] == "verified" for c in result["claims"])
    assert result["metrics"]["citation_validity"] == 1
    assert "[1]" in result["report"]["markdown"]
    assert [e["progress"] for e in events] == sorted(e["progress"] for e in events)
    assert any(e.get("patch", {}).get("metrics", {}).get("llm_calls", 0) > 0 for e in events[:-1])


def test_insufficient_first_round_reserves_budget_for_targeted_followup():
    llm, search = FakeLLM(followup=True), FakeSearch()
    result = run_research(live_request(), settings=cfg(), llm=llm, search=search, emit=lambda e: None, cancelled=lambda: False)
    assert llm.review_count == 2
    assert any("targeted follow-up" in q for q in search.queries)
    assert len(result["sources"]) <= 8
    assert any(q["id"] == "q4" for q in result["questions"])


def test_server_round_limit_caps_requested_rounds():
    llm = FakeLLM(followup=True)
    result = run_research(live_request(max_rounds=3), settings=cfg(max_research_rounds=1), llm=llm, search=FakeSearch(), emit=lambda e: None, cancelled=lambda: False)
    assert llm.review_count == 1
    assert any("round budget" in w for w in result["warnings"])


def test_unmatched_quotes_cannot_reach_writer():
    llm = FakeLLM(bad_quotes=True)
    with pytest.raises(ResearchError, match="No source-backed claims") as caught:
        run_research(live_request(), settings=cfg(), llm=llm, search=FakeSearch(), emit=lambda e: None, cancelled=lambda: False)
    assert "WRITE" not in llm.tasks
    assert caught.value.usage_metrics["llm_calls"] == llm.calls
    assert caught.value.usage_metrics["search_calls"] > 0


def test_unknown_report_citation_is_repaired_within_budget():
    llm = FakeLLM(bad_citations=1)
    result = run_research(live_request(), settings=cfg(), llm=llm, search=FakeSearch(), emit=lambda e: None, cancelled=lambda: False)
    assert llm.write_count == 2
    assert result["metrics"]["citation_validity"] == 1


def test_persistent_unknown_citation_fails_closed():
    with pytest.raises(ResearchError, match="citation integrity"):
        run_research(live_request(), settings=cfg(), llm=FakeLLM(bad_citations=99), search=FakeSearch(), emit=lambda e: None, cancelled=lambda: False)


def test_unresolved_critique_stays_visible_without_revision_budget():
    result = run_research(live_request(), settings=cfg(max_revisions=0), llm=FakeLLM(critique=True), search=FakeSearch(), emit=lambda e: None, cancelled=lambda: False)
    assert any("Unresolved model critique" in x for x in result["report"]["limitations"])


def test_cancellation_before_work_makes_no_calls():
    llm, search = FakeLLM(), FakeSearch()
    with pytest.raises(ResearchCancelled):
        run_research(live_request(), settings=cfg(), llm=llm, search=search, emit=lambda e: None, cancelled=lambda: True)
    assert llm.calls == search.calls == 0
