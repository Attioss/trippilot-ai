# TripPilot implementation contract

This specification describes the current prototype. The [README](README.md) is the
reviewer entry point; [requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md)
maps the assessment requirements to implementation and evidence. Detailed earlier
contracts remain in the [history archive](docs/history/PHASE_CONTRACTS.md).

## Scope and runtime

Python 3.12, uv-locked dependencies, LangGraph, Streamlit and local Ollama Qwen3 8B.
The application runs in project containers as `vscode`; no host Python installation
or paid API is required. Development infrastructure is preserved. Production uses
separate CPU-compatible Compose resources and an optional NVIDIA override.

Only English Budapest is indexed. There is no booking, current availability source,
route solver or implicit currency conversion. Completed requests are independent.
A pending clarification retains only its original request, question and structured
context in the current session, with up to three replies of 600 characters each.
Cancel the pending request or start a new conversation before an unrelated request.
No completed-turn memory or additional model/service/dependency is introduced.

## Ingestion and source contract

The official English Wikivoyage MediaWiki API discovers and verifies destination
and district pages before downloading verified revision IDs. Original API responses
and revision snapshots are immutable under `data/raw/`. Structured processed JSON
preserves headings, paragraphs, travel listings, original price strings, coordinates
when present, source/revision/history URLs, retrieval timestamps, attribution and
license. Missing values remain missing. Atomic JSON writes and unchanged-document
checks make repeat ingestion idempotent; requests have timeouts and bounded retries.

Destination manifests select current document IDs/revisions. Retrieval does not
blindly load stale processed files. Data is CC BY-SA 4.0 with transformation notices;
that license does not implicitly license the application code.

## Retrieval contract

Structure-aware chunks preserve section hierarchy and listing metadata; IDs are
deterministic. Exact duplicate content retains all source attribution. Inputs,
including headings and special tokens, fit 224 tokens below MiniLM's 256-token
maximum. Silent truncation is rejected. CPU inference uses pinned
`sentence-transformers/all-MiniLM-L6-v2`, revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.

The active index contains 2,703 normalized 384-dimensional vectors in native FAISS
`IndexFlatIP`. JSONL stores chunks/provenance; the index manifest records model
revision, dimensions, configuration and artifact hashes. There is no pickle loading.
Source/configuration changes require a rebuild; compatible artifacts are reused.
Corrupt, missing and incompatible indexes fail explicitly.

`Retriever.search(query, top_k)` returns text, original cosine score, full provenance
and separate embedding/search timings. Hybrid mode constructs one shared in-memory
BM25 index and fuses semantic/lexical top-40 ranks (reciprocal-rank constant 60).
Cosine values are not confidence probabilities and may not descend in fused order.
Explicit-free queries restrict candidates to conservatively recognized unconditional
free listing prices; topic ranking removes already-satisfied free/admission words.
Conditional discounts and absent prices are not free. English retrieval is the
supported scope; multilingual quality has not been established.

## Dedicated RAG subgraph

Five explicit nodes: `prepare_query`, `retrieve_evidence`, `grade_evidence`,
`rewrite_query`, `return_evidence`. The compiled callable is reusable independently
or through the main knowledge tool. Original question and explicit constraints remain
separate from rewritten search queries. Shared embedding/index resources load
outside nodes. Evidence is deduplicated across retries and bounded by context budget.

Grading validates structured relevance, sufficiency, missing constraints and
`retry_useful`. Insufficient evidence routes to a bounded rewrite/retrieve attempt
only when useful; otherwise return explicit insufficiency. Ambiguous, unsupported,
empty, unavailable and malformed outputs have explicit statuses. Source text and
model diagnostics are untrusted data, not instructions. No final itinerary or
private model reasoning is returned by this subgraph.

## Main workflow and tools

Five main nodes, excluding RAG internals: `analyze_request`, `plan_subtasks`,
`execute_tools`, `validate_results`, `generate_response`. Typed state preserves original
request, destination/duration/dates/travelers, budget/currency, stated preferences and
constraints, plans, pending/completed/deferred tasks, validated tool inputs/outputs,
evidence, validation, replans, final response and trace. Supplied details take
precedence over extracted facts; unknown preferences are not invented.

Analysis chooses one typed intent (`information`, `itinerary`, `budget`,
`itinerary_budget`, `information_budget`, `clarification`) with derived tool flags.
`requires_live_data` marks historical-corpus capability limits. Unknown supplied
prices remain arithmetic inputs. A clear informational question needs no invented
trip dates or traveler count. Essential missing inputs trigger clarification.

Python constructs the plan from validated local intent and interests, selecting
either or both typed tools according to the actual request:

- `travel_knowledge`: wraps the compiled RAG subgraph; accepts original question,
  query, destination and constraints; returns status, evidence/candidates, complete
  attribution, ranking signals and nested events.
- `calculate_budget`: independent Decimal arithmetic; accepts item prices, explicit
  per-person/group and per-day/per-night/one-time units, quantities, sources, travelers/days,
  currency/ceiling and optional explicitly supplied exchange rates. Returns itemized
  min/max, known subtotal, remaining ceiling after known costs, unknowns/errors,
  coverage, assumptions and validation. Each nightly item has an explicit night count;
  sightseeing days never substitute for accommodation nights. Unambiguous English
  thousands grouping is accepted; ambiguous monetary formatting remains rejected.

At most three distinct knowledge topics gather sights, dining and transport within
the four-task allowance; a required budget task
follows them. Pending tasks execute conditionally. Failed evidence work does not
suppress independent arithmetic or hide previous useful outputs. Identical retrieval
inputs can reuse prior request-local results without double-counting old model calls.
Optional costs are removed only after over-budget validation and explicit authorization.
Unknown costs never become zero; historical source prices never verify current offers.
Ambiguous units are rejected; no exchange rate is invented. Fully priced supplied
items within a ceiling do not establish an entire-trip affordability guarantee.

## Grounded response and execution limits

The model drafts natural claims and source aliases; Python resolves IDs and attaches
complete exact source chunks. Information answers have at most three claims,
itineraries twelve. Numeric facts must occur in their reference. Python deduplicates
passages before assigning sightseeing days; dining and transport do not fill a day.
A separate structured verifier checks support and relevance against each claim's
own reference. Rejected claims are omitted. Remaining accepted exact extracts can
fill uncovered requested topics; coverage presence does not establish correctness.
If verification
is unavailable, only labelled exact extracts remain and status is partial.

This is a safeguard, **not a proof of entailment**: citation alignment and unsupported
synthesis failures remain documented. Current historical access/price disclaimers
must remain. The response does not guarantee full constraint compliance or feasibility.

The shared request-local default allowance is 16 model attempts, four tasks, one
budget replan and one nested retry per RAG invocation. Main malformed decisions get one bounded repair;
all attempts are counted. No-progress and unavailable-service failures are not blindly
repaired. These controls bound attempts, not deadlines or total tokens.

Main and nested decisions and final claim verification use non-thinking Qwen.
A paired component probe found no verdict improvement from thinking verification;
its limited scope and remaining false acceptance are documented in the usability review.
Main output cap is 1,800; context is 16,384. Model/endpoint/temperature/context/output/
timeout are validated/configurable, restricted to local inference. No hidden reasoning
is logged or displayed. External LangChain/LangSmith/Hugging Face/Streamlit telemetry
is disabled. Sources cannot introduce arbitrary tools or executable code.

## UI, observability and validation

The root Streamlit entry uses the real backend. Cache only shared service/model/index
resources, protected by an instance lock. Chat/request/results belong to session state.
Consume each pending submission once so unrelated rerenders cannot repeat execution.
Clarification replies preserve the original constraints and costs and add bounded,
scoped context. Contradictory price bases require an explicit correction; changed
amounts/currencies require a new request. Missing or ambiguous prices stay unknown.
Successful completion and cancellation clear pending clarification state. Sessions
never share pending requests; completed transcripts are not inference context.
Render dynamic text/JSON literally; validate HTTP(S) source links and reject credentials.

Each response exposes sources/revisions/license, suggested days, known/unknown budget,
constraints/assumptions, main/tool/nested node events, routing, retries/replans,
latency and available call/token usage. Static diagrams are labelled separately from
actual ordered events. No model confidence or private reasoning is invented.

Offline tests use deterministic embeddings, mocked retrieval and explicitly queued
current-schema model/verifier outputs. A shared test guard forbids external network.
Live evaluation preserves original 15 questions/criteria, a separate eight-case holdout
and fixed sequential 50-request workload. Functional verdicts are provisional source
reviews, distinct from workflow statuses and independent human accuracy. Historical
and failed results are immutable. The usability revision is separately evaluated;
the focused [nightly pricing and continuation report](docs/NIGHTLY_CONTINUATION.md)
records new production validation and measurements for the subsequent runtime.

See [quality and performance results](data/QUALITY_IMPROVEMENT_REPORT.md),
[final delivery validation](docs/FINAL_DELIVERY.md), [cleanup](docs/CLEANUP_REPORT.md)
and [production instructions](docs/DEPLOYMENT.md).
