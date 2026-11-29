# Phase 4: main agent, tools and grounded response validation

Validated on **2026-11-29**, entirely inside the existing Docker `app` container as `vscode`, using `uv`. This phase adds the main agent while reusing the unchanged ingestion pipeline, 2,703-chunk persistent FAISS index, CPU MiniLM encoder, local LLM adapter and dedicated five-node RAG subgraph. No dependency installation, Docker modification, ingestion refresh, reindex, commit or push was needed. Streamlit and the final assessment load test remain unimplemented.

## Created and updated files

Twelve modules were created under [src/trip_pilot/agent/](../src/trip_pilot/agent/):

| File | Responsibility |
| --- | --- |
| [__init__.py](../src/trip_pilot/agent/__init__.py) | Main application package |
| [config.py](../src/trip_pilot/agent/config.py) | Main limits and local LLM configuration |
| [schemas.py](../src/trip_pilot/agent/schemas.py) | Strict request, analysis, plan, response selection, typed state/output |
| [prompts.py](../src/trip_pilot/agent/prompts.py) | Versioned analysis, initial planning, replanning and response prompts |
| [planning.py](../src/trip_pilot/agent/planning.py) | User-fact/price anchoring, allowed plan policy, repeat detection, unresolved source prices |
| [budget.py](../src/trip_pilot/agent/budget.py) | Independent Decimal calculator and input/output contracts |
| [tools.py](../src/trip_pilot/agent/tools.py) | Typed compiled-RAG wrapper and budget tool |
| [grounding.py](../src/trip_pilot/agent/grounding.py) | Bounded source projection, exact-quote validation and source citation rendering |
| [graph.py](../src/trip_pilot/agent/graph.py) | Five main nodes, conditional execution/replanning, request-local retrieval reuse, callable interface |
| [service.py](../src/trip_pilot/agent/service.py) | One-time dependency construction, local configuration and telemetry disabling |
| [cli.py](../src/trip_pilot/agent/cli.py) | Single requests or explicit sequential validation using one service |
| [evaluation.py](../src/trip_pilot/agent/evaluation.py) | Recorded-result audit, arithmetic reproduction, citation/index checks and latency summaries |

Also created [travel_agent.toml](../travel_agent.toml), [eight live input requests](agent_requests.json), [budget tests](../tests/test_budget.py), [workflow tests](../tests/test_travel_agent.py) and this report. Updated the [root CLI](../src/trip_pilot/__main__.py), [README](../README.md), [PROJECT_SPEC](../PROJECT_SPEC.md) and [AGENTS instructions](../AGENTS.md). Existing dependency declarations and the lockfile remain sufficient.

Recorded artifacts are the [final live output](agent/live_checked.json), [validation audit](agent/validation_summary.json), [runtime/model observation](agent/environment.json), and five development iterations: [initial](agent/live_initial.json), [structured-plan validation](agent/live_validation.json), [first bounded replan attempt](agent/live_final.json), [replan feedback attempt](agent/live_release.json), [successful replan before retrieval reuse](agent/live_verified.json). These were six sequential iterations of the same eight hand-selected cases during development, not a concurrency/load test or independent relevance benchmark.

## Architecture and contracts

The main compiled `StateGraph` contains exactly five explicit nodes: `analyze_request`, `plan_subtasks`, `execute_tools`, `validate_results`, `generate_response`. The existing compiled RAG graph remains a separate reusable tool with `prepare_query`, `retrieve_evidence`, `grade_evidence`, `rewrite_query`, `return_evidence`. The combined Mermaid diagram and CLI/callable examples are in [README](../README.md#phase-4-main-travel-agent).

Strict input accepts question, destination, days/dates, travelers, budget/currency, constraints, explicit cost items/rates and authorization to omit optional costs. State/output retain original input, extracted analysis, approved details, plans, pending/completed tasks, tool inputs/outputs, full evidence/provenance, validation decisions, replan count, model metrics, response and ordered main/nested traces. The original question is never replaced by task queries. User-provided fields take precedence; extracted prices/units/currencies must be supported by verbatim user statements, and partial numeric substrings or truncated ranges are rejected. No missing preference is invented. English extraction remains a fallible model operation.

The planner selects either tool or both, and decomposes topics when useful. It cannot call unknown tools, invent cost IDs, omit mandatory costs, create cyclic/forward dependencies or submit ambiguous tool arguments. Budget-only structured plans contain one aggregate calculator task with an empty query. Mixed plans place the budget task after its knowledge dependencies. One task executes per `execute_tools` visit. Terminal clarification/model/input results defer remaining pending work.

Validation can replan for insufficient evidence, a recoverable tool failure or an over-budget result with an authorized optional reduction. Defaults are four tasks per plan and one replan; configurable upper bounds are six tasks and two replans. Missing prices alone do not cause a retry. Repeated tool-input plans stop; identical previously successful/insufficient retrieval inputs within a request reuse the complete original result with a recorded cache origin. An over-budget replan can remove only explicitly optional user costs after `allow_drop_optional=true`. Original constraints and mandatory scope remain unchanged. Exhaustion returns partial/terminal results instead of an unbounded loop.

`TravelKnowledgeTool` uses the existing `Request` and `RAGOutput` contracts and calls the existing compiled subgraph through its measured public wrapper. Returned chunk IDs, scores, text, listings/raw price fields/coordinates, source/revision URLs/IDs, attribution and licenses are preserved. Similarity is never interpreted as confidence. `BudgetTool` takes `BudgetInput`, returns `BudgetOutput`, and has no LLM dependency.

The calculator uses exact decimal-string amounts, `Decimal` arithmetic and 64-digit local precision for bounded calculations. Units distinguish person/group and day/one-time, with an additional positive integer quantity. It accepts narrow single amounts, ranges, supported currency markers and unconditional `Free`; unsupported discounts, age categories, seasonal alternatives, separators or fees remain unresolved. Known amounts with ambiguous units are rejected. Unknown rows have null totals, not invented zero amounts. Currency conversion requires a positive explicit direct rate and reference. Itemized rows retain original price text, origin, source references and assumptions; outputs retain exchange-rate provenance, subtotal bounds, unknowns, coverage and validation status.

`within_budget` confirms only the fully priced enumerated scope under supplied assumptions. Other statuses distinguish over-budget lower bounds, overlapping ranges, historical estimates, partial pricing, missing ceiling and invalid input. Historical Wikivoyage prices are never verified current offers. The main adapter keeps retrieved source prices unresolved when category/currency/basis is not explicit, preserving cleaned price text and evidence references plus untouched raw listing metadata in evidence. Even an easily recognized source free-entry string is conservatively unresolved in the main budget adapter until its price basis is supplied. The standalone calculator can calculate explicitly declared source prices/free admission, with historical-origin status when appropriate.

For response generation Qwen selects exact excerpts, IDs and optional day assignments. Python validates source membership, verbatim text and day bounds, then renders names and revision citations. Invalid/fabricated claims fail closed. A free-activity selection guard removes rental excerpts not established as free. Arithmetic text is rendered deterministically without an extra model call. This extractive design sacrifices polished synthesis to make factual attribution directly inspectable. It does not verify source truth, current availability or itinerary feasibility.

## Runtime and reproducibility

- Local model: **qwen3:8b**, 8.2B, Q4_K_M; model file **5,225,388,164 bytes**. Digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`.
- Ollama **0.40.18** at `http://ollama:11434`. Its runtime observation reported **7,411,114,966 bytes** resident in GPU memory with **16,384** context length.
- Main configuration: temperature 0, seed 0 through the reused adapter, thinking disabled, 1,200 output tokens, HTTP timeout 90 seconds, response evidence projection at most 6,500 UTF-8 bytes. Full prompt/schema/output budgeting fails closed.
- Nested RAG retains one retry, top six, 4,800 evidence bytes and 384 output tokens, while the factory aligns model/endpoint/context/timeout/temperature/thinking with main configuration. The independent `rag` CLI retains its own Phase 3 defaults.
- Versions: LangGraph **1.2.24**, langchain-ollama **1.2.0**, langchain-core **1.8.5**, Pydantic **2.14.4**, sentence-transformers **6.3.0**, FAISS CPU **1.16.0**, PyTorch **2.15.0+cpu**.
- Prompt version **1.2.0** in the final run; each main decision also records its system prompt SHA-256. The model tag can change outside the application, so the observed model digest and runtime versions are recorded rather than assuming the tag alone is immutable. Temperature/seed do not guarantee identical future model decisions.
- CPU MiniLM and persistent normalized FAISS IndexFlatIP are unchanged. Active fingerprint `709f521ef0598d93244e2765b0350900046b2dbc060f4da1c3c46541da7bc056`; native index **4,151,853 bytes**, metadata **9,788,469 bytes**. Full checksum verification matched Phase 2: vectors `d2a4d9d6af7960e50683ca5b0d00f62cfa015c5f173294f00ec8c8e3d2cd3747`, chunks `418c2a801c597d7c3207003622bb655b7a509c8bd479074efd90d0955e57a13a`.

The factory constructs the CPU model/index, compiled RAG service and two reusable local decision adapters once. Node calls do not reload assets. The factory currently initializes retrieval assets even for a process that will only calculate budgets; callers should reuse the service across requests. There is no additional service, paid API or remote inference. LangChain/LangSmith tracing, callbacks and Hugging Face telemetry are disabled. Traces contain public decisions and whitelisted metrics, never hidden reasoning or raw model messages.

## Final eight live requests

These results come from [live_checked.json](agent/live_checked.json), using one reused service and already warm Ollama. The same cases were used during development, so model/prompt caches were warm. Durations exclude **5.437 seconds** one-time dependency construction and include request routing, tools and response work. Status counts are workflow outcomes, not correctness scores.

| Case | Final status | Tools executed, including reuse | Replans | Actual LLM calls | Seconds |
| --- | --- | --- | ---: | ---: | ---: |
| Hungarian paintings/fine art museum | completed | Knowledge | 0 | 4 | 7.706 |
| Supplied hotel/meals range arithmetic | completed | Budget | 0 | 2 | 3.061 |
| Two-day art/Aquincum itinerary plus budget | partial | Knowledge ×2, budget | 0 | 5 | 16.979 |
| Optional spa removal after budget violation | completed | Budget ×2 | 1 | 3 | 4.441 |
| Free outdoor Margaret Island attractions | partial | Knowledge | 0 | 4 | 10.186 |
| Free city viewpoints | needs_clarification | Knowledge ×5, one cached | 1 | 15 | 25.896 |
| “How much does it cost?” | needs_clarification | None | 0 | 0 | 0.000869 |
| Paris museums, explicit destination | unsupported_destination | None | 0 | 0 | 0.000764 |

Totals: **33 actual LLM calls**, comprising **17 main decisions** and **16 nested RAG decisions**; **eight real RAG invocations**, one cached reuse, **12 retrieval attempts**, **four nested rewrites**, and **four budget calls**. Ollama reported **40,830 prompt-evaluation tokens** and **5,651 output tokens**, summed without counting cached traces twice. Model-backed end-to-end median was **8.946 seconds**, range **3.061–25.896 seconds**.

### Evidence, arithmetic and actual behavior

1. **Museum information:** retrieval-only planning returned two exact Hungarian National Gallery excerpts with revision-specific citations and complete license/source records. The two passages describe the same venue, so the answer repeats that venue rather than diversifying. There was one RAG grading call, plus main analysis/planning/selection; no budget tool ran.
2. **Budget-only:** natural-language extraction preserved a **40 EUR per-group/day** hotel rate and **10–15 EUR per-person/day** meals for two travelers and three days. The independent calculation gave hotel **120 EUR**, meals **60–90 EUR**, total **180–210 EUR** against **300 EUR**. No retrieval or response-generation model call occurred. This is coverage for those stated items, not proof that a complete trip costs that amount.
3. **Multi-tool itinerary:** the planner generated separate art and Roman-archaeology retrieval tasks, then a budget task depending on both. The response selected six verbatim citations organized into two suggested days. Arithmetic was hotel **40 × 2 = 80 EUR**, meals **15 × 2 × 2 = 60 EUR**, known subtotal **140 EUR**. Admission candidates remained unknown with their original historical price text; no HUF/EUR conversion or tariff selection was invented. The overall response is explicitly **partially priced**. Some quoted sites are in broader Óbuda rather than Aquincum itself, and day assignments are not a checked route. The budget includes unresolved retrieved venue candidates, including venues not ultimately selected into excerpts.
4. **Genuine conditional replanning:** the first budget task actually computed hotel **80 EUR** + meals **60 EUR** + optional spa **30 × 2 = 60 EUR** = **200 EUR**. Validation compared this to **150 EUR**, recorded `over_budget` and routed to `plan_subtasks`. The new plan explicitly omitted only authorized optional `spa`; the second calculator invocation returned **140 EUR** and `within_budget` for remaining enumerated items. The node order was `analyze → plan → execute → validate → plan → execute → validate → generate`. This was not a precomputed branch or simulated tool result.
5. **Free island activities:** raw selection included Rose Garden, Öko Playground and an island fragment mentioning rented vehicles. The output guard rejected the rental excerpt because its cost was not established as free, retaining two exact source-backed excerpts and returning **partial**. The guard rejection and original public model selection are both recorded. Playground suitability depends on the traveler; no age preferences were supplied or invented.
6. **Free viewpoints failed:** the first RAG attempt and retries did not establish relevant free-viewpoint evidence. The main replan expanded to four related subtasks, including one unchanged query. Its prior insufficient result was reused, avoiding three more LLM calls. The other new requests remained insufficient or ended in a generic RAG clarification. The final response has no factual recommendation/citation. The original question was concrete enough to search; the generic clarification is a model/routing limitation, not evidence that the user omitted an essential preference. Fifteen calls and 25.896 seconds are excessive for this unsuccessful case, despite explicit bounds and reuse.
7. **Missing cost referent:** preflight requested an activity/place with zero tool/model calls.
8. **Unsupported Paris:** preflight returned the indexed destination, Budapest, with zero tool/model calls.

### Development failures retained

Earlier real runs returned a budget amount with a currency suffix in its amount-only field; split one budget into separate item tasks; selected an empty retrieval task for arithmetic-only work; prematurely omitted an optional item; echoed an answerable museum question as clarification; repeated an unchanged replan; and included a textual query in a budget task. These outputs were rejected before unsafe execution or reported as errors. Native budget/knowledge plan schemas, amount patterns, clearer initial/replan prompts and repeat detection were tightened. The final successful replan used actual model decisions and tool arithmetic. Prior failed artifacts remain linked above rather than being replaced with fabricated successes.

No malformed JSON or unavailable-Ollama event occurred in the final run. Deterministic tests exercise these paths. The final free-viewpoint failure and rental-selection override remain visible; no relevance accuracy is claimed without labeled ground truth.

## Measured node and tool latency

Main-node durations include their tool/model work and exclude outer LangGraph overhead. The all-call response-node median is low because five invocations render deterministic budget/terminal output without another model call. The separate model-decision row shows the cost of the three source-selection calls.

| Main node | Visits | Median ms | Maximum ms |
| --- | ---: | ---: | ---: |
| analyze_request | 8 | 1,339.720 | 2,712.602 |
| plan_subtasks | 8 | 983.492 | 3,257.324 |
| execute_tools | 13 | 2,491.427 | 6,222.660 |
| validate_results | 8 | 0.009 | 0.014 |
| generate_response, all paths | 8 | 0.040 | 7,453.625 |
| Response-selection LLM call only | 3 | 5,358.242 | 7,453.441 |

| Tool/nested node | Calls | Median ms |
| --- | ---: | ---: |
| Knowledge tool, actual invocation | 8 | 3,477.093 |
| Knowledge reuse | 1 | 0.819 |
| Budget tool | 4 | 0.228 |
| RAG prepare_query | 8 | 0.222 |
| RAG retrieve_evidence | 12 | 11.214 |
| RAG grade_evidence | 12 | 2,432.076 |
| RAG rewrite_query | 4 | 381.738 |
| RAG return_evidence | 8 | 0.004 |

Exact per-request/main/nested/tool durations, route choices, selected task IDs, evidence IDs, retry counts, cache origins and public model token/timing metrics are in the live JSON and audit. A cached tool output retains its original RAG trace and original RAG `llm_calls`; the enclosing tool's `cached`/`cache_origin_result` and `llm_calls=0` explicitly identify reuse. Aggregate accounting excludes those original calls/tokens/timings from new execution totals.

## Checks and audit

All checks ran with the `docker compose exec -T -u vscode app` prefix:

| Check | Actual result |
| --- | --- |
| `uv run pytest -q` | **248 passed in 2.61s**, including all 157 previous tests |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check src tests` | 50 files formatted after correcting one formatting-only audit line |
| `uv run mypy src` | No issues in 39 source modules |
| `uv sync --locked` | Resolved 92 / checked 89 packages successfully |
| Editor diagnostics | No errors |
| Recorded budget recomputation | Every calculator output reproduced exactly |
| Evidence/citation audit | All text, source/listing/provenance records matched active index; all quotes were exact substrings |
| Index artifacts | Both checksums unchanged from Phase 2 |
| LLM-call/trace audit | Main + uncached nested counts matched; trace order valid; cached metrics not counted twice |

The **91 new tests** use deterministic arithmetic and mocked LLM/retrieval dependencies, with network connections blocked in the new workflow tests. They cover informational retrieval-only, budget-only, mixed/decomposed execution, actual over-budget-triggered mock replanning, unauthorized omissions, missing prices, ambiguous units/multipliers, explicit rates, free/historical/range prices, invalid tool arguments, unsupported/clarification cases, malformed structured output, model/tool failures, bounded retries, repeat/cache behavior, terminal deferral, source/trace preservation, nonverbatim citation rejection, free-rental filtering and exact arithmetic at supported numeric bounds.

## Remaining limitations and trade-offs

This is a focused core prototype. Extractive responses are verbose and less natural than free-form synthesis, but their factual text is directly auditable. Exact copying does not establish relevance, truth, current validity or full constraint compliance. Listing fragments can repeat one venue, omit antecedents or conflict across historical records. Free-admission/rental guards are narrow and conservative; other constraints remain model judgments.

Price parsing is intentionally limited. The main tool does not semantically choose age/season tariffs, infer currencies or normalize all Wikivoyage templates. It collects up to eight named source-cost candidates and can include venues beyond the final selections; source references and full raw metadata remain available. Unresolved or unlisted costs prevent a complete-trip affordability claim. User prices and exchange rates are caller assumptions. There is no current-price refresh, availability/booking verification, geographic routing, transport-time estimation, calendar feasibility solver or general itinerary optimization.

Analysis/planning can overclarify, overplan or select poor queries. Runtime bounds contain this behavior but do not make it efficient or correct. Request-local reuse avoids identical calls, not semantically equivalent queries. There is no automatic malformed-output repair loop, conversational memory, checkpoint persistence, streaming interface, concurrency guarantee or request-wide wall-clock deadline. HTTP timeouts bound SDK operations; graph limits bound steps. Model artifacts and source revisions are recorded for reproducibility, but model decisions and floating-point timings need not repeat exactly on another runtime.

Only English retrieval over Budapest was exercised. The MiniLM model is primarily intended for English-language retrieval; multilingual quality is untested. These sequential observations are not a labeled accuracy assessment or a final 50–200-request load test. Stop after Phase 4.
