# TripPilot AI

A local Budapest travel assistant built with **Python, LangGraph and Streamlit**. It combines attributed Wikivoyage evidence, suggested itineraries and deterministic budget calculations, with visible sources and execution traces.

## Problem and approach

Travelers need to connect attractions, food, transport and costs into a useful plan. Agentic RAG lets the application choose research, arithmetic or both, decompose mixed requests, ask for essential missing details and revise an over-budget estimate when authorized. Retrieval supplies evidence; the model interprets requests and drafts answers; a separate calculator handles money.

The prototype covers English-language Budapest: **21 documents, 2,703 chunks and two tools**. It provides planning assistance rather than bookings or verified live availability.

<a id="phase-5-trippilot-ai-chatbot"></a>

## Installation and execution

Run from a checkout with Docker Linux containers and Compose v2.30+. Initial setup needs internet access for public images and pinned model downloads; inference uses no paid API or host Python.

```powershell
git clone https://github.com/Attioss/trippilot-ai.git
cd trippilot-ai
docker compose -f compose.production.yml build app
docker compose -f compose.production.yml up -d --wait --wait-timeout 3600
docker compose -f compose.production.yml exec -T -u vscode app uv run --no-sync python -m trip_pilot.deployment health
```

Open **http://localhost:8501**. Initialization seeds the bundled corpus/index, downloads missing pinned models and checks compatibility. The base deployment uses CPU inference. On an NVIDIA-capable Docker host, replace the startup command with:

```powershell
docker compose -f compose.production.yml -f compose.gpu.yml up -d --wait --wait-timeout 3600
```

Use the same Compose files for subsequent lifecycle commands. Streamlit binds to localhost; volumes retain data and models. The [deployment guide](docs/DEPLOYMENT.md) covers hardware, logs and recovery. The latest runtime passed rebuilt production GPU validation. Earlier CPU validation is preserved separately; CPU latency was not remeasured for this revision.

<a id="architecture"></a>
<a id="phase-3-dedicated-agentic-rag-subgraph"></a>
<a id="phase-4-main-travel-agent"></a>

## Architecture and contracts

```mermaid
flowchart TD
    UI[Streamlit session] --> A[analyze_request]
    A -->|valid| P[plan_subtasks]
    A -->|clarify or stop| G[generate_response]
    P --> E[execute_tools]
    E -->|pending tasks| E
    E --> V[validate_results]
    V -->|authorized budget replan| P
    V -->|complete or partial| G
    E --> K[travel_knowledge tool]
    E --> B[calculate_budget tool]
    K --> Q
    subgraph RAG[Separate callable RAG subgraph]
        Q[prepare_query] --> R[retrieve_evidence]
        R --> D[grade_evidence]
        D -->|useful retry| W[rewrite_query]
        W --> R
        D -->|return| F[return_evidence]
    end
    R --> I[CPU MiniLM + FAISS and BM25]
    A & D & W & G --> L[Qwen3 8B via Ollama]
```

The main graph has **five explicit nodes**, excluding the five RAG nodes. Analysis uses validated local structured output to select an intent and tools. Planning constructs typed topic tasks and dependencies in Python. Execution runs the selected tools; validation checks results and can trigger an authorized optional-cost replan; response generation drafts and verifies claims against their individual references. The RAG subgraph independently retrieves, grades and, when useful, rewrites a query before returning attributed evidence.

State preserves the original request, trip details, constraints, tasks, results, evidence and traces. Request-local limits bound model attempts, tasks, repairs and replanning while retaining useful partial results.

| Tool | Responsibility |
| --- | --- |
| `travel_knowledge` | Calls the RAG subgraph and returns passages, source revisions, attribution and retrieval traces. |
| `calculate_budget` | Uses Decimal arithmetic for itemized ranges, known subtotals, unresolved costs and remaining budget. |

Streamlit shows answers, days, budgets, excerpts and actual execution events. Shared resources are cached; session-local requests/results are not replayed on rerenders. See the [implementation contract](PROJECT_SPEC.md).

### Technology choices

- **Python 3.12 and LangGraph:** typed tool contracts and explicit state/routing make autonomous decisions inspectable and testable.
- **Qwen3 8B, Q4_K_M, through Ollama:** local structured decisions and generation within the assessed RTX 3080 10 GB hardware. The roughly four-bit quantization reduces weight memory, with a quality trade-off; recorded model residency is about 7.41 GB VRAM at the configured context. Ollama supports the same pinned model on CPU and GPU.
- **MiniLM:** pinned `all-MiniLM-L6-v2` produces 384-dimensional embeddings on CPU, leaving GPU capacity for generation. The supported retrieval language is English.
- **FAISS and BM25:** exact vector search suits this small corpus without an external database; BM25 adds lexical matching for names and terms through reciprocal-rank fusion.

The [deployment pins](docs/DEPLOYMENT.md#what-is-pinned-and-persisted) identify exact model and dependency versions.

## Data and budget handling

Text comes from the official English Wikivoyage MediaWiki API. Ingestion verifies pages and pins revisions, retaining immutable raw snapshots. Processing preserves headings, listings and original price strings; structure-aware chunks carry exact excerpts, source/revision/history URLs and license metadata. Manifests select the active corpus and index. See the [ingestion](data/INGESTION_REPORT.md) and [retrieval](data/RETRIEVAL_REPORT.md) reports.

Missing or dated prices cannot support a complete current budget. The calculator uses explicit prices and units, preserves unknown costs, propagates ranges and avoids implicit exchange rates. A known subtotal covers only enumerated items. Historical prices and user assumptions are labelled; neither is presented as a verified current offer.

**Nightly accommodation pricing is implemented:** accommodation nights are explicit and separate from sightseeing days. The production regression request calculates **153,000 HUF** across hotel, food, transport, taxi and tickets, leaving **27,000 HUF** from the supplied 180,000 HUF ceiling.

**Bounded clarification continuation is implemented:** a pending question retains its original request/context in the session. Replies such as “for 2 person/night” continue it, with up to three replies of 600 characters. Completion or cancellation clears pending state. Cancel before an unrelated request; completed turns are not conversational memory.

<a id="measured-evaluation-and-performance"></a>

## Evaluation and limitations

Results below belong to the frozen **[nightly_continuation_final runtime](data/evaluation/nightly_continuation_final/)**.

| Validation | Recorded result |
| --- | --- |
| Offline regression and quality checks | **421 tests pass**; Ruff, formatting and mypy pass |
| Original 15 functional cases | **10 pass, 5 partial, 0 fail** |
| Eight existing holdout cases | **5 pass, 1 partial, 2 fail** |

The [questions, criteria and answers](docs/NIGHTLY_FINAL_ANSWERS.md) separate answer review from workflow status. Reviews are not independently verified accuracy or human certification; holdout questions had already appeared in diagnostics.

Remaining weaknesses include bridge-history wording, citation alignment, free/paid access at Fisherman's Bastion and peripheral itinerary choices. The holdout confuses tram/metro evidence and gives an unhelpful availability response. Grounding checks miss some errors; opening suitability and route feasibility remain unverified.

The [production validation report](docs/NIGHTLY_CONTINUATION.md) records correct nightly arithmetic and clarification recovery with sourced travel suggestions. Initial exact-request latency was **38.552 s** including first-use resources; warm continuation took **22.276 s**, with six model calls each.

### Performance and optimization

The benchmark uses **50 fixed sequential requests**, one reused service and the same model/corpus on an RTX 3080 10 GB. Initialization, warmup and the preceding 15 functional cases are excluded. It measures warm sequential execution, not concurrent users.

| Metric | Latest recorded result |
| --- | ---: |
| Mean / median latency | **6.027 / 5.920 s** |
| P95 (nearest rank) / maximum latency | **18.969 / 19.791 s** |
| Benchmark elapsed / throughput | **301.455 s / 0.165862 requests/s** |
| Model calls / terminal workflow errors | **147 / 0** |

All 50 automatic checks pass, separately from answer quality. Response drafting and verification account for about **61.6%** of request time. Reported generation totals **259.135 s**, versus **11.883 s** prompt processing; these phases sit within the node timings and must not be added to them.

Implemented optimizations include typed Python task construction instead of a separate model planner, shared retrieval resources, request-local evidence reuse, bounded retries/no-progress handling and non-thinking decisions/verification. The [measurement analysis](data/quality/nightly_continuation/measurement_analysis.json) records resource observations and comparisons, including the small latency increase from the preceding revision.

Two concrete next optimization experiments are **compacting repeated prompt/source metadata while retaining requested topics and evidence**, and **deduplicating place identities before day assignment to reduce repeated response and verification work**. Both should be measured against the existing quality criteria.

## Future improvements

- Add authoritative, versioned pricing datasets and explicit freshness checks.
- Integrate OpenStreetMap for walking distances, route-aware itineraries and restaurant recommendations near selected attractions.
- Improve factual grounding through source freshness, entity consistency and stronger claim-to-citation checks.
- Add completed-turn conversational memory with explicit scope and session controls.
- Further optimize local inference using the two experiments above, preserving answer coverage.

These are proposals, not implemented capabilities.

## Development checks

Start the existing development containers before using `exec`; all Python and checks run as `vscode`, with no host installation:

```powershell
docker compose build app
docker compose up -d
docker compose exec -T -u vscode app uv sync --locked
docker compose exec -T -u vscode app uv run pytest -q
docker compose exec -T -u vscode app uv run ruff check .
docker compose exec -T -u vscode app uv run ruff format --check src tests scripts streamlit_app.py
docker compose exec -T -u vscode app uv run mypy src streamlit_app.py
```

Development Compose requires NVIDIA support; see [CPU-only checks](docs/DEPLOYMENT.md#regenerate-data-deliberately) for alternatives. Offline tests mock inference/retrieval and forbid network access. Evaluation commands are in the linked reports; use new output directories.

## Repository and attribution

[Requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md) maps each assessment requirement to implementation and evidence. The [final validation report](docs/NIGHTLY_CONTINUATION.md), [editorial checks](docs/SUBMISSION_REVIEW.json) and [submission inventory](docs/PUBLICATION_INVENTORY.json) provide detailed results and publication hashes.

Wikivoyage text is attributed to its contributors under **CC BY-SA 4.0**, with source history, revision links and modification notices retained. See the [data license](data/LICENSE.md) and [third-party notices](THIRD_PARTY_NOTICES.md). Application code is supplied for this assessment without a separate permissive open-source license; third-party licenses remain unchanged.
