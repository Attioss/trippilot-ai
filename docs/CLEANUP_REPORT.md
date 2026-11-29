# Phase 9 repository audit and cleanup

This audit uses the owner-verified requirement summary without inspecting the private
assessment rubric. It covers source, tests, dynamic entry points, configuration,
deployment, documentation and retained evidence. It is not a certified vulnerability
audit or independent factual review. Final measurements are in the
[quality report](../data/QUALITY_IMPROVEMENT_REPORT.md).

## Requirements provenance

The owner verified the original assessment requirements separately and supplied their
summary. The private PDF was not inspected directly or included. The current
[traceability table](REQUIREMENTS_TRACEABILITY.md) maps all verified requirements.
Dockerfile is mandatory; Compose and implementation of optimization proposals are
optional. No response-time, accuracy, conversation-memory or additional-technology
threshold is mandated. Specific call/token budgets and implementation techniques are
project choices, not invented assessment requirements.

## Final cleanup after interruption

- Removed the test client's legacy excerpt/accepted-schema conversions and implicit
  verifier approval. Current intent, claim and support/relevance contracts are now
  explicit in each mocked sequence. Added tests for missing verdicts and each failed
  verification dimension; bounded fallback is exercised, not automatically approved.
- Consolidated six duplicate network guards into one autouse conftest guard protecting
  all offline tests. Dynamic graph/CLI/UI/deployment entry points remain intact.
- Replaced chronological README/spec/review duplication with current documentation;
  detailed earlier contracts and packaging findings remain under `docs/history/`.
- Removed superseded staging (224 files), rejected reranker cache metadata (13 files)
  and one temporary test log. Shared model blobs, current MiniLM, active index, raw
  sources and historical benchmark evidence are retained. Exact removal accounting:
  [removals](../data/quality/cleanup_removals.json).
- Corrected a scanner false positive that matched its own home-path regex. No runtime
  source, inference configuration, dependency or evaluation criterion changed during
  final cleanup. Benchmark applicability is checked by exact source/config hashes.

## Actionable inventory

| Severity | Finding and evidence | Action / expected impact |
| --- | --- | --- |
| High, correctness, resolved | Unknown-price arithmetic f15 was classified as retrieval work and failed before the calculator. Inspectable in the historical final response and plan. | Mutually exclusive intent schema; compact analysis input; explicit unknown-cost policy. Supplied unknowns stay null and require no lookup. Regression test asserts 110 EUR known plus unknown. |
| High, correctness, resolved | Separate tool booleans could contradict each other; supplied cost tables distracted the analyzer from mixed itinerary requests. | One typed intent with derived flags, structured costs retained outside analysis prose. Test round-trips the actual adapter, including Pydantic computed-field exclusion. |
| Medium, correctness, resolved | Terminal knowledge failure suppressed remaining independent arithmetic; later errors could hide usable previous outputs. | Defer only unavailable evidence work, retain arithmetic and partial evidence; add explicit unresolved travel costs when coverage is absent. Mocked failure test checks both tools execute. |
| Medium, relevance, addressed with limitations | Cosine ranking alone missed named/free listings; context selection then reordered hybrid results by cosine. | In-memory BM25 plus reciprocal-rank fusion, conservative explicit-free filtering and rank-preserving selection. No corpus/index/model changes or extra dependency. Scores remain cosine signals, not probabilities. |
| Medium, output quality, addressed with limitations | Quote copying produced altered text, failures and unnatural concatenations. A numeric guard rejected valid day labels. | Model drafts bounded claims/IDs; Python attaches exact source chunks. Validate IDs, day consistency and source numbers; verify support and relevance separately. Retain exact extracts if verification is unavailable. |
| Medium, relevance, empirical change | Non-thinking verifier accepted three irrelevant free-viewpoint claims in the diagnostic probe. | Reasoning only for verification; probe rejected those claims with reasoning. No hidden reasoning saved. Information responses capped at three claims to avoid padding; this is a quality/cost trade-off, not proof of entailment. |
| Medium, bounded recovery, resolved | A single malformed structured decision could terminate useful work. | One shared repair path with validation error, chronological attempt metrics and the same request-local allowance. No repair for unavailable service or no-progress decisions. |
| Medium, policy duplication, resolved | Replan prompt repeated planner policy and diverged; free-admission policy was located inside the graph layer despite retrieval use. | Replan extends one plan policy; free-admission helpers moved to retrieval constraints; shared main decision/accounting code extracted. Business rules remain explicit. |
| Low, legacy compatibility, removed | Benchmark runner checked `hasattr` for a known stable service config. | Direct typed access; tests and real runner use the same service contract. |
| Low, unused configuration, removed | Production `OLLAMA_BASE_URL` was set but the application reads the validated TOML endpoint instead. | Remove redundant production environment entry; preserve development infrastructure. |
| Low, packaging/UI text, corrected | Package description described ingestion only; UI claimed GPU behavior even in CPU fallback. | Describe the complete package and shared local workflow without changing UI design. |
| Low, script safety, resolved | Two explicit live-smoke scripts executed inference at import. | Add `main` guards. Keep scripts as useful reproducible deployment entry points. |
| Low, documentation, corrected | README commands had joined arguments, and described old quote-only/eight-call behavior as current. | Correct commands; separate historical measurements from Phase 9 results and current architecture. Historical reports remain intact. |
| Low, ignored generated artifacts, retained locally | Two inactive native index generations are ignored; one belongs to historical retrieval work. | Inventory hashes in [inactive generations](../data/quality/inactive_generation_inventory.json); exclude from Git/image. Do not delete source snapshots or evidence merely to shrink the working directory. |
| Low, experiments, excluded | Reranker weights downloaded for a CPU diagnostic only; temporary test output is not a deliverable. | No production reranker, dependency or wrapper retained. Weights remain ignored under the existing model-cache policy; remove scratch test log after final checks. Preserve diagnostic JSON and unsuccessful trials. |
| Accepted local-deployment limitation | No public authentication, distributed queue, current availability source or route-feasibility solver. | Preserve local binding and explicit uncertainty; unrelated functionality stays out of scope. |
| Owner action | The private PDF was not inspected; a verified owner summary is available. Code distribution license and independent semantic sign-off remain pending. | Owner checks the traceability mapping, selects a code license and independently reviews the exact-response packet before publication. |

## Static and runtime evidence

[Static inventory](../data/quality/static_audit.json) records imports and symbol
candidates. Reference searches covered CLI module dispatch, LangGraph registration,
Streamlit root/resources, deployment initialization and tests. The earlier apparent unused definitions were pytest autouse fixtures; those execute implicitly. Their repeated network guards were consolidated during final cleanup. No production class/module was removed on the basis of a name search.
Ruff validates unused imports and selected modernization rules; mypy checks typed
contracts; deterministic graph/UI tests exercise dynamic dispatch. No demonstrated
deprecated library call was found in these executed paths. This is not a guarantee
that every upstream API will remain supported.

All direct runtime dependencies have a producer/use: the HTML/wikitext parsers,
HTTP client, NumPy/FAISS/CPU torch/transformers, LangGraph/Ollama/Pydantic and
Streamlit. `ollama.ResponseError` and `langsmith.tracing_context(enabled=False)`
are direct uses, not unused transitive accidents. Removing the latter would weaken
explicit external-tracing suppression. No dependency was added or removed for
Phase 9. The lockfile and CPU package source remain intact.

No production reranker, alternative model or conversation-memory abstraction was
added. Reranking improved some named results but promoted off-topic entries for
other queries; its 0.43–0.72 s CPU cost did not establish a consistent benefit.
Reasoning did not improve the tested analysis decisions; it is enabled only where
the verifier probe showed a specific relevance gain. Follow-up memory was deferred:
it would require reference resolution, constraint merging and new session/privacy
tests without evidence it fixes the observed single-request failures.

Historical runs, source snapshots, license/provenance, native active index and
predefined acceptance criteria are preserved. The [prechange census](../data/quality/prechange.json)
binds the audit to the prior implementation. Production images include only runtime
source/config and the active attributed seed, not the evaluation archive, local
environments, credentials, model weights or staging checkout.
