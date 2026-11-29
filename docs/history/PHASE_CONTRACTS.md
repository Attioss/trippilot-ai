## Historical phase contracts

The earlier eight-call and extractive-response choices below are superseded above.
Phase 1 created a reproducible, attributable source corpus for Budapest without
retrieval, embeddings, agents or a user interface.

Phase 2 extends the corpus with local embeddings and retrieval. Phase 3 adds the dedicated evidence-only RAG subgraph. Phase 4 adds the main travel workflow, tools, bounded replanning and grounded responses. Phase 5 adds a Streamlit interface using this real backend. Phases 6–7 add predefined functional evaluation, a fixed sequential 50-request baseline, bounded-execution controls and comparative validation. Phase 8 adds separate production packaging, focused code review and owner delivery evidence. No additional product functionality is included.

## Source and discovery

Use the English Wikivoyage Action API at `https://en.wikivoyage.org/w/api.php`. Resolve the configured destination through `action=query` with redirects enabled. Enumerate non-redirect main-namespace subpages with the canonical destination prefix and API continuation. Include subpages explicitly classified by Wikivoyage as `Category:District articles`. The category name is configurable for other languages. These are Wikivoyage travel districts, which need not correspond one-to-one to administrative districts.

Verify existence, namespace, content model, page ID, revision ID, revision timestamp and canonical URL before fetching document content. Record accepted and excluded candidates and the API evidence in a discovery manifest. Fail on a missing destination or exhausted discovery bounds rather than silently create an incomplete corpus.

## Download and provenance

Fetch `action=query&prop=revisions` with `revids` set to the verified revision and `rvslots=main`, requesting source wikitext. Parse locally rather than using the Action API for rendered HTML. Archive original JSON response bytes after HTTP decompression under `data/raw/api/`, with request URL, retrieval timestamp and SHA-256 in adjacent metadata. Keep discovery and site-license responses too. Read license name and URL from `meta=siteinfo&siprop=rightsinfo`; do not hardcode a license version.

Each processed document records source and revision URLs, page and revision IDs, revision timestamp, retrieval timestamp, raw snapshot path and checksum, license, contributor attribution, history URL and a description of transformations. Attribution is to Wikivoyage contributors through the page history; individual author lists are not downloaded. Text licensing does not imply rights to external media; Phase 1 downloads no media.

## Structured document contract (schema version 1)

- A document contains `title`, `destination`, `language`, `provenance`, `sections`, `listings`, `statistics` and a `parser_version`.
- Sections preserve source order, heading level, heading path and text blocks (paragraphs, list items, definitions and table rows). The lead section has heading level zero. Anchor fields are null; MediaWiki URL anchors are not guessed.
- Listings retain their source section path, template type, all named and positional template fields, cleaned fields, original template wikitext and a `price` string when supplied. Prices are not converted or inferred. Paragraphs and listing descriptions may also contain prices.
- Local cleaning removes scripts, styles, maps, image captions, navigation and references. Text retains Unicode, punctuation and meaningful paragraph boundaries. Known currency, language and route templates retain their visible values; unknown templates retain their positional and selected prose parameters without executing template expansion.
- Listing and marker templates are extracted from wikitext independently of cleaned prose so coordinates, URLs, hours, last-edit dates and explicit pricing remain available. Listing counts include inline markers and are not unique-venue counts.

## Reliability and configuration

Configuration is TOML: destinations, language, district category, data directory, HTTP timeout, total request attempts, bounded exponential retry delay, request spacing, user agent, maximum discovery requests and maximum pages. CLI destination overrides permit additional destinations without code changes. Relative data paths resolve against the configuration file directory.

Retry network failures, HTTP 429/5xx and transient MediaWiki errors with bounded delays and `maxlag=5`; fail permanent HTTP/API errors immediately. Honor Retry-After, stopping if its delay exceeds the configured cap rather than retrying early. The same client defers subsequent network requests until that cooldown expires. Reject invalid settings before network access. Requests run sequentially with an identifying user agent, gzip and configurable spacing (five seconds by default, at least five seconds after slow responses). A request timeout bounds each HTTP operation; the run has no separate global deadline. Configure an operator contact in the user agent before regular automated use.

Idempotence is revision based. Every run refreshes discovery metadata. An unchanged page reuses its validated raw snapshot and leaves an identical processed document untouched. Missing/corrupted processed data is rebuilt from raw data; missing/corrupted raw snapshots are downloaded again. New revisions create new raw snapshots and replace the page's current processed JSON atomically. Retain historical raw snapshots. Discovery manifests identify the current corpus; old processed files are retained and are not automatically deleted when upstream pages disappear.

The CLI writes a run report with page counts, downloaded/reused snapshots, written/unchanged documents, section/block/listing/priced-listing counts and per-page failures. A partial run exits nonzero and preserves successful work for a rerun. Discovery failures exit nonzero before content ingestion.

## Validation and limitations

Use deterministic unit tests with HTTP mocks and small synthetic source fixtures for API retry/continuation/error behavior, discovery, cleaning, pricing, provenance, cache repair and idempotence. Execute a separate live Budapest ingestion, inspect its outputs, then rerun to verify idempotence. Run all tests, lint and type checks inside the app container.

Wikivoyage is community-maintained: prices, opening hours and transport details may be stale. Cleaning is deliberately conservative, not a full semantic interpretation of every MediaWiki template. Unfamiliar templates may lose presentation or generated text; original source remains in the raw snapshots. Phase 1 does not normalize currencies, deduplicate venues across pages, download linked external sources or implement automatic data retention. Run a single ingestion process per data directory.

## Phase 2 retrieval contract

### Corpus selection

Load current documents exclusively through `data/processed/manifests/` for the destinations in `retrieval.toml`. Verify each document's destination, title, page ID, revision ID, schema and provenance. Reject incomplete manifests, missing files, conflicting versions and paths outside the processed directory. Ignore unlisted stale files. Fingerprint document bytes and stable manifest identities, not ingestion report timestamps.

### Model and embedding interface

Use `sentence-transformers/all-MiniLM-L6-v2`, resolved and pinned to commit `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. The adapter provides a tokenizer counter, model descriptor and batched `encode` operation through a reusable protocol. It performs local CPU float32 inference with normalization, batch size 32, four CPU threads, seed zero and deterministic algorithms. uv selects CPU PyTorch from its explicit CPU wheel index. No CUDA runtime dependencies or paid APIs are required.

The model is primarily intended for English-language retrieval. Only English queries over Budapest have been exercised. No multilingual quality claim is made.

Download only required tokenizer/configuration files and safetensors weights. Model loading disables remote code and uses local files. The initial build can download the pinned public model; search/evaluation are offline. Record resolved revision, file hashes/sizes, parameter count, dimension, maximum sequence length, preprocessing, normalization and runtime package versions.

### Chunking

Prose chunks preserve heading paths and meaningful paragraphs within each section. Greedily pack adjacent blocks; split overlong content at sentences, then whitespace, then characters when necessary. Do not use sliding overlap. Include destination/title/section context in every input. All complete chunk inputs, including headings, listing names and tokenizer special tokens, must fit the configured 224-token budget, strictly below the model's 256-token maximum. Validate again before embedding; reject overlong queries instead of truncating them.

Create separate listing chunks. Embed descriptive fields (type/name/alternative names, source price, address, hours, content, directions and check-in/check-out), while preserving each entire original Phase 1 listing record in metadata, including raw price strings, coordinates and source wikitext. No current prices or coordinates are inferred. Remove prose blocks that exactly duplicate a listing's cleaned source template. Merge exact identical chunk texts with all origins retained. Keep distinct contexts and non-identical venue records. Deterministic chunk IDs hash text, kind and complete sorted source records.

### Index persistence and retrieval

Use normalized vectors in FAISS CPU `IndexFlatIP`. Persist native FAISS bytes and JSONL chunk metadata in fingerprint-named generation directories below `data/index/`. Write checksummed artifacts before atomically replacing the root JSON manifest. Never load pickle artifacts. Validate checksums, native type, dimensions, vector count, normalized finite vectors, metadata IDs and configuration before serving results. Retain historical generations; only the root manifest determines the active generation. One builder per index directory is supported.

The fingerprint contains source document identities/hashes, embedding descriptor, model/tokenizer hashes, runtime versions, chunking configuration/version and native index configuration. An unchanged valid index is reused without embeddings or file rewrites. Configuration/source changes rebuild the index. Search rejects missing/corrupt/incompatible indexes with a command to rebuild. Builds repair invalid artifacts. Byte-identical forced rebuilds are tested on the current container; different hardware/library versions can change floating-point results.

The retrieval interface accepts nonempty text and a positive `top_k`, capped to the number of available chunks. Return matched text, similarity score, chunk ID, token count, kind and complete source records: source/revision URLs and IDs, destination/title/section path, attribution/license and listing metadata. Record query embedding and native FAISS search time separately. This phase returns evidence only, with no generated answer, clarification workflow or travel budget calculation.

### CLI and validation

Add `build-index`, `search --query ... --top-k ...` and `evaluate` to the existing module CLI. Retrieval settings use `--rag-config`; `--offline` prohibits model download during builds and `--force` rebuilds explicitly. Search/evaluation always require the local cache.

Unit tests use synthetic documents and deterministic embedding/tokenizer adapters without internet or model downloads. They cover structure/token limits, provenance/listings, duplicate handling, persistence, normalization/ranking, stale-file exclusion, changed source/configuration detection, corruption repair and invalid inputs. Run the existing ingestion tests alongside retrieval tests, lint, formatting and type checking in Docker.

Live validation must build the complete current Budapest corpus, inspect at least ten representative searches, record actual scores/evidence, check deterministic rebuild and reuse, and measure warm embedding/search latency separately. Record model/index sizes and build timings. No accuracy figure is meaningful without labeled relevance judgments. The current measured corpus is 21 documents, 2,703 chunks and 384-dimensional vectors; complete observed results are in [data/RETRIEVAL_REPORT.md](../../data/RETRIEVAL_REPORT.md).

Observed Phase 2 validation: 370 prose chunks and 2,333 listing fragments; 2,109 duplicate listing prose blocks removed and 5 duplicate chunk candidates merged. The native index is 4,151,853 bytes; complete chunk JSONL is 9,788,469 bytes. Downloaded model/tokenizer files occupy 91,567,913 bytes. The final forced build took 29.30 seconds (27.05 seconds embedding), excluding 2.95 seconds model initialization. Reuse took 0.274 seconds without inference or rewrites. Twelve English queries with five measured repetitions each yielded median warm query embedding of 5.07 ms and FAISS search of 0.225 ms. Forced rebuild artifact checksums matched; all 2,193 listing records and all provenance fields were validated. All 108 tests, lint, formatting and type checks passed. These are operational measurements and evidence inspections, not a retrieval accuracy benchmark.

## Phase 3 dedicated RAG subgraph

Implement exactly five explicit `StateGraph` nodes: `prepare_query`, `retrieve_evidence`, `grade_evidence`, `rewrite_query` and `return_evidence`. The compiled graph is independently executable and exposed through `RAGSubgraph.invoke` and `.compiled`; it is not a main agent workflow. See the [architecture diagram in README](../../README.md#architecture).

### Typed contract and routing

Input: question, explicit destination (Budapest by default) and optional structured constraints. Keep the original question unchanged; current retrieval queries and their history are separate fields. Validate with Pydantic and represent graph input/state/output with TypedDict schemas. State includes deduplicated evidence pool, bounded candidates, selected relevant IDs, grades, statuses, retry/attempt/LLM counters, errors and ordered node traces.

Prepare routes invalid/unsupported/obvious missing-referent input directly to return, with no retrieval or model call. Other requests retrieve and grade. A sufficient grade, requested clarification, terminal error or exhausted retry budget routes to return. Otherwise rewrite the query and retrieve again. Rewrites append original structured constraints and destination and must be new, valid queries below the embedding model limit. Default maximum retries is one: at most two retrieval attempts and three decision-model calls. Configuration allows zero through three retries; a graph recursion bound is an additional safeguard.

Output: accepted evidence, unverified bounded candidates, explicit status, concise deterministic retrieval summary, full attribution/listing metadata, query history, counters, raw/effective grades, errors, end-to-end duration and per-node traces. Statuses include sufficient, insufficient evidence, clarification, unsupported destination, invalid input, model unavailable, malformed model output and retrieval failure. Traces record order, node name, duration, route, retry count, query, retrieved IDs, context size and public model timing/token metrics. Never request or expose hidden model reasoning.

### Reuse, context and local decisions

Reuse the unchanged Phase 2 corpus/index and pinned CPU embedder. Construct them once in a service factory, then inject reusable retrieval and LLM interfaces into graph nodes. No graph node loads models/indexes. No ingestion refresh, reindexing, external database or additional service is introduced.

Deduplicate accumulated candidates by deterministic chunk ID across attempts. Rank for a bounded context using current/relevant candidates before other accumulated candidates. Select at most six whole chunks whose compact JSON projection fits 4,800 UTF-8 bytes. This evidence budget applies to model input; returned complete source metadata is never truncated. A separate conservative full-prompt byte check reserves schema, chat-template and output space within the configured LLM context. Current/previous candidate ordering can exclude useful lower-scored passages; there is no diversity/reranking algorithm.

Use a reusable LangChain `ChatOllama` adapter with configurable local model/endpoint, temperature, context, output limit and HTTP timeout. Defaults: qwen3:8b, http://ollama:11434, temperature zero, 8,192 context tokens, 384 output tokens, 60-second request timeout and thinking disabled. Native JSON-schema output is validated strictly with Pydantic. No automatic parser-repair LLM calls are made. Disable external tracing and do not store raw model message/thinking content. Use public structured decisions and whitelisted timing/token metadata only.

Treat evidence as untrusted quoted data under a separate system instruction. Version the grading/rewrite prompts. Grade relevance separately from sufficiency, always against the original question and original constraints. Do not pass vector scores to the grader or interpret them as confidence. Validate selected IDs and reject contradictory grade fields. A conservative free-admission guard rejects missing prices and conditional discounts as proof of unconditional free entry; preserve the raw grade and effective decision for inspection. General constraint compliance and ambiguity detection remain model judgments rather than guarantees.

### Validation and actual observations

Unit tests mock retrieval/LLM dependencies and block network connections. They cover successful paths, transitions, retry exhaustion, empty retrieval, rewriting, malformed/contradictory grades, invalid IDs, local model failures, strict context bounds, original constraints, source preservation and unnecessary-call avoidance. Run the existing ingestion/retrieval suites alongside the new tests and all standard checks inside Docker.

Final live validation used eight requests, six reaching local Qwen3: five sufficient judgments, one insufficient result after retry exhaustion, one clarification and one unsupported destination. There were ten LLM calls, eight retrieval attempts and two rewrites. The preflight exits used no LLM calls. Model-backed request latency was 1.92–5.72 seconds, median 2.60 seconds, excluding 6.67 seconds service initialization. Per-node median milliseconds: prepare 0.182; retrieval 10.85; grading 2,055.51; rewriting 305.54; return 0.003. The existing index stayed at 2,703 chunks; metadata/context/retry audit checks passed. Three raw grades were overridden by the free-admission guard. The broad evening question was overaccepted, and free-viewpoint rewriting remained insufficient. All 157 tests, lint, formatting, type checking and locked synchronization passed. These are small sequential validation observations, not accuracy or load-test results.

Full Phase 3 evidence, node traces, model observations and limitations are recorded in [data/AGENTIC_RAG_REPORT.md](../../data/AGENTIC_RAG_REPORT.md). The independently executable subgraph remains available; Phase 4 integrates its public interface as described below.

## Phase 4 main workflow contract

### Main graph and state

Implement exactly five explicit main `StateGraph` nodes: `analyze_request`, `plan_subtasks`, `execute_tools`, `validate_results`, `generate_response`. Internal RAG nodes are separate and do not count toward these five. The combined Mermaid diagram is in [README](../../README.md#architecture).

Use typed graph state/output and strict Pydantic input/model decisions. Preserve the original question and full structured request, destination, dates or days, travelers, budget/currency, preferences/constraints, cost items, plan history, pending/completed subtasks, tool inputs/outputs, evidence/provenance, validations, replan count, response and execution trace. User-provided structured fields take precedence. Missing preferences remain absent. Extracted facts/prices must be anchored in user text; explicit price units and complete numeric ranges are checked. Essential missing fields request clarification. An implicit Budapest default is disclosed. Unsupported explicit destinations and obvious missing-referent questions skip tool/model calls.

Validated analysis determines whether knowledge, arithmetic or both are needed. The structured planner selects corresponding tools and useful subtasks, with unique IDs and dependencies on preceding tasks. Budget-only requests have one aggregate calculation and cannot call retrieval. Mixed plans calculate after knowledge dependencies. Reject unknown tools, bad arguments, invented cost IDs, omitted mandatory costs, duplicate IDs and cyclic/forward dependencies before execution. Run one pending task per `execute_tools` visit; continue conditionally until done or a terminal result defers the remainder.

Validation distinguishes evidence insufficiency, pricing incompleteness, budget violations, argument errors and unavailable/malformed models. Replan only actionable failures, with default one replan, maximum configurable two; task count defaults to four, configurable 1–6. Repeated tool-input plans stop. A graph recursion bound provides an additional termination condition. Missing prices alone do not justify an identical retry. An over-budget reduction requires explicit `allow_drop_optional=true` and can remove only user-marked optional costs after actual arithmetic. Preserve the original request/constraints across all attempts. Exhausted or unresolvable checks produce partial answers with limitations.

### Tool and monetary contracts

`TravelKnowledgeTool` wraps the existing compiled RAG subgraph through its public `invoke`, using the existing validated `Request`/`RAGOutput` schemas. Keep full evidence IDs, vector scores, original listing fields/raw prices/coordinates, URLs/revisions/licenses and nested traces. Accumulate evidence by chunk ID. Within one request, reuse identical prior successful/insufficient knowledge inputs; preserve the original nested result and cache origin, but record zero new model calls. Do not interpret similarities as factual confidence.

`BudgetTool` accepts `BudgetInput` and returns `BudgetOutput` independently of the LLM. Cost items have ID, label, exact supplied price text, optional currency, explicit unit, positive integer quantity, optionality, origin, source references and assumptions. Units distinguish per-person/group and per-day/one-time costs. Use nonnegative finite decimal-string amounts, `Decimal` arithmetic and sufficient local precision for bounded values. Reject ambiguous known-price units; preserve unknown amounts with null totals. Accept narrow single prices, simple ranges and unconditional free admission, keeping unsupported alternatives/discounts/separators unresolved.

Propagate ranges through traveler/day/quantity multipliers. Do not convert currencies without an explicit positive direct rate with a reference. Output itemized rows, known subtotal minimum/maximum, unknown IDs/reasons, budget ceiling, currency, coverage, errors, assumptions and exchange-rate provenance. Status distinguishes `within_budget`, `over_budget`, `range_overlaps_budget`, `partially_priced`, `historical_estimate`, `priced_no_budget` and `invalid`. Known lower bounds can exceed a ceiling despite additional unknown costs. Confirmed arithmetic coverage applies only to fully priced enumerated user assumptions; it is not a guarantee about an entire trip. Historical prices never establish verified current affordability.

The main adapter conservatively collects up to eight distinct named listing candidates as unresolved source costs without choosing price categories, inferring currencies or pricing units. Original cleaned price text and evidence references are recorded; original raw fields and complete provenance remain unchanged in evidence. Source costs can include candidates not selected in the final day suggestions. This favors explicit partial pricing over an apparently complete but unjustified itinerary budget. The standalone calculator supports explicitly supplied historical prices with a declared unit/currency.

### Grounded output, reuse and privacy

Use Qwen3:8b through the existing local adapter, thinking disabled. Main defaults: context 16,384, output 1,200, timeout 90 seconds, temperature zero; response evidence context 6,500 UTF-8 bytes. Align the nested adapter's context/model/endpoint settings while retaining its retry/evidence/output limits. The full prompt/schema/output bound fails closed. Construct the offline CPU embedder, unchanged FAISS index, compiled subgraph and clients once in `load_travel_agent`; nodes never load them. No new dependencies, service, database, ingestion refresh or index build is required.

The generated factual surface is intentionally extractive: Qwen selects exact quotes, evidence IDs and optional bounded day assignments. Validate membership, verbatim quote text and day bounds before Python renders source names/revision links. No free-form factual paraphrases, invented prices/hours/routes/travel times or feasibility claims are accepted. Remove rental excerpts not explicitly established as free from free-admission responses, recording the override. Return deterministic budget text and useful partial evidence with clear limitations. Traceable quotes can still be stale, irrelevant or misleading; source attribution does not establish truth or sufficient constraint coverage.

Expose `TravelAgent.invoke(AgentRequest | dict) -> AgentOutput`, `.compiled`, and an `agent` CLI with single question or explicit sequential request-file execution. This callable is ready for a future UI/evaluator without implementing either. Disable external tracing/telemetry, callbacks and remote inference. Store only public decisions, prompt version/hash, model token/timing metrics, main/nested node order/routes, actual tool/model-call counts, cache origins, per-node/tool latency and end-to-end latency. Do not request or log hidden reasoning. HTTP request timeouts and graph step bounds are not a separate wall-clock deadline.

### Actual Phase 4 validation

All 248 tests pass, including 91 new deterministic budget/main-workflow regressions. Network access is blocked in the new workflow tests; mock retrieval/LLM clients exercise selection, both tools, genuine budget-triggered replanning, clarification/unsupported cases, invalid arguments, missing prices, ambiguous units, malformed decisions, failures/exhaustion, source/trace preservation, exact arithmetic and retrieval reuse. Ruff lint/format, mypy across 39 source modules and `uv sync --locked` pass inside Docker as `vscode`.

The final eight real requests made 33 LLM calls, with two preflight exits making none. Informational retrieval used four calls; pure arithmetic two; the mixed two-topic itinerary five; successful budget-triggered replanning three. Known itinerary costs totaled 140 EUR with unresolved admissions. The budget replan first computed 200 EUR against 150 EUR, then removed authorized optional spa and recalculated 140 EUR. Free-viewpoint retrieval failed despite bounded replanning; a generic clarification was returned after 15 calls. One repeated query was reused without three additional nested calls. A rental excerpt was rejected from the free-island response.

Model-backed latency: median 8.946 seconds, range 3.061–25.896 seconds, excluding 5.437 seconds initialization. These are sequential validation observations, not accuracy/concurrency/load results. Exact artifacts and limitations are in [data/AGENT_REPORT.md](../../data/AGENT_REPORT.md). Phase 5 below adds presentation to this unchanged core.

## Phase 5 Streamlit interface contract

### Entry point and deployment

Provide [streamlit_app.py](../../streamlit_app.py) at the repository root and keep presentation/session/resource logic under [src/trip_pilot/ui/](../../src/trip_pilot/ui), separate from business logic. Add Streamlit through `docker compose exec -T -u vscode app uv add streamlit`. Use the existing containers without an API layer, new service, model change, Docker change or index rebuild.

Exact launch command from the repository root:

```powershell
docker compose exec -T -u vscode app uv run streamlit run streamlit_app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

Use existing VS Code forwarding for port 8501, already listed in the devcontainer configuration. Do not publish another Docker port or recreate containers silently. Health is `http://127.0.0.1:8501/_stcore/health` inside the container. A stale browser connection after a process restart may require reopening the forwarded URL. Backend dependencies initialize lazily; the chat shell should remain available to explain missing/incompatible assets or local-model errors.

### Interaction and result rendering

Use a modern dark travel-assistant design, conversational transcript, six clickable input examples, informative loading state, optional trip details and clearing. Never load prerecorded results or mocked outputs into the production UI. Examples are user questions; monetary examples explicitly label their supplied prices as assumptions. Do not invent absent preferences, travelers, dates, currency or prices.

Requests remain independent. Clearly disclose that history is displayed but not passed to the agent as follow-up context. Session state stores request/result pairs with unique submission IDs and processing status. Consume a pending submission before invoking resources/backend so ordinary rerenders cannot replay it. Clearing removes only that session's history/pending work, retaining sidebar settings and shared resources. Do not automatically retry a consumed interrupted/failed submission; a new explicit submission is required. Session history is ephemeral, not durable conversation memory.

Render the actual `AgentOutput` through Answer/Itinerary/Budget/Sources views and an execution expander. Show final text, returned day assignments, itemized prices, minimum/maximum known costs, unknowns, coverage, budget status, constraints and assumptions. All-unknown pricing must display Not priced, not zero; explicitly priced free items can display zero. Incomplete/historical budgets cannot be labelled definitively within budget. Keep revision-specific source links, attribution/licenses and pricing/availability limitations visible; no route/date feasibility claim is inferred from a day assignment.

Render all dynamic body/source text with native `st.text`; style it with application-owned CSS. This prevents execution of HTML/scripts, Markdown images and malformed automatic source links. Use validated HTTP(S) source buttons for clickable URLs; reject embedded credentials and secret-like query parameters. JSON diagnostics remain data. Only repository-owned static hero/style content uses HTML. Omit hidden-reasoning/credential fields, raw exception details and unnecessary local paths from diagnostics. Do not expose environment snapshots or credentials.

### Caching and observability

Initialize `load_travel_agent` through `st.cache_resource` once per process and serialize shared access with a process-local lock. Cache only service/model/index resources; request data and results belong to each session and are copied at the boundary. No graph node or ordinary rerender should reload embeddings/indexes or execute another request. Resource configuration/index changes require a Streamlit process restart. Shared-lock queueing is supported for this prototype; it is not a multi-process throughput guarantee.

The execution expander displays a static five-node main graph, explicitly labelled as reference, separately from actual recorded main node order/routes/durations. Show plan history, completed/pending subtasks, selected tools and validated inputs/results, nested RAG queries/grades/traces, evidence/chunk IDs/cosine scores, retry/replan counters, public decisions and available LLM call/token metrics. Reused traces are labelled as prior invocations and excluded from new token/retry totals. Do not display private chain-of-thought, fabricate current node progress or claim cosine scores are confidence.

Report request-processing latency including initialization/lock wait and the backend's own total separately; browser/network rendering is excluded. Loading text explains initial resource loading, serialization and delayed availability of real traces without pretending a particular tool is currently running. Disable Streamlit usage statistics and existing cloud telemetry/tracing. Keep default CORS/XSRF behavior and Docker security intact. The session/resource/request architecture diagram is in [README](../../README.md#architecture-and-contracts).

### Validation and observed limits

All **298 tests pass**, including 50 new focused pure/AppTest tests with mocked backend dependencies and no unit-test model/network access. Coverage includes complete, partial, clarification, unsupported and error responses; original/unknown/free pricing; safe rendering; caching; transcript isolation; clearing; and no duplicate execution on rerender. Ruff lint, formatting of 61 Python files, mypy across 48 source files including the entry point, and locked synchronization all pass inside Docker as `vscode`.

The real Streamlit server returned HTTP 200 `ok` and was exercised through the real integrated browser. Actual budget arithmetic displayed 180–210 EUR against 300 EUR with two LLM calls. Actual museum retrieval displayed two revision-linked citations and four LLM calls. Final browser checks verified native text, valid source/license/revision URLs, the static/actual execution distinction and no page-level horizontal overflow at three viewport sizes. A browser-observed malformed-auto-link bug was corrected with native text rendering and regression-tested. A data-grid worker warning caused main-thread fallback; this was not a backend error.

A separate real-backend AppTest smoke verified one resource initialization and two invocations across submissions, reruns/sidebar changes and clearing. Its clarification had zero LLM calls and 0.0035 seconds backend time, but 8.087 seconds first-use processing; museum retrieval had four calls, two citations and 7.394 seconds backend / 7.446 seconds processing. The final browser museum request displayed 13.205 seconds processing / 7.414 seconds backend. These are UI smoke observations, not final functional evaluation, accuracy certification or load results. Full artifacts, launch details and remaining limitations are in [data/UI_REPORT.md](../../data/UI_REPORT.md). That report records the Phase 5 checkpoint; subsequent assessment follows.

## Phases 6–7 assessment and bounded execution contract

### Fixed inputs and honest evaluation

Define exactly 15 representative requests and explicit tool, routing, arithmetic, evidence and semantic criteria before inference. Freeze their order, structured input and a 50-request sequence in [data/evaluation/cases.json](../../data/evaluation/cases.json); preserve its hash in each run. Include new factual/history/museum/transport/dining questions, itineraries, budget-only and mixed tools, authorized budget replanning, free admission, insufficient evidence, ambiguity and unsupported destinations. Do not modify criteria after inspecting answers.

Assertions check exact source text/full provenance against the unchanged active index, verbatim citations, original requests, ordered main/nested traces, actual/cached call accounting, Decimal recomputation, expected tool selections/totals/statuses, null unknowns, day coverage and budget-triggered replanning. Keep semantic relevance, source truth and completeness separate. Save explicit reviewed pass/partial/fail explanations and evidence; never equate workflow completion or model self-grading with correctness. The predefined policy requires independent human review for certified acceptance. Coding-assistant inspections are provisional, with `certified_acceptance=false`; no human review or current-source refresh was performed.

### Measurement and persistence

The opt-in [assessment runner](../../src/trip_pilot/assessment/runner.py) loads one complete real service, excludes factory initialization and one warmup, executes 15 functional requests, then the fixed 50-request **sequential** workload. This is not concurrent-user testing. Resource sampling uses local process/cgroup observations and Ollama residency only; no cloud telemetry. Preserve all outputs/errors/traces immediately in JSONL. Do not silently retry or substitute successes. Refuse existing output directories. Persist exact workload/configuration, model digest, source/lock/index hashes, runtime versions, initialization, warmup, node/tool durations, calls/tokens, retries/replans, resource observations and summary metrics. Keep original, failed-trial and final artifacts separate.

Latency surrounds the service invocation; throughput uses total benchmark-loop time including small audit/serialization overhead. Report mean/median/nearest-rank p95/maximum, status-specific error/partial/completion rates and available token coverage. Exclude reused nested traces from new call/token/timing totals. Missing token metrics remain unavailable. Raw-result audits must reproduce summaries and verify integrity without inference. Review notes are artifact-hash-bound, preventing labels from transferring silently to different answers.

### Request-wide allowance and no-progress policy

The public `TravelAgent.invoke` sets up a request-local `ContextVar` allowance shared by main and nested RAG decisions. [travel_agent.toml](../../travel_agent.toml) selects `max_llm_calls=8`; one call is reserved for final selection. Claim before invoking; count actual attempts (including failed responses), not blocked decisions or cached retrieval. Return allowance usage and blocked purposes. Optional limit is `None` when omitted, otherwise integer 3–64. Existing step/retry/replan/HTTP bounds remain. The internal compiled main graph requires this public wrapper for allowance setup; it is not a wall-clock deadline.

`early_termination=true` is independently configurable and propagated to nested RAG. After a rewrite, an unchanged set of presented candidate IDs stops repeated grading. Main knowledge work without new accepted evidence or candidate IDs defers later knowledge tasks while retaining them in structured output. Independent deterministic budget tasks remain executable; an authorized over-budget correction may still replan. Preserve useful previously accepted bounded evidence and all attribution, unknown costs and explicit unresolved constraints. No semantic-equivalence or source-confidence claim is derived from IDs/similarity.

Behavioral fixes are separately identified: individually reject altered/out-of-scope excerpts while retaining exact companions; strictly restore short grading aliases to complete chunk IDs; retain available metrics on malformed-output failures; require a typed, actually missing essential input before pausing analysis; treat unmet source coverage as insufficiency; preserve earlier evidence after late failures; use versioned prompts discouraging unrequested subtasks and invented costs. Do not change model/token limits, embedding model, corpus, index, calculator semantics, UI or Docker infrastructure to improve a benchmark.

### Measured results and limits

Original baseline artifacts were completed by the user during an approval-service outage, audited and preserved without rerunning. The first trial was unsuccessful overall and is retained. The corrected comparison uses the identical workload/model/runtime/index: mean **6.415 → 8.006 s (+24.80%)**, median **3.881 → 6.950 s (+79.09%)**, p95 **32.326 → 18.004 s (−44.30%)**, maximum **41.919 → 18.789 s (−55.18%)**, throughput **0.155846 → 0.124872 requests/s (−19.87%)**, calls **168 → 224 (+33.33%)**. Input/output tokens rose **200,538/29,443 → 280,926/33,920**. Error rate fell **12% → 6%**; partial/completed status rates changed **16%/34% → 50%/32%**. These are workflow rates, not accuracy.

The provisional 15-case review changed **7 pass / 4 partial / 4 fail → 8 / 6 / 1**; deterministic criteria all passed in **9/15 → 14/15** cases. Mixed retrieval/calculation and authorized 200→140 EUR replanning were observed. The unknown-activity calculation regressed and still fails plan validation; relevance, generic itinerary detail and insufficient-evidence paths remain weak. The final cap held at eight calls, with 14 benchmark requests recording blocked decisions, seven main early stops and zero nested same-context stops. No isolated live benefit is attributed to early stopping; overall mean/throughput worsened despite shorter tails and fewer errors. Combined behavioral changes confound per-optimization attribution.

Final checks: **338 tests passed**, including all 298 earlier tests and 40 focused offline tests; Ruff lint/format passed for 72 files; mypy passed for 57 source files; locked sync resolved 111 / checked 108 packages. Model/index/lock hashes remain unchanged. Reports: [functional evaluation](../../data/FUNCTIONAL_EVALUATION_REPORT.md), [performance](../../data/PERFORMANCE_REPORT.md), [comparison JSON](../../data/evaluation/comparison.json), [explicit reviews](../../data/evaluation/functional_reviews.json) and [check record](../../data/evaluation/checks.json). Launch/reproduction commands and the allowance diagram are in [README](../../README.md#measured-evaluation-and-performance).

Only English Budapest, sequential reused-service operation and this small inspected set are validated. No independent accuracy ground truth, current price/booking verification, statistical confidence, concurrency capacity, SLA or general performance improvement is established. Restart Streamlit to refresh its cached backend after configuration changes. No new UI validation or infrastructure was added. Stop after Phase 7.

## Phase 8 production packaging and assessment delivery

The Phase 7 stop above is the historical phase boundary. Phase 8 authorizes separate
production packaging and owner-review preparation, with no additional agent features
or changes to the measured prompts, graphs, model, corpus, index, UI or criteria.
The original development Compose/devcontainer files remain unchanged.

### Production contract

The root [Dockerfile](../../Dockerfile) builds from digest-pinned Python 3.12.11 slim Bookworm
and uv 0.12.5. Install CPU-only dependencies with `uv sync --locked --no-dev`; runtime
uses `uv run --no-sync` and user `vscode` (UID 1000). The image contains declared
source/configuration/static UI and the attributed corpus/active index seed, excluding
host virtual environments, credentials, model caches, tests and evaluation history.
Source remains editable within the immutable image layout to preserve existing
repository-relative UI resources; no development bind mount is required.

[Production Compose](../../compose.production.yml) defaults to CPU-compatible Ollama and
separate project-scoped data, embedding-cache and model volumes. An optional
[NVIDIA override](../../compose.gpu.yml) adds GPU access only to Ollama. Expose Streamlit
on localhost port 8501 (configurable host port); do not publish the Ollama port.
The pinned Ollama image runs version 0.40.18. Initialization downloads missing
`qwen3:8b`, verifies the assessed digest, downloads pinned MiniLM safetensors/tokenizer
files, and validates manifest-selected corpus plus checksummed index configuration.
Mismatch, absent corpus/index/cache or download failure must produce an actionable
nonzero initialization result. Existing data/model artifacts are never silently
replaced. A successful initializer gates app startup. The app preflights offline
retrieval and model availability before starting Streamlit; periodic probes check
HTTP health and model identity without generation or resource reloading.

New [deployment module](../../src/trip_pilot/deployment.py) is separate from business logic.
Six offline tests validate non-destructive seeding, partial-volume/missing-seed
failures, model reuse/digest mismatch, model pull and explicit download failures.
The upstream Ollama user policy is unchanged; the application itself is non-root.
Runtime pinning does not promise a security-certified or permanently byte-identical
OS layer: apt runtime libraries come from the live Bookworm repository.

### Reproducibility and delivery evidence

Include original API snapshots, processed documents/manifests, active measured
FAISS/JSONL generation, all phase reports, frozen criteria and baseline/unsuccessful
trial/final raw results in Git. Ignore weights/caches/venvs, local staging and obsolete
duplicate index generations. Seed a fresh production data volume only; do not
overwrite development data. Refresh/reindex commands are explicit owner operations
and produce a new corpus, not historical assessment reproduction.

[Deployment instructions](../DEPLOYMENT.md) document start/model initialization,
regeneration, chat, GPU/CPU paths, health/recovery, resource allowances and artifact
policy. [Third-party notices](../../THIRD_PARTY_NOTICES.md) and [data licensing](../../data/LICENSE.md)
retain Wikivoyage contributor links, CC BY-SA 4.0 terms and adaptation notices. The
owner must separately choose a code distribution license before public publication.

The [requirements table](../REQUIREMENTS_TRACEABILITY.md) maps all requirements
available in the conversation; no separate original rubric attachment was found.
The [15-case review packet](../FUNCTIONAL_REVIEW.md) and its JSON export contain
unchanged criteria, exact saved final answers, evidence and provisional verdicts.
Independent owner review is still required. The known f15 planning regression and
all earlier unsuccessful benchmark results remain visible.

### Final validation scope

Build and start from a clean staging context under a distinct Compose project,
using new named volumes and localhost 18501. Verify model download/digest, embedding
download, native-index compatibility, non-root identity, CPU-only packages, absence
of host environments, actual health and live UI/backend behavior. GPU and CPU
observations must remain separate; no browser-level or production benchmark claim
may substitute for an unperformed check. Record actual results in the
[delivery report](../../data/DELIVERY_REPORT.md) and [machine-readable evidence](../../data/delivery).

The focused [code review](../CODE_REVIEW.md) classifies delivery blockers and
existing limitations. No broad refactoring or inference tuning is included. All
344 offline tests passed in 8.26 seconds at the initial Phase 8 check, followed by
Ruff lint/format, mypy (58 source files) and locked sync. Final check details are in
the delivery report. Raw assessment audits verify all 66 records in each of the
three retained runs. Historical measured results remain tied to the earlier runtime;
production startup smoke results do not replace them. No commits, pushes or remote
repository creation are performed in this phase.

Additional fresh production-app test validation: a disposable CPU-compatible app
container, read-only checkout and separate `/home/vscode/check-venv` installed locked
development dependencies and passed all 344 tests in 10.03 seconds. This provides a
test route for evaluators without the NVIDIA development Compose configuration.
Git attributes preserve exact checksummed data/evidence bytes across Windows/Linux.
