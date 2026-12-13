# Presenting GroundWork to recruiters

Prepared for Priyanshu Bhagat. The goal is to make the implementation easy to inspect and explain. Your strongest story is that you made an AI-generated report traceable: a reviewer can move from a paragraph to its evidence claim, exact source excerpt and research question, then see the remaining uncertainty.

GroundWork also gives you a different discussion from a log-triage project. This application deals with open-domain retrieval, fallible model output, interactive evidence inspection and bounded asynchronous jobs. Keep the interview focused on the engineering decisions you can demonstrate in the current code.

## Résumé entry

**GroundWork — Evidence-Linked Research Studio**  
React, JavaScript, FastAPI, Python, SQLite, Pydantic, Gemini/Anthropic APIs, Tavily

Suggested bullets, to use after you have run the project yourself, reviewed the implementation and can explain your contribution:

- Developed a React and FastAPI research studio with background research jobs, browser-scoped history, cancellation, and Markdown, HTML and JSON report exports.
- Implemented a staged research workflow that plans questions, retrieves source text, extracts attributed claims, follows evidence gaps, and critiques cited drafts within source, round and revision budgets.
- Added deterministic quote-presence and citation-reference checks, an inspectable evidence graph, and offline tests covering fabricated quotes, invalid citations, provider failures and adaptive follow-up research.

These bullets describe implemented capabilities. Do not add user counts, accuracy improvements, cost reductions, latency improvements or a deployment claim unless you have personally measured or completed them. The current verification report records what was actually tested. If a résumé needs only two bullets, combine the first and third around the interface, persistence and verifiability.

### GitHub description

> Evidence-linked research studio with React, FastAPI, adaptive research, inspectable citations, curated demos and reproducible provenance checks.

### A clear project introduction

> GroundWork turns a research question into an inspectable brief. It keeps the research plan, claims, source excerpts and unresolved questions beside the report, so a reader can examine how a conclusion was produced.

Use a real repository link once the code is committed. Add a deployed demo link only after you have deployed and checked it. Put a screenshot of the report and evidence drawer near the top of the README, then provide the no-key demo instructions. A reviewer should be able to identify the purpose and try a case without searching through configuration notes.

## A 90-second recruiter walkthrough

The following script is about 190 words. Adapt it to what you personally built and understood.

> “This is GroundWork, a research studio I developed to make AI research easier to inspect. The central feature is the evidence trail: a report paragraph links to a claim, a quoted source passage and the question that passage helps answer.
>
> “I’ll use the RAG versus fine-tuning case. This is clearly labeled as a curated demo, so it works without API keys. In live mode, the backend plans subquestions, uses Tavily to retrieve source text, extracts candidate claims and decides whether a targeted follow-up would help. Python controls the source and round budgets.
>
> “Here I can open a citation and see the exact source excerpt. The quote check only proves those words occur in the retained text; it does not prove the interpretation is correct. That is why limitations and partially answered questions stay visible.
>
> “The backend runs jobs outside the request handler, stores progress in SQLite and supports cancellation and exports. The Evaluation screen executes checks for fabricated quotes and broken references. I tested the workflow with deterministic provider doubles; live provider validation is a separate step.
>
> “The main design tradeoff was keeping model judgments flexible while making identifiers, budgets and provenance checks deterministic.”

## A five-minute technical demo

| Time | Action | Point to explain |
| --- | --- | --- |
| 0:00–0:40 | Open the workspace and select the RAG/fine-tuning demo | State the question, identify the curated-demo badge and explain why a reviewer needs no credentials |
| 0:40–1:30 | Open the report and click a citation | Trace paragraph → claim → exact quote → source; distinguish quote presence from semantic support |
| 1:30–2:15 | Open Evidence, filter by a question, then view the Research map | Show the data relationships and a partially answered question; explain that graph edges are references |
| 2:15–3:00 | Open Activity and return through history | Explain stage events, polling, durable snapshots, background workers and browser-session ownership |
| 3:00–3:45 | Open Evaluation and rerun the checks | Discuss a fabricated quote, an invented citation and the intentional semantic-limit case; state the scope of the evaluation |
| 3:45–4:30 | Export Markdown or printable HTML | Demonstrate a complete artifact a user can inspect outside the app; HTML can be printed to PDF by the browser |
| 4:30–5:00 | Show the adaptive-loop test and architecture document | Explain source-slot reservation, bounded revisions, single-process deployment and the next measurement you would add |

If you have configured live access and verified it beforehand, prepare a narrow technical question as an optional additional demonstration. Avoid depending on a fresh live provider response for the only version of your interview demo. The curated mode demonstrates the product, while the code and offline live-path tests demonstrate the workflow implementation. Say clearly which mode is being shown.

## Questions you should be able to answer

### What makes this more than a single prompt with a search result?

The engine has separate validated stages and explicit state. It plans questions, records source content, proposes attributable claims, checks quotation presence, reviews gaps, may retrieve additional evidence, writes cited sections and critiques the draft. Each stage emits inspectable progress. Explain the control flow in `groundwork/engine.py` rather than just listing tools.

### Is this a collection of independent agents?

It is a staged workflow with an adaptive research loop. Planning, extraction, review, writing and critique have distinct roles, but they share one orchestrator and the selected model provider. The critic provides another assessment, not independent consensus. This distinction makes the architecture easier to describe accurately.

### How do you prevent fabricated evidence from becoming a citation?

Code creates source and claim IDs. Each proposed claim's quote is checked against its attributed source text, with whitespace and Unicode normalization. A report paragraph must cite a known claim whose quotation matched. Duplicate identifiers and references to missing sources are rejected. A fabricated quote or unknown citation cannot pass those checks. An unsupported interpretation using a real quote can still pass, which the evaluation explicitly demonstrates.

### What happens when the model emits malformed JSON or an invalid schema?

The adapter parses JSON and the stage validates it using a bounded Pydantic model. Invalid structured output fails the stage with a safe error. Citation-invalid report drafts can use the configured revision allowance; persistent invalid references fail the run. Provider errors do not silently turn into invented research. See `groundwork/clients/llm.py`, `groundwork/schemas.py` and the writer checks in the engine.

### How does the second research round actually do useful work?

The engine reserves source capacity instead of consuming the entire allowance immediately. The reviewer identifies a gap and proposes focused follow-ups. Unsearched initial questions can also carry forward. The next round searches those pending questions, deduplicates results and respects the total source limit. `test_insufficient_first_round_reserves_budget_for_targeted_followup` exercises this behavior with controlled providers.

### What do the percentages on the screen measure?

Quote match rate measures text presence across candidate claims. Citation validity measures whether references resolve to matched claims. Coverage counts plan questions assessed as answered; live assessment also requires matched evidence. None is a measured factual-accuracy score. A useful answer can have complete quote matching and still have an unresolved decision, as the demo cases show.

### Why use SQLite and a thread pool?

They keep the prototype straightforward to run and inspect. SQLite persists snapshots and history. The bounded thread pool performs blocking provider work outside the request handler. A process-local design supports this deployment, but it is not a distributed job queue. Scaling across independent workers would require shared coordination, cancellation and rate limiting, along with explicit persistence and migration decisions.

### How are runs and credentials isolated?

Provider keys stay on the Python server. A browser receives a random HttpOnly cookie; its hash scopes run reads and mutations. Live calls additionally require the server's live switch and owner access token. This provides browser-scoped history, not full accounts or cross-device login. The front end renders text without treating generated prose as trusted HTML.

### How is cancellation handled?

The run service sets a cancellation event and records a terminal state. The engine and HTTP retry loop check that signal between bounded operations. An already running HTTP request may continue until it returns or times out. Later results cannot overwrite a cancelled run as completed. Explain this practical limit instead of promising an immediate network interruption.

### How did you test a live workflow without spending API credits?

The engine accepts injected adapters. Controlled doubles exercise planning, extraction, gap review, follow-up retrieval, writing, critique and citation repair. `httpx.MockTransport` tests actual provider request formats and failure handling separately. The demo cases exercise real provenance checks on fixed evidence. These tests establish code behavior for the supplied cases; they do not establish live model quality. Use the current [verification report](VERIFICATION.md) for exact executed checks.

### Is there a vector database or fine-tuned model?

The current project uses web search and retained source text to augment report generation. It does not train a model or maintain an embedding index. If you later add a private-document collection, an indexed retrieval layer would be a new feature with its own relevance evaluation. Avoid listing vector databases, fine-tuning or LangGraph in the stack unless you actually implement them.

## Personal preparation before interviews

Work through these tasks yourself so the project becomes something you can defend and extend:

1. Run the backend and frontend from the README, then complete all three demo cases. Identify where each source and claim is stored.
2. Choose one citation and trace its path through the React component, API response, stored run and verification function. Explain each identifier without reading a script.
3. Read the adaptive-loop test and change its fake first review from sufficient to insufficient. Predict which query should run next before executing the test.
4. Temporarily alter a copied demo quotation and observe the failing check. Restore the fixture afterward. Explain why changing only the claim's interpretation can expose a semantic limitation without breaking text matching.
5. Inspect the source reservation, request timeouts, retry conditions and revision allowance. Be able to explain how each bounds a different kind of failure.
6. Make one meaningful improvement of your own, record the problem and your decision, and keep a focused commit. Examples include improving a confusing evidence interaction or adding a tested regression for a failure you discovered.
7. Rehearse the 90-second and five-minute versions, then answer the questions above without memorizing their wording.

Describe AI assistance and collaboration honestly when asked. You can explain the parts you designed, changed, tested and understood. Do not claim sole independent implementation of code you cannot explain. The strongest ownership signal is your ability to reproduce a behavior, reason about a failure and make a correct change.

## Current limits and defensible next steps

| Current limit | Useful next step | Evidence needed before adding a result to your résumé |
| --- | --- | --- |
| Quote presence and known references do not prove entailment | Add an independent assessment of whether each cited passage supports its claim | A labeled sample, grading rubric and measured agreement/error analysis |
| No measured answer-quality benchmark | Create a small set of research questions with expected evidence and known gaps | Held-out cases and a documented scoring procedure |
| Live provider calls were not part of this build's verification | Run account-specific smoke tests after setting keys and current model IDs | Saved request settings, redacted results and reproducible commands |
| Single-process scheduling and cancellation | Introduce a durable worker queue when the deployment needs multiple processes | Failure recovery tests and measured queue behavior |
| Browser-session history | Add explicit accounts and user-owned projects if cross-device access is needed | Authentication/authorization tests and a clear data model |
| Search excerpts and source selection can be incomplete | Add source-quality policies and retrieval evaluation | Labeled relevance judgments and source coverage analysis |

Keep future work out of the implemented-feature list. You already have a coherent demonstration: a usable research interface, an adaptive workflow, durable execution state, source-linked reports and honest evaluation boundaries. Present those clearly, then use the remaining limitations to show that you understand where the system needs further evidence.
