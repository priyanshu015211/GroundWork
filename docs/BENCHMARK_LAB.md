# GroundWork / Phase 2 — Research Evaluation Studio

## Scope and interpretation

This release adds a **repeatable quotation-provenance evaluation** to GroundWork, plus a safe path for running an opt-in real-model baseline and collecting human semantic reviews. It deliberately does **not** invent a semantic accuracy score or claim that any model has been validated on independent real research questions.

The current no-key suite is constructed from the three public, curated demonstration topics. For each of their 12 claim-to-source pairs, it generates four cases: 

| Mutation | Count | Provenance gold label | Why |
|---|---:|---|---|
| Original quotation | 12 | Accepted | The recorded quotation occurs in its claimed source. |
| Re-formatted source text | 12 | Accepted | Only whitespace changes; normalized quotation matching should still succeed. |
| Fabricated quotation | 12 | Rejected | The supplied passage does not occur in the retained excerpt. |
| Misattributed source | 12 | Rejected | The quote belongs to another source record. |

**Total: 48 constructed provenance cases, 24 positive and 24 negative, across three research topics.** These are not 48 independently collected research questions. Labels are deterministic consequences of authored modifications. They are not human-reviewed fact or entailment labels and are not suitable for claims about accuracy in open-domain research.

### Baselines

The dashboard executes these three code paths over identical cases:

- **Identifier-only:** accepts an existing source ID and question ID with a non-empty quote. It does not check source text.
- **Literal substring:** additionally requires a byte-level substring within the claimed source excerpt. It cannot tolerate whitespace changes.
- **GroundWork production provenance:** calls the same `verify_claims` implementation used by the research engine, including normalized quotation matching and reference validation.

A separate **single-shot Gemini/Claude baseline is optional, deliberately billable, and run only from the CLI**. It receives the same case fields, but not gold labels or mutation types. It is a quotation-provenance model benchmark, not a comparison of complete research-generation systems. The default public web page never calls a paid provider.

### Offline results on the constructed suite

The values below were computed by `python -m scripts.benchmark`, not estimated from a screenshot.

| System | Accuracy on all 48 | Precision | Recall | F1 | False acceptance (24 invalid cases) |
|---|---:|---:|---:|---:|---:|
| Identifier-only | 50.0% | 50.0% | 100.0% | 66.7% | 100.0% |
| Literal substring | 75.0% | 100.0% | 50.0% | 66.7% | 0.0% |
| GroundWork quote presence | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% |

A 100% result here only says the constructed mutations were handled according to their **provenance** labels. In fact, the accompanying 12 **unscored meaning-inversion demonstrations** show how the very same matched quotation can be attached to an unsupported interpretation. Those 12 are **not counted** as detections or correct judgments.

## Metric definitions and safeguards

- Positive class = valid *source/quote attribution*, **not** true factual support.
- `TP`: accepted valid quotation; `TN`: rejected invalid quotation.
- `FP`: accepted invalid quotation; `FN`: rejected valid quotation.
- `precision = TP / (TP + FP)`; `recall = TP / all positive cases` (including abstentions); `F1` is their harmonic mean.
- `accuracy_all_cases = (TP + TN) / entire suite`, counting abstentions as not correct.
- `accuracy_on_answered = (TP + TN) / cases with a decision`. Use alongside `coverage`; **never** report it alone.
- `false_acceptance_rate = FP / all negative cases`, including abstained negatives in the denominator.
- `coverage = cases with a binary prediction / all cases`. Omitted cases are abstentions.
- If no positive prediction or no measured denominator exists, the relevant metric is `null` (“Not measured”), not a fabricated percentage.

The dataset has a SHA-256 fingerprint of canonical data, including source snapshots, claim text and gold labels, so imported results can be rejected if generated for another suite version. The dataset is public and constructed; it is not an unseen test split. Treat performance as a reproducibility demonstration, **not** an unbiased generalization estimate.

## Commands

From the GroundWork root:

```powershell
python -m pytest -q
python -m scripts.benchmark
python -m scripts.benchmark --output artifacts/benchmark/provenance-report.json
python -m scripts.benchmark --review-template artifacts/benchmark/review-template.json

cd frontend
npm ci
npm test
npm run build
cd ..
```

Review the dashboard at **Evaluation → Benchmark studio**. Select a checker to compare metrics, filter the 48 individual tests, click a row to inspect the quoted passage and attributed source snapshot, and download the full JSON report. Open **Integrity checks** to see the original test harness, which has not been replaced.

The JSON review-template download has blank `semantic_label`, `reviewer`, `reviewed_at` and `justification` fields. It is only a worksheet. For meaningful human labels, reviewers need full original source pages, retrieval dates, source reliability checks and context beyond the short demo excerpts. Do not fill the entries with the mechanical provenance label.

### Optional real single-shot provider experiment (NOT run in this release)

By default, nothing contacts Gemini or Claude. To explicitly run a small real-model baseline, configure the selected provider API key in local `.env`, inspect provider pricing, then run:

```powershell
python -m scripts.run_single_shot_baseline --provider gemini --max-cases 8 --confirm-provider-charges --out artifacts/benchmark/gemini-8.json
```

This can incur provider charges and can fail depending on the model and account. It records the actual provider model, attempted cases, request attempts, observed input/output token counts and elapsed wall time. `cost_usd` is left `null` rather than guessed. The remaining 40 cases are counted as abstentions for all-suite accuracy. To score an externally produced prediction file against this exact suite:

```powershell
python -m scripts.benchmark --predictions artifacts/benchmark/gemini-8.json --output artifacts/benchmark/gemini-scored.json
```

An external prediction file must contain `dataset_sha256` matching the current suite and an array of `{case_id, decision}` where decisions are `accepted`, `rejected`, or `abstain`. Duplicate and unknown case IDs are rejected. **Never put API secrets in benchmark JSON or source-control files.** `artifacts/` is gitignored.

### Recent-run diagnostics

The optional session diagnostics only consider the current browser's most recent saved runs (subject to the app's history limit). They distinguish demo and live modes, showing observed backend job duration and plan-question coverage where present. They do **not** claim to measure correctness or pricing. Local SQLite state on free hosting can be reset.

## Methodological limits and remaining independent work

1. **No independent semantic ground truth:** Human-labelled support/contradiction and two-reviewer adjudication are still needed before semantic precision/recall can be reported.
2. **Small, constructed dataset:** Only three source collections. The 48 variants are correlated. No confidence intervals, significance claims or real-world generalization are appropriate.
3. **Verifier circularity:** Gold values follow expected quote-presence rules. The GroundWork validator is tested against that rule, not an independently established standard of truth.
4. **Not an answer-generation contest:** The baseline checkers and optional single-shot provider classify a quotation. Neither is a single-shot full research report; a paired report-generation benchmark requires an independently reviewed answer set and equivalent retrieval budgets.
5. **No retrieval benchmark:** Search relevance, recall, source credibility and timeliness are out of scope.
6. **No fabricated cost or latency savings:** The no-key suite records no provider usage. Optional live experiments record actual provider observations but no USD estimates.
7. **Production/UX:** A fresh frontend Vite build and live Render smoke test must be completed in an environment with npm packages; this release is not silently deployed.

## Relevant source modules

- `server/benchmark.py`: fixture generation, stable hash, scoring, baselines, review worksheet, session-safe telemetry.
- `server/benchmark_live.py`: opt-in model experiment; never invoked by the FastAPI public route.
- `server/app.py`: read-only `/api/benchmark`, `/api/benchmark/review-template`, and browser-scoped `/api/benchmark/runs`.
- `frontend/src/components/BenchmarkDashboard.jsx`, `frontend/src/benchmark.css`: report, interactive comparisons and failure inspection.
- `scripts/benchmark.py` and `scripts/run_single_shot_baseline.py`: reproducibility and optional billable comparison.
- `tests/test_benchmark.py`, `tests/test_benchmark_api.py`, `frontend/src/lib/benchmark.test.js`: regression checks.
