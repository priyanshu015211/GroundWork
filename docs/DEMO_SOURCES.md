# Demo source provenance

GroundWork includes three curated research examples so a reviewer can explore the complete application without provider credentials. These examples replay authored reports and short, preserved source excerpts; they are not live research, model outputs, or evidence of model accuracy.

## Snapshot and verification method

All pages below were opened and checked on **13 December 2026**. Each source record preserves one brief verbatim passage, its public URL, the publisher, and the retrieval date. The excerpts are deliberately short; the original page contains the context needed to assess the associated claim. No full source pages are redistributed.

The application can check that a claim’s quoted passage appears in its saved source excerpt and that report citations refer to known claim IDs. Those are deterministic provenance checks. They do **not** prove that a quote entails the claim, that the source is correct, or that the report is complete.

Each example contains three research questions, four sources, and four claims. The workload-specific final question remains partially answered because no private dataset, performance benchmark, or product evaluation was conducted. Recommendations are authored interpretations. Items in the `contradictions` field are explicitly identified as conditional tradeoffs or clarifications; no disagreement between sources is fabricated.

## RAG or fine-tuning?

**Research question:** Should a customer-support assistant use RAG, fine-tuning, or both?

| Source / claim | Publisher and page | What the source supports |
| --- | --- | --- |

| `s1` / `c1` | [Microsoft guidance: RAG and changing knowledge](https://learn.microsoft.com/en-us/azure/foundry/concepts/retrieval-augmented-generation) | Microsoft recommends RAG for answers that depend on private or frequently updated information. |

| `s2` / `c2` | [Google guidance: supervised tuning and labeled examples](https://docs.cloud.google.com/gemini/platform/models/capabilities/tuning/supervised-tuning) | Google describes supervised tuning as suitable for a defined task supported by labeled training examples. |

| `s3` / `c3` | [Microsoft guidance: evaluating retrieval and answers](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/rag-evaluators) | Microsoft separates retrieval-process evaluation from evaluation of the final generated answer. |

| `s4` / `c4` | [Microsoft learning module: combining optimization approaches](https://learn.microsoft.com/en-us/training/modules/optimize-generative-ai-model-performance/) | Microsoft presents prompting, RAG, and tuning as approaches that can be combined. |


**Open question:** No representative support-ticket dataset was evaluated, so these sources cannot identify a winning configuration for this product.

## When to outgrow SQLite

**Research question:** When should a growing web application move from SQLite to PostgreSQL?

| Source / claim | Publisher and page | What the source supports |
| --- | --- | --- |

| `s1` / `c1` | [SQLite guidance: choosing the right database](https://www.sqlite.org/whentouse.html) | SQLite serializes writes within a database file; overlapping write demand therefore matters when choosing a database. |

| `s2` / `c2` | [SQLite guidance: WAL concurrency](https://www.sqlite.org/wal.html) | SQLite WAL allows readers and a writer to make progress concurrently, without making multiple writers simultaneous. |

| `s3` / `c3` | [PostgreSQL guidance: snapshot-based concurrency](https://www.postgresql.org/docs/current/mvcc-intro.html) | PostgreSQL uses multiversion concurrency control so statements work with a database snapshot. |

| `s4` / `c4` | [PostgreSQL guidance: client and server architecture](https://www.postgresql.org/docs/current/tutorial-arch.html) | PostgreSQL separates client applications from the database server, including deployment on different hosts. |


**Open question:** No workload traces, write-transaction timings, or contention measurements were provided.

## Does this need an agent?

**Research question:** When should a product use an AI agent instead of a predefined workflow?

| Source / claim | Publisher and page | What the source supports |
| --- | --- | --- |

| `s1` / `c1` | [Anthropic guidance: choosing workflows or agents](https://www.anthropic.com/research/building-effective-agents) | Anthropic recommends workflows for tasks that benefit from a predictable, defined sequence. |

| `s2` / `c2` | [LangChain guidance: dynamic agent control](https://docs.langchain.com/oss/python/langgraph/workflows-agents) | LangChain distinguishes agents by their ability to choose their own process dynamically. |

| `s3` / `c3` | [Anthropic guidance: evaluating agent tools](https://www.anthropic.com/research/writing-tools-for-agents) | Anthropic recommends evaluating tools together with the agents that use them. |

| `s4` / `c4` | [Microsoft guidance: limiting agent iterations](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/ai-agent-design-patterns) | Microsoft recommends iteration limits to bound repeating tool-call loops. |


**Open question:** The sources do not provide an evaluation of this product, so there is no measured benefit from adding autonomy.

## Keeping the examples honest

- Keep the demo label visible when replaying these records.
- Preserve source retrieval dates when copying a fixture into a run.
- Do not replace a failed live request with a successful demo result.
- Do not present fixture replay duration as live model latency.
- Recheck source wording before editing preserved passages. A page may change after the snapshot date.
- Keep any future benchmark results separate from these deterministic consistency checks.

## Notes about scope

The database example describes architectural differences; it contains no measured throughput or user-count migration threshold. The RAG example does not prescribe a cloud vendor, a model, or a numeric quality gain. The agent example uses the general workflow-versus-dynamic-control distinction from Anthropic’s 2024 article; its historical tooling list is not used as a current framework recommendation.
