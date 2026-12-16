# GroundWork

### Research you can trace.

An evidence-linked research workbench built with **React, FastAPI, and Python**. Start with a question, follow its research plan, and inspect the source excerpt behind each report citation.

[Live demo](https://groundwork-research-studio.onrender.com) · [Integrity Lab](docs/INTEGRITY_LAB.md) · [Claim Challenge](docs/CLAIM_CHALLENGE.md) · [Benchmark studio](docs/BENCHMARK_LAB.md) · [Quickstart](#quickstart) · [Architecture](docs/ARCHITECTURE.md) · [Demo sources](docs/DEMO_SOURCES.md) · [Verification](docs/VERIFICATION.md) · [Interview guide](docs/CAREER_GUIDE.md)

GroundWork combines an adaptive research loop with deterministic provenance checks. A model plans questions, extracts candidate claims, reviews gaps, writes, and critiques. Application code controls source IDs, quote matching, citation integrity, budgets, cancellation, and persistence.

## Try it without API keys

| Curated example | Decision to explore |
| --- | --- |
| RAG or fine-tuning? | Choosing an approach for a customer-support assistant |
| When to outgrow SQLite | Reasoning about write concurrency and deployment needs |
| Does this need an agent? | Choosing between a predefined workflow and dynamic control |

These are clearly labeled **curated demo replays** with recorded primary-source excerpts and authored synthesis. They perform no model calls or searches. They run through the same evidence and citation validators used by live research. Custom questions require live mode.

## Implemented features

- **Research workspace:** new research, live progress, plan, report, evidence ledger, sources, interactive question–claim–source map, and activity log.
- **Adaptive engine:** focused planning, Tavily retrieval, URL deduplication, structured claim extraction, gap review, follow-up research, synthesis, critique, and bounded revision.
- **Integrity Lab:** per-report provenance audit, adversarial citation tampering probes, explicit semantic blind spots, a human-review queue, and downloadable audit JSON.
- **Claim Challenge (Phase 1):** no-key evidence preflight plus an optional owner-only, bounded model-assisted review that searches for counter-evidence, validates proposed source quotations, and records provisional claim assessments. See [limitations and setup](docs/CLAIM_CHALLENGE.md).
- **Evaluation Studio (Phase 2):** 48 repeatable constructed provenance cases, three baseline checkers, precision/recall/F1/confusion matrix, failure explorer, JSON export, blank human-review template, and an optional opt-in single-shot model experiment. **These are not human-reviewed factuality scores.** See [methods and limitations](docs/BENCHMARK_LAB.md).
- **Evidence checks:** quotations must occur in their attributed source snapshot; report citations must resolve to matched claims. Unmatched candidates remain visible and are excluded from writing.
- **Explicit limitations:** unresolved questions, conditional tradeoffs, model critique, and remaining gaps stay visible.
- **Saved history:** SQLite persistence, session-scoped access, cancellation, restart recovery, and deletion.
- **Exports:** Markdown, self-contained HTML, and full evidence JSON. Open the HTML export and use your browser's Print → Save as PDF.
- **Offline evaluation:** actual fixture and adversarial checks, shown in the UI and runnable from the CLI.
- **Providers:** Gemini or Claude for generation; Tavily for search. Keys remain on the backend.
- **Bounded work:** one active run per browser session, bounded process queue, source/round limits, timeouts, and transient-error retries.
- **Delivery:** a prebuilt interface in the release ZIP, Docker configuration, automated tests, and GitHub Actions.

Try **Integrity Lab / Claim Challenge** after completing any curated research case: it re-checks the evidence and demonstrates how an altered quotation or broken citation is detected, while deliberately exposing an interpretation attack that quote matching cannot detect.

**A matched quote is not a fact check.** It proves that text appears in a stored source, not that the source is correct or that the claim is a valid interpretation. The evaluation page demonstrates this distinction.

## Quickstart

Requirements: **Python 3.10 or newer**. Node is needed only when rebuilding the frontend; Node 22 is suitable for the included configuration.

### Windows / PowerShell — release ZIP

Extract the ZIP and open a terminal in the `GroundWork` folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn server.app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** and choose a demo case. No environment file or API key is needed. These commands use the environment's Python directly, avoiding PowerShell activation-policy issues.

### macOS / Linux — release ZIP

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn server.app:app --host 127.0.0.1 --port 8000
```

The release ZIP includes `frontend/dist`. For a Git checkout, build the interface first:

```bash
cd frontend
npm ci
npm run build
cd ..
```

The FastAPI process serves both the built interface and API under one origin.

### Development with hot reload

Run the backend in one terminal with your environment active:

```bash
python -m uvicorn server.app:app --reload --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Use **http://127.0.0.1:5173**. Vite forwards `/api` to the Python backend. Use a consistent hostname: `localhost` and `127.0.0.1` have different cookie scopes.

## Enable live research

Copy `.env.example` to `.env`. Configure one model provider and Tavily:

```dotenv
GEMINI_API_KEY=your_server_side_key
TAVILY_API_KEY=your_server_side_key
GROUNDWORK_ALLOW_LIVE=true
GROUNDWORK_OWNER_TOKEN=your_random_private_access_token
```

Alternatively set `ANTHROPIC_API_KEY` and choose Claude in the interface. Model names are configured with `GEMINI_MODEL` and `ANTHROPIC_MODEL`; use models available to your account. Current defaults and their primary-source references are documented in the architecture guide.

Generate an access token locally:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Restart the backend, open **Settings**, enter the live-access token, and select **Live research** when starting a run. The token stays in frontend memory for the current page session. The browser never receives provider API keys. No OpenAI account is used.

The owner token prevents public demo visitors from spending your provider credits. Demo replay remains available without it. Live calls use your provider account and may be billable; this project does not claim a fixed cost per run.

## CLI

```bash
python main.py --list-examples
python main.py --demo rag-vs-finetuning --out report.md
python main.py --demo sqlite-vs-postgres --json --out evidence.json
python main.py "When should a small team split a monolith?" --provider gemini --rounds 2 --sources 8 --out report.md
```

Live CLI calls require provider and Tavily keys. The CLI is local and does not use the web server's owner-token gate. CLI outputs do not appear in browser history.

## Tests and evaluation

With your virtual environment active, or using its Python executable:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m scripts.evaluate
python -m scripts.integrity_showcase
cd frontend
npm test
npm run build
```

The evaluator can write JSON:

```bash
python -m scripts.evaluate --out artifacts/evaluation.json
```

Tests use offline fixtures and injected provider responses. They exercise research flow, provider HTTP contracts, evidence integrity, cancellation, persistence, session isolation, exports, and request boundaries. Evaluation failures stay visible and produce a nonzero CLI exit code.

**See [VERIFICATION.md](docs/VERIFICATION.md) for the actual checks run for this delivery.** A passing fixture suite is not a measurement of real-world model accuracy.

## Container deployment

```bash
docker compose up --build
```

Open **http://localhost:8000**. The container runs as a non-root user and stores SQLite data in the named `groundwork-data` volume.

For an internet deployment, use a container host with a persistent volume mounted at `/data`, HTTPS, and one application process. Set `GROUNDWORK_SECURE_COOKIE=true` and `GROUNDWORK_ALLOWED_ORIGINS` to the exact HTTPS origin. Keep live mode disabled unless you configure a private owner token and server-side provider keys.

This is intentionally a **single-process worker pool**. Do not increase Uvicorn workers or replicas against the same SQLite file: startup recovery and concurrency limits are process-local. A distributed queue and shared database are future scaling work.

Public demo: https://groundwork-research-studio.onrender.com (deployment state should be verified after each push). Free-tier storage may be reset after service restarts.

## API

Interactive documentation: **/docs**. OpenAPI schema: **/openapi.json**.

| Route | Purpose |
| --- | --- |
| `GET /api/health` | Provider readiness without keys |
| `GET /api/examples` | Curated demo cases |
| `POST /api/runs` | Queue a demo or authorized live run |
| `GET /api/runs` | This browser session's history |
| `GET /api/runs/{id}` | State, evidence, report, and activity |
| `POST /api/runs/{id}/cancel` | Request cancellation |
| `DELETE /api/runs/{id}` | Remove a finished run |
| `GET /api/runs/{id}/export?format=html` | Download Markdown, HTML, or JSON |
| `GET /api/evaluation` | Execute offline evaluation |
| `GET /api/runs/{id}/audit` | Session-owned provenance audit and disposable stress tests |
| `GET /api/runs/{id}/audit?download=true` | Export structured audit JSON |

History uses an opaque HttpOnly cookie, not a user account. It is not synchronized across devices. Clearing the cookie removes that browser's access to prior history, while stored records remain on the server.

## Repository map

| Path | Responsibility |
| --- | --- |
| `groundwork/engine.py` | Research orchestration and stopping conditions |
| `groundwork/schemas.py` | Validated model-output contracts |
| `groundwork/verification.py` | Evidence/citation checks and report rendering |
| `groundwork/clients/` | Gemini, Claude, Tavily, and safe HTTP transport |
| `groundwork/data/examples.json` | Curated source snapshots |
| `server/app.py` | HTTP API and frontend serving |
| `server/service.py` | Workers, progress, cancellation |
| `server/store.py` | SQLite persistence and recovery |
| `server/evaluation.py` | Executable offline evaluation |
| `server/integrity_lab.py` | Per-run integrity analysis and disposable adversarial tests |
| `frontend/src/` | React workbench and evidence interactions |
| `tests/` | Backend, integration, and boundary checks |
| `docs/` | Architecture, verification, sources, and presentation guide |

## Scope and next steps

Quote checks are lexical, not an entailment model. Source quality and completeness require judgment. Live retrieval can return short excerpts when full text is unavailable, and that provenance is labeled. Source text can contain hostile instructions; structured boundaries and deterministic validation reduce exposure but do not establish a prompt-injection-proof system.

The app has no account system, shared workspaces, vector index, distributed queue, or production usage benchmark. Those are possible extensions, not completed features. A useful next experiment is a small, human-reviewed set of live research questions with answer rubrics, evidence labels, and measured provider usage.

## Author and license

Built for **Priyanshu Bhagat**. MIT license; retain the included license when redistributing.
