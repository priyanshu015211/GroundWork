# GroundWork integration contract

Shared implementation contract. Source code is authoritative when details evolve.

## Engine interface (groundwork/engine.py)

`run_research(request: dict, *, settings: Settings, emit: Callable[[dict], None], cancelled: Callable[[], bool]) -> dict`

Request: `{topic: str, mode: "demo"|"live", provider: "gemini"|"anthropic"|"demo", example_id: str|null, max_rounds: 1..3, max_sources: 3..12}`.

Emitter payload: `{stage: str, progress: int, message: str, kind?: "info"|"warning", patch?: dict}`. Patch must only include run evidence/result fields, never status, ID, events or timestamps.

Engine returns questions, sources, claims, gaps, contradictions, report, metrics and warnings. The server owns run ID, status, events, times, failures and persistence. Cancellation raises `ResearchCancelled`. Other actionable exceptions should have sanitized, user-readable messages.

`list_examples()` in groundwork/demo.py returns public example summaries; `load_example(example_id)` returns a deep copy of the matching JSON fixture. Fixtures live in groundwork/data/examples.json as a JSON array. Unknown IDs raise ValueError.

## Result types

- questions: `[{id: "q1", text: str, rationale: str, status: "pending"|"answered"|"partial"}]`
- sources: `[{id: "s1", title: str, url: https URL, domain: str, excerpt: str, content?: str, retrieved_at: ISO date string, kind: str}]`
- claims: `[{id: "c1", text: str, source_id: "s1", quote: str, question_id: "q1", evidence_status: "verified"|"unverified", reason?: str}]`
- gaps: string array
- contradictions: `[{title: str, detail: str, claim_ids: string[]}]`
- report: `{title: str, summary: str, sections: [{heading: str, paragraphs: [{text: str, claim_ids: string[]}]}], limitations: string[], markdown: str}`
- metrics: `{sources: int, claims: int, verified_claims: int, quote_match_rate: 0..1, citation_validity: 0..1, coverage: 0..1, duration_ms: int, llm_calls: int, search_calls: int, input_tokens: int, output_tokens: int}`
- warnings: string array

An exact quote match confirms text presence only, not semantic entailment or truth. UI labels this "Quote matched", not fact-checked. Coverage is answered plan questions / all plan questions. Live answered status requires a reviewer assessment plus matched evidence; a matched quote alone only makes the question partial. Citation validity is known claim IDs / all cited claim IDs. Each report citation links through a claim to a source. Do not fabricate accuracy, cost or speed claims.

## Demo fixture schema

Each fixture has `{id, title, topic, description, tags: string[], source_count: int, estimated_seconds: int, questions, sources, claims, gaps, contradictions, report, warnings}`. Contents are curated sample research from actual primary sources; show a persistent demo badge. Curated snapshots are not live searches and are not arbitrary topic research. Keep quoted material below 25 words per original web source across fixture files. Include source provenance/access dates in docs/DEMO_SOURCES.md.

## API (root-owned server/app.py)

- GET /api/health: `{status:"ok", version:"1.0.0", providers:{demo:{configured:true,model:"curated"},gemini:{configured:bool,model:str},anthropic:{configured:bool,model:str}}, search_configured:bool, live_enabled:bool, auth_required:bool, limits:{max_rounds:3,max_sources:12}}`
- GET /api/examples: `{examples:[{id,title,topic,description,tags,source_count,estimated_seconds}]}`
- GET /api/runs: `{runs:[RunSummary]}` (newest first). Summaries have id, topic, mode, provider, status, stage, progress, created_at, updated_at, finished_at, metrics, example_id.
- POST /api/runs: request above, returns full run (202).
- GET /api/runs/{id}: full run.
- POST /api/runs/{id}/cancel: full run.
- DELETE /api/runs/{id}: 204; only terminal runs, otherwise 409.
- GET /api/runs/{id}/export?format=markdown|html|json: attachment; only completed runs.
- GET /api/evaluation: `{description:str,cases:[{name,category,passed,detail}],passed:int,total:int,scope:str}` executes deterministic fixture evaluation; no provider calls and no model accuracy assertion.

Full run: `{id, topic, mode, provider, example_id, status, stage, progress, created_at, updated_at, finished_at, options:{max_rounds,max_sources}, questions:[], sources:[], claims:[], gaps:[], contradictions:[], events:[{id:int,at:str,stage:str,message:str,kind:str}], report:null|Report, metrics:{...}, error:null|str, warnings:[]}`.
Status: queued|running|completed|failed|cancelled. Stage: queued|planning|searching|extracting|reviewing|writing|completed.
Errors: FastAPI `{detail: string|validation error[]}`; UI must render human readable detail.

An owner token through X-GroundWork-Token is required for live research; demo replay remains public. History and mutations are scoped to an opaque browser-session cookie. Frontend reads public configuration but never provider secrets. Do not set VITE_API_KEY. Vite dev proxy /api to http://127.0.0.1:8000. Production FastAPI serves frontend/dist when built. Frontend is React JavaScript, no TypeScript, npm scripts dev/build/test. Backend one-process SQLite deployment; no misleading distributed-worker claims.
