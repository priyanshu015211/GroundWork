# GroundWork / Integrity Lab

## Why this feature matters

A research report may cite a real URL and repeat a real quotation, yet still misinterpret its meaning. GroundWork should not call a report "verified" simply because its footnotes resolve. The Integrity Lab makes a stronger portfolio demonstration by exposing what software can mechanically validate, what an attacker can tamper with, and where a human reviewer is still required.

**The feature is implemented, not a visual mockup.** It runs against the saved source/claim/report records for any completed demo or live research run.

## In the app

1. Choose **RAG or fine-tuning?** and run the no-key curated demo.
2. Open the completed report. Click **Stress-test this report** or select **Integrity Lab** in the report tabs.
3. Check mechanical provenance: unique identifiers, source quote presence, citation references, and explicit limitations.
4. Inspect adversarial probes that run against disposable copies: fabricated quote, mismatched source, unknown citation, missing citation.
5. Observe the intentional **semantic inversion** blind spot: modifying the meaning of a claim while retaining its quote is not detected by a simple text-match validator.
6. Open a human-review item to jump to its claim and source excerpt.
7. Export the audit as JSON; it can be reproduced without any API keys.

### What is measured

- Distinct source domains (a distribution, **not** a source-quality or independence score)
- Cited paragraphs and matched source quotations
- Recorded unresolved questions
- Four mechanical checks (pass/fail)
- Five adversarial probe types (including one intentional blind spot). Probes can be inapplicable when source data is insufficient; they are not counted as passes.

### What is NOT measured

- Factual correctness or logical entailment of a cited claim
- Whether the web content changed after the stored snapshot
- Authoritativeness or independence of a publisher
- Retrieval completeness or model accuracy on unseen questions
- Real-world latency, precision, or recall of the underlying LLM

The UI deliberately calls the counter `mechanical provenance checks`, never `truth score` or `accuracy`.

## Implementation

**Backend:** `server/integrity_lab.py::audit_run(run)` recalculates quote checks with `groundwork.verification.verify_claims`, validates structured citations with `validate_report`, creates a review queue, and runs attacks on deep copies. Nothing in this path updates the saved SQLite record.

**API:**

| Method | Route | Result |
| --- | --- | --- |
| GET | `/api/runs/{id}/audit` | JSON audit scoped to the session cookie that owns the run |
| GET | `/api/runs/{id}/audit?download=true` | Attachment with the same audit data |

Both routes return 404 for another session's ID and 409 until a run has completed. No API keys or billable model calls are used. Exported JSON contains portions of the stored research record and should be shared only if the sources are public.

**Frontend:** `frontend/src/components/IntegrityLab.jsx` renders a responsive inspector using `frontend/src/integrity-lab.css`. It is connected from the existing report workspace, not a separate mock application.

## Repeatable tests

From project root:

```powershell
python -m pytest -q
python -m scripts.integrity_showcase --json
cd frontend
npm test
npm run build
```

On the three curated fixtures during development, mechanical checks passed 4/4, and mutation-detection probes passed 4/4 per fixture. The semantic inversion remained intentionally undetected; that is shown, not hidden. These are deterministic fixture results, not a research-accuracy benchmark.

## Architecture tradeoffs to discuss

1. **Determinism vs semantic judgment.** String matching is stable, cheap, and testable, but cannot establish entailment.
2. **Audit isolation.** Mutation tests operate on deep copies and never change the saved evidence ledger.
3. **Session-bound APIs.** Someone else's report cannot be audited by guessing its ID.
4. **No-key product demo.** Reproducible inspections work without paid inference, making the feature easy to test in an interview.
5. **Metrics without overclaiming.** Distinct domains, coverage, and citation validity are observables, not a model-calibrated truth score.

## Phase 1 extension: Claim Challenge

An optional model-assisted [Claim Challenge](CLAIM_CHALLENGE.md) now searches for potential counter-evidence and proposes provisional source-grounded interpretations. Its quote/source checks do not establish semantic truth, and the default no-key preflight does not make semantic claims. The separate [implementation review](PHASE1_REVIEW.md) records its verification boundaries.

## Future extensions (not implemented)

- Claim-specific reviewer decisions and annotations stored with revision history
- Source freshness checks with explicit network consent and safeguards
- Model-based entailment evaluation **calibrated against human-labeled examples** (Phase 2; model-assisted provisional assessment is now implemented, but not calibrated)
- Multi-provider experimental A/B runs and a labeled factuality benchmark

These should not be listed as shipped features on a resume.
