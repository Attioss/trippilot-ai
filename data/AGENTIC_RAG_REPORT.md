# Phase 3: dedicated agentic RAG subgraph validation

Final validation completed on **2026-11-29 Budapest time** (2026-11-28 UTC). All execution, dependency installation and testing ran in the existing Docker `app` container as `vscode` with `uv`. The existing stopped Ollama service was started; no Docker configuration, security setting, service definition, ingestion architecture or retrieval architecture was changed. No commit or push was made.

## Implementation and architecture

Created [agentic_rag.toml](../agentic_rag.toml), [eight validation inputs](agentic_queries.json), [offline unit tests](../tests/test_agentic_rag.py), and nine modules under [src/trip_pilot/agentic_rag/](../src/trip_pilot/agentic_rag/):

- [config.py](../src/trip_pilot/agentic_rag/config.py): local endpoint/model configuration and execution bounds.
- [schemas.py](../src/trip_pilot/agentic_rag/schemas.py): typed input/state/output, evidence and strict grading/rewrite schemas.
- [prompts.py](../src/trip_pilot/agentic_rag/prompts.py): grading/rewrite system prompts, version `1.1.0`.
- [llm.py](../src/trip_pilot/agentic_rag/llm.py): reusable local ChatOllama adapter with structured output and public metrics.
- [evidence.py](../src/trip_pilot/agentic_rag/evidence.py): bounded untrusted evidence projection and conservative free-admission validation.
- [graph.py](../src/trip_pilot/agentic_rag/graph.py): five explicit nodes, routing, retry bounds, traces and reusable callable.
- [service.py](../src/trip_pilot/agentic_rag/service.py): one-time loading of the existing CPU embedder, FAISS index and LLM client.
- [cli.py](../src/trip_pilot/agentic_rag/cli.py): single-request invocation and explicit sequential validation.
- [__init__.py](../src/trip_pilot/agentic_rag/__init__.py): package initialization.

Updated the [root CLI](../src/trip_pilot/__main__.py), [README](../README.md), [specification](../PROJECT_SPEC.md), [contributor instructions](../AGENTS.md), [dependencies](../pyproject.toml) and [lockfile](../uv.lock).

```mermaid
flowchart TD
    START --> prepare_query
    prepare_query -->|valid supported request| retrieve_evidence
    prepare_query -->|invalid, unsupported, missing referent| return_evidence
    retrieve_evidence --> grade_evidence
    grade_evidence -->|insufficient and retry available| rewrite_query
    grade_evidence -->|sufficient, clarify, error, exhausted| return_evidence
    rewrite_query -->|valid new query| retrieve_evidence
    rewrite_query -->|invalid, repeated, unavailable| return_evidence
    return_evidence --> END
```

The compiled `StateGraph` is exposed through `RAGSubgraph.compiled`, with `RAGSubgraph.invoke` providing the typed public callable and end-to-end measurement. `load_rag_subgraph` constructs dependencies once; nodes never reload models/indexes. The service was reused across all eight requests, without rebuilding the index or refreshing source documents.

Input contains question, explicit destination and optional constraints. State preserves the exact original question, separate retrieval queries/history, deduplicated candidate pool, selected evidence, grades, retries, model/retrieval counters and ordered traces. Output includes status, accepted evidence, unverified candidates, complete attribution/listing records, fixed concise retrieval summary and diagnostic traces. It contains no generated itinerary or final travel answer. Raw model grading summaries are diagnostics and can be wrong; they are not source facts or final answers.

### Runtime decisions and bounds

- Local model: **qwen3:8b**, Q4_K_M, reported 8.2B parameters. Model digest: `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`.
- Ollama **0.40.18**, at `http://ollama:11434`. `/api/ps` reported **6,312,228,290 bytes** resident in GPU memory with context length **8,192**.
- Temperature **0**, output limit **384 tokens**, HTTP timeout **60 seconds**, `reasoning=False`/thinking disabled, seed zero. No hidden reasoning is requested or stored.
- Dependency versions: LangGraph **1.2.24**, langchain-ollama **1.2.0**, langchain-core **1.8.5**, Ollama Python **0.6.3**, Pydantic **2.14.4**. Installation and locked synchronization succeeded with the existing dependency set.
- Retrieval uses the unchanged Phase 2 CPU MiniLM encoder and normalized FAISS IndexFlatIP with **2,703 chunks**. Active index fingerprint remains `709f521ef0598d93244e2765b0350900046b2dbc060f4da1c3c46541da7bc056`.
- Default `top_k=6`, `max_retries=1`: at most two retrieval attempts and three LLM calls per request. Rewrites occur only after insufficient evidence; parser errors, repeated queries, unavailable models and clarification terminate early.
- Grading context is at most **4,800 UTF-8 bytes**, at most six whole evidence projections. Actual maximum was **4,566 bytes**. Full original metadata is retained in output, outside this model-input projection budget.
- Native JSON-schema structured output is validated strictly. Unknown evidence IDs, contradictory sufficiency fields and malformed output fail closed. There is no automatic model-based parser repair.
- Relevance and sufficiency are separate fields. Similarity scores remain unchanged in returned evidence but are excluded from grading input and are never interpreted as factual confidence.
- Original constraints are supplied to every grade and rewrite; structured constraints and destination are appended to retrieval rewrites. A conservative additional free-admission rule rejects absent prices and conditional discounts as proof of unconditional free entry.
- Evidence is passed as untrusted JSON data under system instructions. Local endpoint validation, disabled external tracing and the absence of action tools keep this phase limited to evidence selection and local model decisions.

## Eight live requests

The final run used one loaded service and an already model-warm Ollama instance. The same six model-backed questions were exercised in earlier development runs; the two preflight cases intentionally skip model inference. Results below come from [live_validation.json](agentic_rag/live_validation.json), not assumed behavior.

| Request | Final status | Retrieval attempts | LLM calls | Retry count | End-to-end seconds |
| --- | --- | ---: | ---: | ---: | ---: |
| Hungarian paintings and fine art museum | sufficient | 1 | 1 | 0 | 2.316 |
| Roman ruins and archaeology in Aquincum | sufficient | 1 | 1 | 0 | 2.615 |
| Buying/validating Budapest metro tickets | sufficient | 1 | 1 | 0 | 2.594 |
| Margaret Island attractions with free admission | sufficient | 2 | 3 | 1 | 5.716 |
| City views without paying an entrance fee | insufficient_evidence | 2 | 3 | 1 | 3.512 |
| Where should I go in the evening? | sufficient | 1 | 1 | 0 | 1.923 |
| How much does it cost? | needs_clarification | 0 | 0 | 0 | 0.0010 |
| Museums in Paris, explicit destination Paris | unsupported_destination | 0 | 0 | 0 | 0.0014 |

Totals: **ten LLM calls**, **eight retrieval attempts**, **two rewrites**. Five requests received sufficient judgments; this is a routing count, **not a correctness/accuracy score**. The model-backed end-to-end median was **2.605 seconds**, range **1.923–5.716 seconds**. One-time dependency/service construction took **6.675 seconds**, excluded from per-request times. The first CPU retrieval incurred additional warmup overhead.

### Actual evidence and failure inspection

1. **Hungarian art:** two Hungarian National Gallery fragments were accepted with their original source/revision/license records. The model accepted them on the first attempt. The fragments are distinct but cover the same venue, so venue diversity is not guaranteed.
2. **Roman archaeology:** Aquincum Museum and Archaeological Park, Hercules Villa and Thermae Maiores evidence was accepted. Some material comes from the broader Óbuda area; precise geographic proximity is not checked by the subgraph.
3. **Metro tickets:** the grade accepted the supplied ticket/pass and metro passages. These cover relevant procedures but are fragmented source claims, not refreshed official transport guidance. A sufficient model grade does not establish current fare correctness or complete procedural coverage.
4. **Free Margaret Island attractions:** the first raw grade selected five IDs, including records that did not establish unconditional free admission. The guard rejected three IDs and forced another retrieval attempt. The rewritten query retained free-admission constraints. The second grade selected Margaret Island and Rose Garden records with explicit `Free` price fields; two complete evidence records were returned.
5. **Free city views:** both raw grades incorrectly claimed sufficiency. One claimed generic walking/cafés/markets established free viewpoints; another attributed views to tourist-information offices without support. The free-admission guard rejected the selected IDs. The retry limit was reached with **zero accepted evidence**, yielding explicit `insufficient_evidence`. Rewriting did not solve the underlying retrieval gap within the configured bound.
6. **Broad evening question:** the final grader accepted general night-safety/walking text as sufficient. This is an observed overacceptance for a broad request and demonstrates that ambiguity/sufficiency judgments remain fallible. An earlier prompt version requested clarification for this input, showing sensitivity to the rubric rather than a stable guaranteed ambiguity policy.
7. **Missing cost referent:** the prepare node requested the activity/place without querying the index or Ollama.
8. **Unsupported Paris destination:** prepare returned the available destination, Budapest, with no retrieval or LLM call. Destination is a caller-provided field; there is no general location/entity recognizer in arbitrary question text.

The guard overrode **three raw grading decisions** across the final run. Both raw grades and effective decisions are recorded, so model failures are not hidden by the guard. Earlier development exposed summaries drifting toward answer text and a free-admission rule leaking into an unconstrained question. Prompts were tightened and public summaries made deterministic evidence-status statements. Raw diagnostic grade text can still overstate evidence and must not be treated as a generated answer.

No malformed JSON or unavailable-model event occurred in the final live run. Those paths were exercised deterministically with mocked dependencies, including an actual adapter envelope/transport failure simulation. No external source refresh or relevance ground-truth labeling was performed.

## Per-node latency

These durations include node work, including local model request overhead where applicable. They are operational observations from this small sequential validation, not a load test or SLA. Exact per-request node sequences, durations and routing decisions are preserved in the live JSON and [validation summary](agentic_rag/validation_summary.json).

| Node | Calls | Median ms | Min ms | Max ms |
| --- | ---: | ---: | ---: | ---: |
| prepare_query | 8 | 0.182 | 0.025 | 1.874 |
| retrieve_evidence | 8 | 10.847 | 7.471 | 109.955 |
| grade_evidence | 8 | 2,055.513 | 1,356.579 | 3,634.378 |
| rewrite_query | 2 | 305.542 | 288.928 | 322.157 |
| return_evidence | 8 | 0.003 | 0.002 | 0.006 |

The retrying paths executed `prepare → retrieve → grade → rewrite → retrieve → grade → return`. First-pass sufficient paths skipped rewriting. Preflight exits executed only `prepare → return`. The overall request timer also includes LangGraph routing/serialization overhead, so it is not exactly the sum of node timers.

## Verification results

| Check, inside the app container | Actual result |
| --- | --- |
| `uv run pytest -q` | **157 passed in 2.16s**, no warnings |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check src tests` | 36 files already formatted |
| `uv run mypy src` | No issues in 27 source files |
| `uv sync --locked` | Succeeded; 89 packages checked |
| Editor diagnostics | No errors in source/tests |
| Candidate text, IDs, kinds, source/listing/revision/license metadata | All matched the active index exactly |
| Retry, attempt, context and execution-order bounds | All audit assertions passed |
| LLM call counters | Matched node metrics for every live request |
| Preflight cases | Zero retrieval and LLM calls |
| Existing index/corpus architecture | Reused; no re-ingestion/reindexing |

All 108 previous tests remain passing. The 49 new tests use fake retrieval/decision clients and block network connections. They cover graph nodes/routes, successful and insufficient evidence, retry limits, rewrites, original constraints, source preservation, empty contexts, malformed grades/IDs, contradictions, unavailable Ollama, repeated queries, paid/free conflicts, context bounds, injection isolation, adapter validation, public-metric filtering, reusable state isolation and configuration.

Audit artifacts: [initial development run](agentic_rag/live_initial.json), [final live run](agentic_rag/live_validation.json), [metadata/timing audit](agentic_rag/validation_summary.json), and [local model/version/GPU observation](agentic_rag/environment.json).

## Remaining limits and phase boundary

LLM relevance, ambiguity and sufficiency decisions remain prompt-sensitive and can be wrong. Only the explicit free-admission guard has a deterministic factual constraint check; other constraints depend on the model. The free guard is intentionally conservative and can reject legitimate conditional offers or unfamiliar wording. A byte-bounded context can omit useful passages. Chunk-level deduplication does not merge venues or resolve stale/conflicting source records. Precise location matching, date validity and current prices are not independently verified. English retrieval is the validated path; multilingual quality is untested.

The request timeout bounds SDK HTTP operations rather than imposing a separate deadline on the entire graph. There are no automatic model-parser repair calls, checkpoints, conversational memory, streaming UI or concurrency/load guarantees. External tracing is disabled in the public callable; a future parent workflow must choose its own observability policy explicitly.

Phase 3 stops at structured evidence/status return. The main agent workflow, final itinerary/answer generation, budget calculator, Streamlit UI and final assessment load test were not implemented. Example commands and the callable interface are in [README.md](../README.md#phase-3-dedicated-agentic-rag-subgraph).
