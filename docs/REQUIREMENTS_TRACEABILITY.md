# Requirements traceability

This mapping relates the supplied assessment requirements to implementation and
preserved validation evidence. Implementation presence and observed answer quality
are separate claims; the limitations column identifies the scope of each result.

| Verified assessment requirement | Implementation | Validation evidence | Status / limitation |
| --- | --- | --- | --- |
| Working, documented, reproducible Python agentic RAG chatbot using LangGraph | [package](../src/trip_pilot/), [README](../README.md), [locked dependencies](../uv.lock) | [final delivery](FINAL_DELIVERY.md), full tests and real local UI/inference | Implemented; local prototype, not public-service hardening |
| Relevant real-world problem, justified user need and agentic RAG benefit | [problem and approach](../README.md#problem-and-approach) | Source-backed planning plus scoped arithmetic, mixed-tool and replan cases | Documented; no user-study claim |
| At least five main graph nodes | [main graph](../src/trip_pilot/agent/graph.py) | Compiled-graph tests, actual traces in [final run](../data/evaluation/quality_final/) | Five explicit nodes, excluding RAG internals |
| Autonomous decisions, conditional routing, decomposition, independent task execution, state management | Main graph, [planning](../src/trip_pilot/agent/planning.py), [schemas](../src/trip_pilot/agent/schemas.py) | Retrieval-only, budget-only, multi-tool f08 and genuine budget-replan f09; isolation/failure tests | Implemented; intent/planning errors remain, including holdout h04/h06 |
| At least two tools including a non-retrieval tool | [tools](../src/trip_pilot/agent/tools.py), [Decimal calculator](../src/trip_pilot/agent/budget.py) | Budget range/unknown/unit tests, f07/f08/f09/f15 live arithmetic | Knowledge tool + independent budget calculator; historical prices remain unverified |
| Dedicated modular RAG subgraph callable by main, separate from main node count | [five-node RAG](../src/trip_pilot/agentic_rag/graph.py), [service](../src/trip_pilot/agentic_rag/service.py) | [RAG report](../data/AGENTIC_RAG_REPORT.md), mocked compiled-graph tests and nested live traces | Independently callable; returns attributed evidence, not final itinerary |
| Suitable textual source; integration quality/scalability over size | Official MediaWiki [ingestion](../src/trip_pilot/ingestion.py), manifest [corpus](../src/trip_pilot/rag/corpus.py), [chunking](../src/trip_pilot/rag/chunking.py) | [ingestion](../data/INGESTION_REPORT.md), [retrieval](../data/RETRIEVAL_REPORT.md), hash/attribution audits | 21 current documents / 2,703 chunks; reusable destinations and batching, not a large-scale deployment claim |
| No paid APIs | [local LLM client](../src/trip_pilot/agentic_rag/llm.py), CPU embeddings, telemetry suppression | Endpoint validation, runtime observations, deployment | Local Ollama inference; initial public source/model downloads need network |
| Suitable local open-source LLM with rationale/resource trade-offs | [model rationale](../README.md#technology-choices), [deployment pins](DEPLOYMENT.md#what-is-pinned-and-persisted) | Qwen3 8B digest, GPU/CPU smoke, [quality trade-offs](../data/QUALITY_IMPROVEMENT_REPORT.md) | Same local Qwen baseline retained; ~5.2 GB weights and substantial reasoning/CPU latency |
| Simple Streamlit prototype showing main steps and RAG results | [entry](../streamlit_app.py), [UI](../src/trip_pilot/ui/) | [UI tests/report](../data/UI_REPORT.md), actual browser/AppTest checks in final delivery | Implemented; static architecture clearly distinct from actual events |
| Mandatory Dockerfile | Root [Dockerfile](../Dockerfile) | Clean production build, initialization, health, CPU/GPU checks | Implemented; locked CPU dependencies and non-root app |
| Functional evaluation with 10–20 questions | Frozen [15 questions/criteria](../data/evaluation/cases.json), [runner/checks](../src/trip_pilot/assessment/) | [exact responses](QUALITY_FUNCTIONAL_REVIEW.md), [quality report](../data/QUALITY_IMPROVEMENT_REPORT.md), [additional answer review](FINAL_DELIVERY.md#functional-answer-review) | Original Phase 9: 14 provisional pass / 1 partial / 0 fail; separate stricter answer review: 12 pass / 3 partial / 0 fail. Holdout: 6 pass / 2 fail. Neither review establishes independent accuracy |
| Simplified 50–200-query performance/load test with latency and bottlenecks | Fixed sequential 50-request [runner](../src/trip_pilot/assessment/runner.py) | Raw baseline, optimized and quality-final results; [comparisons](../data/quality/performance_vs_optimized.json) | Completed, one reused service; sequential rather than concurrent-user testing |
| One or two concrete optimization proposals; implementation optional | [current bottleneck/proposals](../README.md#evaluation-and-limitations), [performance analysis](../data/QUALITY_IMPROVEMENT_REPORT.md) | Response/verification ~63% of time; historical implemented call limits/no-progress controls | Two future proposals documented; no unmeasured speedup or mandatory implementation claim |
| Git repository containing complete source | Complete source, ignore/attribute policies, publication inventory | [publication audit](../data/quality/final_delivery/publication.json) | Inventory covers tracked and untracked eligible files; excludes model weights, caches and private materials |
| README: problem, objectives, architecture, rationale, evaluation, installation/execution | [README](../README.md), supporting [spec](../PROJECT_SPEC.md) and [deployment](DEPLOYMENT.md) | Link/command review and actual launch/smoke checks | Current implementation first; detailed history/evidence linked separately |

## Optional requirements and design choices

- **Docker Compose is advantageous, optional in the assessment.** The delivered
  production CPU default, NVIDIA override and isolated persistent volumes implement it.
- **Optimization implementation is optional.** Earlier call limits and no-progress
  controls were implemented and measured; their tail benefit came with typical-cost
  regressions. Current quality-first behavior is measured separately.
- No mandatory response-time, accuracy threshold, conversational memory or additional
  AI technology is specified.
- Exact model, CPU MiniLM, FAISS, local-only execution, Decimal arithmetic, unknown-price
  preservation, historical evidence, no hidden reasoning and independent sessions
  are project constraints or design choices.
- BM25 fusion and selective verifier reasoning were retained after diagnostics.
  Reranking and conversation memory were not retained. They are not missing mandatory
  assessment technologies.

## Quality and review status

Code quality/readability, reproducibility, relevance, agentic architecture, LangGraph,
methodology and performance analysis are explicit assessment dimensions. The
[cleanup inventory](CLEANUP_REPORT.md), [focused review](CODE_REVIEW.md),
[final delivery](FINAL_DELIVERY.md), deterministic tests and raw evidence support
review of those dimensions; they do not substitute for the assessor's judgment.

The original Phase 9 provisional evaluation of **14 pass / 1 partial / 0 fail** is
preserved. The separate stricter review assesses the supplied answer texts and
criteria, giving **12 pass / 3 partial / 0 fail**: f01 has overly broad
first-permanent-bridge wording, f02 has an individual claim-to-citation alignment
weakness, and f12 insufficiently distinguishes free access from potentially paid
areas at Fisherman's Bastion. This is not independently verified source-level
accuracy or human certification, and does not replace historical verdicts.

The holdout remains **6 pass / 2 fail**: h04 is an incomplete/unsupported bath
itinerary and h06 unnecessarily requests clarification about availability. Its
queries appeared in retrieval-only diagnostics; provisional review of eight
responses does not establish 75% real-world accuracy. No post-holdout tuning or
criteria changes were made. The [browser record](../data/quality/final_delivery/browser_smoke.json)
also preserves a failed natural-language hotel-budget request.

Application code is supplied for this assessment without a separate permissive
open-source license. Wikivoyage attribution and CC BY-SA 4.0 terms, dependency
licenses and [third-party notices](../THIRD_PARTY_NOTICES.md) remain unchanged.
