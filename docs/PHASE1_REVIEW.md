# Phase 1 independent implementation review

Reviewed scope: `server/claim_challenge.py`, `server/challenge_service.py`, FastAPI API wiring, React integration, unit/integration tests. This is a **source-and-test review**, not a live model evaluation or full browser acceptance test.

## Review criteria and findings

| Area | Result | Evidence / limitation |
| --- | --- | --- |
| Fail-safe semantic labeling | Pass in fixtures | No-key preflight marks claims unreviewed; malformed/no validated model quotations result in insufficient evidence. |
| Evidence provenance | Pass in fixtures | Proposed source IDs must be in the bounded prompt context; quotations must match actual supplied text. |
| Contradiction handling | Pass with caveat | Conflicting quotations can yield `contested`, but a single identical quotation marked both ways is discarded. The underlying semantic interpretation is still model fallible. |
| Cost limits | Pass by code review | One run-specific paid challenge, at most four claims and one logical search + model operation per claim; provider HTTP retries may add attempts. |
| Tenant/session isolation | Pass in integration tests | Guessing another browser's run ID returns 404; owner token protects paid work. |
| Data integrity | Pass in fixtures | Reviews are stored separately and original claims/report remain unchanged. |
| Retry and restart behavior | Pass in fixtures | Duplicate POST returns previously created job; restart marks queued/running challenges failed without automatic recharge. |
| Errors and leakage | Pass by code review; live not verified | Exceptions do not return raw credentials or provider bodies. Search failure is disclosed. |
| Frontend | Partial | Client API tests, JSX syntax transpilation and CSS parsing passed. No production Vite build or live browser check in this environment because npm registry resolution failed. |
| Model inference | **Unverified** | Provider adapters were exercised with controlled model/search doubles, not paid remote APIs. |
| Factuality | **Not measured** | No human-labeled entailment benchmark, precision, recall, calibration or truth score yet. |

## Adversarial cases exercised

- Fabricated quote that is absent from a legitimate source → rejected.
- Unknown source ID → rejected.
- A quote from a malicious instruction-like snippet but not in a source → rejected.
- Malformed/extra-key model response → downgraded to insufficient evidence.
- Opposite stances on the same source quote → discarded; no spurious contested verdict.
- Opposing *distinct* retained excerpts → provisional contested label, with both excerpts visible.
- Missing source credentials / live feature disabled → paid route denied.
- Unauthorized browser session → report not found (404).
- Duplicate live start → cached result, not a second provider call.
- Service interruption → persisted failure state, no hidden rerun.
- Search timeout → explicit warning, not a false claim that no contradictions exist.

## Open risks and appropriate mitigations

1. **Model interpretation risk (high, disclosed):** a model can misclassify an actual quotation as support or contradiction. Human review and Phase 2 labeled evaluation are required. Never market statuses as ground truth.
2. **Retrieved-content prompt injection (medium, partially mitigated):** prompts label source text untrusted, and structured quote checks reject fabricated citations. Neither ensures resistance to all instruction attacks. Further adversarial evaluation belongs in Phase 2.
3. **Incomplete/stale snapshots (medium, disclosed):** Tavily results and stored excerpts can lack context or freshness. The UI shows URLs and warns against assuming retrieval completeness.
4. **Free Render + SQLite durability (medium, existing platform issue):** deployment without persistent storage can lose challenges and reports during restarts; persistent database/job queue is Phase 5.
5. **Cancellation (low/moderate):** challenge jobs cannot currently be manually stopped once running; they are bounded by claim count, model HTTP timeouts/retries and executor capacity. Add a cancellation path before high-volume usage.
6. **Live credentials/build (unverified):** actual provider model/version compatibility and a fresh Vite build still need end-to-end verification on the target computer and deployment environment.

## Ship decision

**Ready for local installation and provider-gated smoke testing**, with 85 backend tests and 10 frontend utility tests passing at release time (counts may change if additional tests are added). Do not call the public Render deployment updated until a successful push and deployment are confirmed. Do not claim claim-detection accuracy until the human-labeled Phase 2 benchmark exists.
