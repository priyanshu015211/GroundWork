# GroundWork architecture

GroundWork is a research studio built around a staged workflow with an adaptive retrieval loop. A React interface makes the plan, report, source excerpts, evidence relationships and activity visible. FastAPI accepts bounded jobs, a background worker executes the workflow, and SQLite stores each run's state. The command-line interface calls the same engine.

The core engineering decision is to separate generated judgments from deterministic provenance checks. Models choose questions, suggest claims, assess gaps and write prose. Python assigns identifiers, enforces budgets, checks quoted text and resolves citations. A successful quote check says that the quoted words occur in a retained source; a reader must still assess whether those words support the claim.

## Components and boundaries

```mermaid
flowchart TD
    Web["React workspace"] --> API["FastAPI boundary"]
    API --> Jobs["Bounded run service"]
    Jobs <--> Store["SQLite run snapshots"]
    Jobs --> Engine["Research workflow"]
    CLI["Command-line interface"] --> Engine
    Engine <--> Providers["LLM and search adapters"]
    Engine --> Checks["Quote and citation checks"]
    Checks --> Report["Report and evidence bundle"]
    Report --> Jobs
```

| Component | Responsibilities | Main files |
| --- | --- | --- |
| Browser | Start a run, poll progress, inspect evidence, filter claims, explore the relationship map, download exports | `frontend/src/App.jsx`, `frontend/src/components/` |
| API boundary | Validate request shape, scope runs to a browser session, gate live access, enforce request and queue limits | `server/app.py`, `server/middleware.py` |
| Run service | Own lifecycle, cancellation signals, progress events, worker capacity and terminal states | `server/service.py` |
| Repository | Persist run snapshots, list session history, update atomically, mark interrupted work after restart | `server/store.py` |
| Engine | Execute planning, retrieval, extraction, evidence review, writing and critique | `groundwork/engine.py` |
| Provider adapters | Send bounded HTTP requests, parse provider envelopes, count calls and tokens, sanitize failures | `groundwork/clients/` |
| Stage schemas | Validate bounded, typed model outputs before using them | `groundwork/schemas.py` |
| Provenance checks | Recompute quote matches, reject ambiguous IDs, validate report references, render Markdown | `groundwork/verification.py` |
| Curated demo | Provide explicit, repeatable sample evidence without credentials | `groundwork/demo.py`, `groundwork/data/examples.json` |
| Evaluation | Execute ordinary and adverse provenance cases using the real validators | `server/evaluation.py` |

The application-level API contract is documented in [API_CONTRACT.md](API_CONTRACT.md). The Python dataclasses retained in `groundwork/models.py` preserve the original project's domain objects. The live workflow uses Pydantic stage outputs and JSON-serializable run records at its integration boundary.

## A request through the system

The browser first calls `/api/health`, establishing its session cookie, and then loads examples and history. A new run is validated by FastAPI and saved with a queued status before being submitted to the thread pool. The response returns immediately with a run ID.

The worker changes the status to running. Its engine callback emits a stage, progress value, user-readable activity message and optional evidence patch. The run service accepts only known result fields from those patches. It updates the snapshot and event history transactionally, so a later page refresh can reconstruct the visible state. The browser polls the selected active run approximately once per second; the progress display is stage activity rather than a token stream or a model's private reasoning.

On success, the final evidence, report and metrics are persisted before the status becomes completed. On cancellation or failure, the terminal status and a safe message remain available with whatever evidence was already collected. A completed run can be exported as Markdown, printable HTML or the complete JSON evidence bundle.

## Live research stages

| Stage | Model or service work | Code-enforced boundary |
| --- | --- | --- |
| Plan | Propose focused subquestions and explain their purpose | A bounded `Plan` schema; code creates question IDs |
| Search | Tavily retrieves result text for pending questions | Public HTTP(S) link screening, canonical URL deduplication and a global source budget |
| Extract | Propose claims with exact quotations from one supplied source | Source attribution is assigned by code; unknown question IDs and absent quotes fail checks |
| Review evidence | Assess questions, gaps, competing claims and possible follow-ups | Only known evidence IDs are retained; new questions and rounds remain bounded |
| Write | Synthesize paragraphs citing matched claim IDs | A bounded report schema and citation validation before publication |
| Critique and revise | Inspect the draft for overclaims and missed questions | A configured revision allowance; unresolved findings remain limitations |
| Render | Produce a portable report | Deterministic source numbering and escaped plain text |

### Adaptive retrieval within a budget

Live requests permit one to three research rounds and three to twelve sources. The configured server round limit can further reduce the requested rounds. The engine reserves source capacity for possible later rounds and divides the current allowance among pending questions. This prevents an insufficient first pass from consuming the entire source allowance before a targeted follow-up can run.

After a review, unsearched initial questions can continue alongside new follow-ups. Canonical URL deduplication prevents repeated retrieval from inflating the source count. The loop can stop when the reviewer considers the evidence sufficient, when a round or source limit is reached, when no distinct follow-up is available, or when another round adds no sources. Limits are upper bounds; the engine does not fill them merely to make a report appear larger.

The live engine also checks a five-minute elapsed-time budget between operations. An in-flight provider request remains subject to its own HTTP timeout. This is bounded execution, not an exact wall-clock service guarantee.

### Traceable evidence

The main relationship is:

`report paragraph.claim_ids → claim.source_id → source.url + retained text`

Each claim also has a `question_id`, allowing the interface to show which planned question it addresses. Source IDs and claim IDs are assigned internally. Duplicate evidence IDs are rejected because ambiguous identifiers could otherwise change citation attribution between validation and rendering.

`verify_claims` recomputes evidence status from the retained text instead of trusting an incoming `verified` flag. Matching normalizes Unicode compatibility characters and whitespace, then performs a case-sensitive substring check. The writer receives only matched claims. Failed candidates can remain in the ledger with their rejection reason, which makes the filtering decision inspectable.

The internal status value `verified` therefore means **quote matched**. It does not certify semantic entailment, author credibility, currentness, or factual truth. The evaluation suite deliberately demonstrates that an unsupported interpretation can still be attached to a real quotation. This limitation is part of the product's visible explanation.

### Report integrity and critique

Every report section paragraph must reference one or more known, matched claim IDs. The validator rejects missing citations, unknown or unmatched IDs, empty sections and embedded citation markers that could bypass deterministic rendering. An invalid draft may be repaired within the shared revision budget. If it remains invalid, the run fails instead of publishing that draft.

The critic is another model stage using the same provider. It can identify substantive issues and trigger a bounded revision. Its feedback is fallible and correlated with the writer's judgments. A revision still undergoes deterministic citation checks. If the revision allowance is exhausted, unresolved critique findings are included in the report's limitations. The orientation summary and limitations are not independently verified factual claims.

## Provider compatibility

The adapters use `httpx` directly so their request envelopes can be inspected and tested with `httpx.MockTransport`. Provider keys appear only in server-side request headers. Neither the browser nor saved run records receive those credentials.

The Gemini adapter uses the documented `generateContent` endpoint and requests JSON MIME output, then parses and locally validates the result. For Gemini 3 and 4 model identifiers it requests a low thinking level. See the [generateContent reference](https://ai.google.dev/api/generate-content) for the endpoint, MIME field and thinking configuration. The [Gemini 3.8 migration guide](https://aistudio.google.com/docs/whats-new-gemini-3.8) describes the current model ID and removal of sampling parameters.

The Anthropic adapter uses the Messages API, selects text blocks by their type, and supplies an explicit low effort setting for the supported newer model families. It omits temperature and assistant prefills. These choices follow the [Sonnet 5.5 migration guide](https://platform.claude.com/docs/en/models/sonnet-5-5/migration-guide) and the [API versioning reference](https://platform.claude.com/docs/en/api/versioning).

The defaults were checked against primary provider documentation on 13 December 2026: `gemini-3.8-flash`, `claude-sonnet-5-5`, and Anthropic API version `2026-10-21`. Model names and the Anthropic API version remain environment-configurable. Consult the [Gemini model catalog](https://ai.google.dev/gemini-api/docs/models) and [Claude model lifecycle](https://platform.claude.com/docs/en/about-claude/model-deprecations) before future upgrades; a model appearing in documentation does not prove a particular account has access.

The Tavily adapter requests raw source text with search results, falls back to the returned excerpt if necessary, and labels that fallback. It does not independently fetch arbitrary source URLs. Request fields follow the [Tavily Search reference](https://docs.tavily.com/documentation/api-reference/endpoint/search).

Transient network failures and selected retryable HTTP statuses receive bounded retries with short cancellation-aware backoff. Authentication failures, malformed output, refusals and truncated responses do not become fabricated successful answers. Raw error response bodies and request secrets are excluded from public failure messages.

## What the metrics mean

| Metric | Definition | Limitation |
| --- | --- | --- |
| Sources | Distinct retained source records | Counts records, not quality or independent corroboration |
| Claims | Candidate assertions retained in the ledger | Some may fail quote matching |
| Quote match rate | Matched candidate claims divided by all candidate claims | Measures text presence, not truth or entailment |
| Citation validity | References resolving to matched claim IDs divided by all report references | Does not establish that a paragraph's interpretation is supported |
| Plan coverage | Questions assessed as answered divided by all planned questions | Live answers also require a matched claim; the assessment is model-based and fallible |
| Duration | Worker elapsed time | Includes provider waiting; does not establish an SLA or a benchmark |
| Provider calls | Actual HTTP attempts, including retries | Does not equal successful generations |
| Token usage | Provider-reported input/output usage on returned responses | Depends on provider accounting; no cost estimate is fabricated |

During extraction, a question with matched evidence becomes partial. The review stage must assess it as answered before it contributes to live plan coverage, and an assessment without matched evidence cannot count. Curated examples retain their authored question assessments, including deliberately unresolved workload-specific questions.

## Persistence, ownership and deployment

`RunStore` keeps run records as JSON alongside indexed identifiers, owner hashes, creation times and statuses. SQLite uses WAL mode. Mutations run under an in-process lock and a database transaction. The event list is bounded, and history/queue limits prevent unlimited growth through the normal API.

Each browser receives a random HttpOnly session cookie. A hash scopes run queries, exports, cancellation and deletion to that browser's history. This is browser-session ownership, not a registered account system or cross-device synchronization. Clearing the cookie loses that browser's reference to its history. The live-access token is a separate owner control for spending provider credits; it does not replace run ownership.

Public demo mode needs no provider keys. Live API access requires an explicit server switch, an owner token, Tavily configuration and a configured LLM provider. Explicit origins, request-size limits, safe export rendering and response security headers support the intended deployment. For HTTPS deployment, enable secure cookies and use a persistent data directory.

The supported deployment runs one application process. The thread pool, cancellation signals, rate limiter and scheduling locks are local to that process. Multiple independent workers would need shared job coordination and distributed cancellation; adding worker processes without that redesign would undermine those assumptions. On startup, interrupted runs are marked failed with an explanation. They are not automatically replayed, which also avoids silently repeating paid operations.

## Verification and remaining work

The current test evidence is in [VERIFICATION.md](VERIFICATION.md). Offline tests exercise provider request shapes, malformed responses, bounded retries, the complete injected live workflow, targeted follow-up retrieval, citation repair, cancellation, demo integrity and API/storage behavior. The Evaluation screen executes its listed fixture and adversarial cases each time it is requested.

The supplied verification does not include paid live provider calls, a labeled benchmark of research answer quality, independent human grading, deployment load tests or a distributed-worker setup. Strong next steps are a small labeled research benchmark, independent entailment review, provider-version smoke tests, and a durable queue if multi-process operation becomes necessary.
