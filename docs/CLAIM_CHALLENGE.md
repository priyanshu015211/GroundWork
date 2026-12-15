# Phase 1 — Claim Challenge Engine

**Implementation status:** source code and offline tests complete; live provider calls and the production Vite build must be verified in the user's own environment before claiming live deployment success.

## Product behavior

GroundWork already checked whether report citations resolve and whether quoted text occurs in saved sources. Phase 1 adds *model-assisted claim-level review and counter-evidence retrieval* with an honest, no-key fallback:

1. **Evidence preflight (default, free):** for each claim, revalidate its original quote and source reference. All semantic statuses remain `unreviewed`. No provider calls occur, including in public demo mode.
2. **Owner-only model-assisted challenge:** the owner starts a bounded background job on a completed report. Each selected claim gets one search operation that requests up to two fresh counter-evidence snapshots via Tavily and one Gemini/Claude evaluation operation. Provider retries can add additional underlying HTTP attempts.
3. **Source-backed provisional assessment:** the model proposes support/contradiction excerpts, but the application rejects quotations not present in a provided text snapshot, unknown source IDs, and conflicting classifications attached to the *same quotation*. The final status is derived from the surviving excerpts, not copied directly from model output.
4. **Results:** each reviewed claim has `supported`, `contradicted`, `contested`, or `insufficient_evidence` as a **provisional** label. Remaining claims are `unreviewed`. The UI deliberately calls them *potential* support/contradictions.
5. **Review, history, export:** results are saved under the originating run, visible only to the owner of the browser session, linked to existing evidence drawers, and downloadable in JSON. The original report and citations are not changed.

The feature **does not** prove factual truth, calibrate model accuracy, establish source independence, or exhaust the web. A matching quote may still be misleading or irrelevant. Full-page context can exceed the retained snapshot. Search failures are recorded, never misrepresented as an absence of counter-evidence.

## API contract

| Method | Route | Behavior |
| --- | --- | --- |
| `GET` | `/api/runs/{id}/challenge` | Current saved challenge, or deterministic preflight if none exists |
| `GET` | `/api/runs/{id}/challenge?download=true` | JSON attachment; returns 409 while challenge is queued/running |
| `POST` | `/api/runs/{id}/challenge` | Start at most one owner-authorized live challenge per run |

POST body:

```json
{"provider": "gemini", "max_claims": 4}
```

Provider must be `gemini` or `anthropic`; max_claims is a strict integer from 1 through 4. The POST is guarded by `GROUNDWORK_ALLOW_LIVE=true`, `GROUNDWORK_OWNER_TOKEN`, configured model and Tavily keys, the same-origin protections, and the existing rate limiter. Repeated requests return the existing job without making more provider calls. Only completed runs are eligible. Another browser session gets 404 even if it knows the run ID.

The owner token belongs in the app's **Settings** dialog (in memory), not in query strings, source files, or the frontend build. Keys belong in server environment variables. The default public demo does not enable paid operations.

## Architecture

- `server/claim_challenge.py`: deterministic preflight, bounded context assembly, search query construction, structured model interpretation, quotation/source validation, and result summarization.
- `server/challenge_service.py`: bounded background executor, idempotent start, persisted result or safe failure.
- `server/store.py`: restart recovery for interrupted challenge jobs (no silent paid retries).
- `server/app.py`: cookie-scoped GET/POST/export, owner auth, request validation.
- `frontend/src/components/ClaimChallenge.jsx`: progressive disclosure of the live owner action, per-claim status, excerpts, source links, and JSON export.
- `frontend/src/claim-challenge.css`: responsive styling consistent with the burgundy edition.
- `tests/test_claim_challenge.py`: repeatable provenance, adversarial, resource-limit, security and persistence tests.

The analysis only sends bounded source snippets to the configured model. Web content is **untrusted data**, never code or an instruction; however, prompt injection cannot be fully eliminated. Quote validation checks what the model cited, not whether the model interpreted it correctly.

## How to try it

After applying the update, rebuilding the frontend, and starting FastAPI:

1. Open the RAG vs fine-tuning curated case, finish the demo, select **Integrity Lab**.
2. Find **Claim Challenge Engine**. It displays the preflight without any API keys.
3. To use live analysis, configure Gemini/Claude and Tavily keys on the backend, enable live mode, and set a private owner access token. Keep the project private while testing billing and prompt limits.
4. In the UI, choose provider and number of claims, explicitly confirm the billable review, and inspect the returned evidence excerpts. Open original sources before trusting any interpretation.
5. Export the result as JSON. Reload the page to verify the same persisted result returns without making additional provider calls.

For a no-key, synthetic demonstration of contradiction handling and fabricated quote rejection:

```powershell
python -m scripts.challenge_showcase
```

**That showcase uses a fictional search result and a controlled model double. It is not a live accuracy evaluation.**

## Tests

```powershell
python -m pytest -q
python -m scripts.challenge_showcase
cd frontend
npm ci
npm test
npm run build
cd ..
```

A successful test suite confirms the application's intended invariants for fixtures and test doubles, **not** real-world semantic accuracy or Tavily/Gemini/Claude compatibility. Live credentials and external access are required for an end-to-end live smoke test.

## Remaining work (separate phases)

Phase 2: build a human-labeled benchmark and compare to a single-shot baseline. Phase 3: multi-model comparison. Phase 4: private-document ingestion. Phase 5: durable hosted data storage and distributed job processing. None of those are implied by Phase 1.
