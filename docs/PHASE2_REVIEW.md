# GroundWork Phase 2 — independent-style implementation review

Review completed against the Phase 1 source archive supplied in this conversation, not against any unseen updates to the user's local repository. This is an implementation/test review, **not** a factual-accuracy validation or verified public deployment.

## Review verdict

**Ready for local installation and CI validation, subject to a successful fresh Vite build and live deployment smoke test on the target machine.** No Gemini/Claude/Tavily calls were made in this review; the optional provider baseline requires explicit credentials and consent.

## What was actually inspected

| Area | Review method | Result / caveat |
|---|---|---|
| Dataset and label provenance | Inspected fixture builder and deterministic hash; checked 48-case breakdown and unchanged originals | Pass for synthetic quotation-provenance labels. No independent human review. |
| Baselines | Inspected the ID-only, exact-substring and production `verify_claims` paths | All three run over the same source snapshots; 50% / 75% / 100% constructed-fixture accuracy. |
| Scoring integrity | Exercised TP/TN/FP/FN, no-prediction, abstention, unknown IDs, duplicates, and malformed decisions | Pass. All-suite accuracy is abstention-aware; answered-only accuracy is separate. |
| Hidden-label handling | Inspected `case_input()` sent to the opt-in model runner | Gold, mutation type and case identifier excluded from the prompt. The public dataset is not an unseen holdout. |
| Paid-request boundary | Inspected CLI-only model runner and explicit `--confirm-provider-charges` flag | Pass by code inspection/tests; real provider use not verified. No web route invokes the paid baseline. |
| Security/session isolation | FastAPI TestClient exercises anonymous benchmark, export, private session telemetry, and unsupported methods | Pass; another browser cannot access saved-run telemetry. The public benchmark fixtures are intentionally public. |
| User experience | JSX parsed/transpiled with TypeScript compiler, CSS parsed with PostCSS, component utilities exercised by Node tests | Syntax pass. Cannot claim a fresh Vite production build or actual browser interaction passed in this environment. |
| Offline benchmark reproducibility | Generated `docs/benchmark-results.json`, compared it byte-for-byte as JSON with current evaluation | Pass; changing fixture content or scored logic requires updating the checked-in report. |
| Installation | Clean Phase 1 source install and re-install tests | Recorded in release QA log; safe installer validates all paths before writing and backs up modified files. |
| Live deployment | No Render deployment in this environment | Not verified; user must push/redeploy and smoke-test. |

## Adversarial findings and corrections

1. **False accuracy from partial evaluation:** Unattempted model predictions now become `abstain`; they cannot inflate `accuracy_all_cases`. Both coverage and accuracy-on-answered are shown separately.
2. **Prompt leakage risk:** Model baseline prompts are generated from an explicit `case_input` allowlist, not full dataset rows, so expected label and mutation type aren't included. The dataset remains openly inspectable and not blinded against prior training.
3. **Order bias:** Short real-model comparisons are interleaved across all four mutation types instead of evaluating only positive cases first.
4. **Misleading monetary figures:** No token pricing or USD figures are guessed. The optional real experiment reports actual attempts/tokens/duration and leaves `cost_usd: null`.
5. **Semantics conflated with quote presence:** Meaning-inversion examples are unscored and explicitly labelled a blind spot. They are not counted as successful fact-checks.
6. **State leakage risk:** Run diagnostics read `RunStore.list(owner, ...)` using the current browser's hashed session token; no cross-user aggregate is exposed.
7. **Installer collisions:** Installation aborts on new-file conflicts or partial integration instead of overwriting a local version. It also supports a no-write dry run and keeps backups under ignored `.groundwork`.

## Test evidence

- Backend: `python -m pytest -q` — **104 passed**.
- Frontend utilities: `cd frontend && npm test` — **14 passed**.
- JSX: `typescript.transpileModule` for the new/modified React and JS entrypoints — parse succeeded.
- CSS: `postcss.parse` of `frontend/src/benchmark.css` — parse succeeded.
- CLI: `python -m scripts.benchmark --output docs/benchmark-results.json` — reproduced 48-case scorecard.
- `npm ci --offline` failed because `vite-7.3.8.tgz` is not cached; online `npm ci` failed because `registry.npmjs.org` was not reachable (`EAI_AGAIN`). **Therefore a fresh `npm run build` was not executable here.** No claim of success is made for it.

## Open risks and next independent work

- **High, methodology:** Three topics and synthetic mutations do not establish real-world citation accuracy, semantic entailment, or report quality. Obtain representative questions and independent reviewers before presenting such metrics.
- **High, deployment:** Confirm Vite production build and the Render deployment after applying; test dashboard navigation, exports, filters, mobile layout and session isolation in the target browser.
- **Medium, provider experimental validity:** A genuine single-shot LLM run still needs credentials; control source inputs, prompts, model versions and budgets before reporting model comparisons. Provider cost attribution remains unmeasured without price records.
- **Medium, source quality:** Source excerpts are short curated snapshots; verification doesn't establish complete context, independence, truth, temporal freshness or trustworthiness.
- **Low, scaling:** The public endpoint evaluates 48 tiny fixtures per request. Larger test sets will need caching, pagination, storage and rate-limiting policy.

## Honest headline for GitHub

> Built a reproducible evidence-provenance benchmark with 48 constructed claim/source cases, three deterministic baselines, abstention-aware scoring, an interactive failure explorer, a blank human-annotation workflow and opt-in model experimentation.

Avoid: "100% factual accuracy," "48 real-world research questions," "human-reviewed benchmark," or "improved LLM accuracy by 50%."
