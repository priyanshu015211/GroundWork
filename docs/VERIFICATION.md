# GroundWork — verification report

**Delivery date:** 13 December 2026  
**Release:** 1.0.0  
**Project:** GroundWork — Evidence-Linked Research Studio

## Executed checks

| Area | Observed result | Scope |
| --- | --- | --- |
| Backend test suite | **64 passed, 0 failed** | Research engine, provider HTTP contracts, original domain/configuration tests, API, persistence, exports, evaluator, request boundaries |
| Frontend unit tests | **6 passed, 0 failed** | Source links, combined evidence filters, graph relationships, export filenames, readable errors, incomplete states |
| Offline evidence evaluation | **15 of 15 cases passed** | Three sourced fixtures plus adverse evidence/reference mutations and metric-limit demonstrations |
| React production build | **Passed** | Build included in the delivered ZIP |
| Browser smoke checks | **24 of 24 grouped checks passed** | Real built frontend and FastAPI app at 1440px desktop and 390px mobile |
| Frontend dependency audit | **0 reported vulnerabilities** | Full npm audit, including development dependencies, at verification time |
| CLI demo export | **Passed** | Same engine produced a Markdown report without provider keys |

These are separate types of evidence. The evaluation cases are not an accuracy benchmark, and browser checks are grouped user flows rather than a claim that every possible browser interaction was exhaustively tested.

The full backend run produced two third-party deprecation warnings from the available AnyIO/pytest and Starlette/httpx testing integrations. There were no test failures. The code was exercised with Python 3.12.16 and Node 24.24.0. The frontend lockfile resolved React 19.3.1 and Vite 7.3.8.

## Browser checks

A headless Chromium session exercised the actual built application and a temporary SQLite database. Its Uvicorn process ran in the same test environment as the browser and was shut down afterward.

- All three curated cases completed on desktop and mobile with the expected sources, evidence and deliberately partial question coverage.
- Report citations opened their matching claim, quotation, question and source.
- Evidence text search, status filtering and question filtering worked.
- Source links matched the recorded references and used appropriate external-link attributes.
- The research graph rendered real question–claim–source relationships; selecting its nodes opened the relevant evidence or source.
- Activity accurately disclosed curated replay and zero external provider calls.
- Markdown, printable HTML and full JSON files downloaded, and their contents were inspected.
- Evaluation displayed 15 executed checks and the distinction between quotation presence and factual support.
- History survived a reload; a completed report reopened; confirmed deletion removed the intended run.
- Separate browser contexts had separate histories.
- Live mode stayed disabled without its server configuration, and setup guidance opened Settings.
- No page-wide horizontal overflow was observed at 390px.
- An explicitly injected HTTP 503 was shown as a visible failure, with retry available and no fabricated success.

There were **no uncaught JavaScript page errors** and **no unexpected failed application HTTP responses**. Desktop and mobile screenshots were visually reviewed. After that review, a mobile-only instruction was added above the horizontally scrollable graph, and the production build was regenerated.

## Backend behaviors checked

The engine tests exercise a full live-mode control path with injected model/search adapters. They verify a targeted follow-up after an insufficient first round, source-budget reservation, known question assessments, quotation checks, citation repair, bounded critique/revision, cancellation and safe errors.

HTTP adapter tests use `httpx.MockTransport` to inspect Gemini, Anthropic and Tavily request bodies/headers and failure behavior. Transient retry attempts and observed token usage are recorded. Failed and cancelled runs preserve available usage counters instead of being presented as necessarily free.

API integration tests cover real demo execution, history persistence across application restart, browser-session ownership, cancellation, deletion/export restrictions, live access gating, request validation, origin checks, rate limits, history limits, restart recovery and secret-safe failures. Request-size tests include chunked input, understated content lengths, disconnects and the exact size boundary. HTML-export tests check escaping and executable URL rejection.

## What the evaluation measures

The in-app evaluator executes its checks each time it is requested. It tests fabricated quotes, wrong source attribution, missing sources, unknown research questions, duplicate identifiers, invented citations, uncited paragraphs, unmatched evidence, unsafe links, formatting normalization and partial coverage.

One check deliberately demonstrates the limitation: an unsupported interpretation can accompany an exact quotation and still pass a text-presence check. That is expected behavior for a lexical matcher and is explicitly explained in the interface.

Passing these checks does **not** establish factual accuracy, semantic entailment, source credibility, research completeness, or quality on unseen questions.

## Not verified in this delivery

- **Paid live provider calls:** no Gemini, Claude or Tavily credentials were available for an account-specific live run. Request contracts and the live orchestration path were checked offline. Provider availability, quotas and actual output quality still need a credentialed smoke test.
- **Public deployment:** no public service was created or published.
- **Docker execution:** Docker and Compose files are included, but Docker was not available in the build environment, so the container build was not executed.
- **GitHub Actions execution:** the workflow is supplied; it has not been run on a remote repository. It is configured for Python 3.10/3.12 and Node 22.
- **A research-quality benchmark:** no human-labeled answer-quality dataset, factual-accuracy percentage, speedup, cost saving, or production-user count is claimed.
- **Distributed operation:** this implementation is designed for one application process; it does not establish multi-worker coordination.

## Reproduce the primary checks

From the project root with a Python virtual environment active:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m scripts.evaluate
python main.py --demo rag-vs-finetuning --out report.md
```

From the frontend folder:

```bash
npm ci
npm test
npm run build
npm audit
```

For manual browser reproduction, start the server using the README, complete each demo, follow a report citation, filter evidence, open the graph, export a report, reload history, and repeat at a narrow viewport. Use a separate browser profile or private window to verify session isolation.

The recorded grouped browser results and offline evaluation output are supplied beside this report as JSON. They are observations of this build, not promises about a future deployment.
