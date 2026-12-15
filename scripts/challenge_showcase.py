"""Offline, controlled Phase-1 demonstration. DOES NOT measure live accuracy.

Usage: python -m scripts.challenge_showcase
"""
from __future__ import annotations

import json

from groundwork.config import Settings
from groundwork.demo import load_example
from groundwork.models import Source
from server.claim_challenge import run_claim_challenge


class ControlledModel:
    def __init__(self, settings, *, provider):
        self.model, self.calls = "controlled-evidence-fixture", 0
        self.input_tokens = self.output_tokens = 0

    def generate_json(self, prompt, **kwargs):
        self.calls += 1
        return {"rationale": "The stored source suggests a use case; a separate controlled counterexample "
                             "indicates the recommendation may depend on evaluation context.",
                "evidence": [
                    {"source_id": "s1", "stance": "support",
                     "quote": "private or frequently changing data.",
                     "explanation": "The original excerpt discusses changing information."},
                    {"source_id": "counter-1", "stance": "contradict",
                     "quote": "Some retrieval-based solutions made more mistakes in the controlled test.",
                     "explanation": "A fictional counter-scenario, not a real research finding."},
                    {"source_id": "counter-1", "stance": "support",
                     "quote": "Completely invented evidence that is absent from the fixture.",
                     "explanation": "This must be discarded by the validator."},
                ]}

    def close(self):
        return None


class ControlledSearch:
    def __init__(self, settings):
        self.calls = 0

    def search(self, query, *, max_results):
        self.calls += 1
        return [Source(url="https://example.org/fictional-evaluation",
                       title="FICTIONAL counterexample (test fixture)",
                       content="Some retrieval-based solutions made more mistakes in the controlled test.")]

    def close(self):
        return None


def main():
    example = load_example("rag-vs-finetuning")
    example["id"] = "offline-showcase"
    output = run_claim_challenge(example, settings=Settings(
        gemini_api_key="synthetic-test-key", tavily_api_key="synthetic-test-key"),
        provider="gemini", max_claims=1,
        llm_factory=ControlledModel, search_factory=ControlledSearch)
    first = output["assessments"][0]
    assert first["status"] == "contested"
    assert first["discarded_suggestions"] == 1
    print(json.dumps({"mode": "CONTROLLED SIMULATION - not a live accuracy result",
                      "first_claim_status": first["status"],
                      "valid_excerpts": len(first["evidence"]),
                      "discarded_fabricated_excerpts": first["discarded_suggestions"],
                      "reviewed_claims": output["summary"]["reviewed"],
                      "provider_calls": output["usage"]}, indent=2))


if __name__ == "__main__":
    main()
