# GroundWork recruiter demonstration / 3 minutes

**One-line pitch:** "GroundWork turns research into a report you can inspect - and then lets you attack the report's own evidence links."

1. **0:00-0:35:** Show the burgundy landing page and launch a curated RAG-versus-fine-tuning case. Explain that the demo uses source snapshots, not live model calls.
2. **0:35-1:10:** Open the report and click a claim citation to show its stored quotation and originating source.
3. **1:10-2:10:** Click **Stress-test this report**. The Integrity Lab shows mechanical checks and injects a fabricated quote, wrong source attribution, and malformed citations into temporary copies. Show which are rejected.
4. **2:10-2:40:** Highlight **Invert a claim without changing its quote**. This is the deliberate blind spot: text presence is not semantic support. Click a review item to reopen the relevant evidence.
5. **2:40-3:00:** Export the JSON audit, then explain backend isolation, tests, and how this is different from a generic chat-to-report wrapper.

### Interview talking points

- The backend is FastAPI with a domain-specific audit module, run/session scoping, and no model calls in the audit.
- Claims, questions, and sources retain structured identifiers, and citation checks are reproducible.
- An adversarial test evaluates whether the system detects tampering rather than merely accepting its own outputs.
- There is no invented "AI accuracy score". The UI explains the mechanical boundary and the need for semantic review.

### Resume-ready wording (only after you have run and understood the feature)

> Built an evidence-auditing module for an AI research studio using FastAPI and React, with session-scoped JSON audits, adversarial source/citation mutation tests, human review links, and explicit separation of provenance checks from semantic verification.

Do not claim that the feature independently fact-checks every source or guarantees truthful reports.
