# Natural-language analyzer reliability

This report preserves the preceding analyzer revision and its measured results.
The later [usability review](USABILITY_REVIEW.md) documents the current runtime,
broader semantic normalization, simpler planning and final production validation.

The reported weekend and hotel-budget requests exposed semantic validation outside
the bounded structured-output repair boundary. The targeted fix retains both
five-node graphs, the local model, inference settings, grounding checks and Decimal
calculator. Historical prices cannot establish a complete current trip budget.

## Reproduction and cause

The [before-fix evidence](../data/quality/analyzer_reliability_before/) contains the
exact questions, public analyzer JSON, parser result, traces, metrics and hashes.
Both outputs passed Pydantic validation: these were semantic failures.

| Request | Structured extraction | Rejected check | Result |
| --- | --- | --- | --- |
| Exact weekend request | `intent=itinerary_budget`, `days=2`; currency, ceiling, prices and party size absent | `Unanchored extracted days`: numeric anchoring did not recognize “weekend” | `model_error`, one call, no tools |
| Previously failed hotel question | Hotel 40 EUR per group per day, two days, ceiling 100 EUR | The statement began “Assumed” while the actual substring began “assumed”; case-sensitive quote matching failed | `model_error`, one call, no arithmetic |

`decision()` repaired schema errors and semantic errors supplied through its
validation callback. The analyzer called `_analysis_details()` only **after**
`decision()` returned. Its `ModelOutputError` therefore reached the graph's terminal
failure handler directly. The event recorded a decision before semantic validation
succeeded, and the available single repair attempt was never used.

The supplied fresh-clone CPU observation was 63.783 s request / 50.353 s backend,
one call and no tools. The local before-fix reproduction used the original
development Ollama service with GPU support: weekend 7.021 s and hotel 1.537 s
backend. Different execution conditions prevent treating these as a speed comparison.
The earlier production browser record did not export its internal exception; the
new reproduction establishes the failure path for the exact same hotel question.

## Changes

Implementation: [structured decisions](../src/trip_pilot/agent/decisions.py),
[fact and plan validation](../src/trip_pilot/agent/planning.py),
[typed schemas](../src/trip_pilot/agent/schemas.py),
[workflow](../src/trip_pilot/agent/graph.py) and
[safe input clarification](../src/trip_pilot/agent/clarification.py).

- Analyzer fact, destination and price-provenance checks now run inside the existing
  single-repair boundary. Events retain rejected public decisions, validation stage,
  errors, duration and actual metrics. Repair receives the original question,
  rejected output and errors; all attempts share the existing request-wide allowance.
- A plain weekend may use **two sightseeing days**, explicitly disclosed as an
  assumption. Accommodation nights and dates remain unknown; long/extended weekends
  need duration clarification. Explicit duration takes precedence.
- Case-only quote differences resolve to the actual original substring. Paraphrased
  statements, invented prices, truncated ranges, guessed currencies, ambiguous units
  and unauthorized optional-cost removal remain rejected.
- The model schema names the optional comparison amount `budget_ceiling` to avoid
  confusing it with a calculated total. Application request/output fields still use
  `budget`. An absent ceiling is null, not zero. Null structured fields no longer
  mask literal question facts; omitted unambiguous duration/currency can be recovered
  from that text without guessing prices or units.
- When no prices are supplied, the planning schema requires empty cost-ID lists.
  Future evidence cannot receive invented IDs. Clearly combined requests use a
  constrained combined-intent schema; neither requested capability can disappear.
  Dependency validation recognizes transitive knowledge dependencies, so a valid
  knowledge-to-knowledge-to-budget chain need not repeat every ancestor as a direct edge.
  Initial itineraries with distinct explicit interests require two distinct knowledge
  queries when the existing task allowance permits; replans can focus on one unresolved
  topic. This avoids collapsing separate interests into an overly broad evidence query.
- Missing calculation currency triggers a specific question. Per-person arithmetic
  needs party size; group prices need no invented traveler count. Dates and a
  spending ceiling are optional for historical/supplied-cost work.
- After semantic repair exhaustion, a real, independently matched user price
  statement can establish that party size or price units need clarification. A
  deterministic question accepts no rejected facts and executes no tools; the result
  records `analysis_validation_fallback=true`. Schema errors, unavailable services
  and unrelated semantic failures are not converted into successful decisions.
- No-price mixed requests retain an unpriced remainder of the trip. All-unknown
  results say no priced subtotal is available. Unknown item totals stay null; no
  zero-cost weekend or complete-trip affordability claim is produced.

No dependency, model, inference configuration, graph node, original evaluation
criterion, source snapshot or index changed. Diagnostic capture is limited to
non-thinking analyzer JSON and public parsing errors; no hidden reasoning is stored.

## Regression and real inference

The full offline suite passed **397 tests in 8.63 s**, including **26 new regression
cases**. Ruff passed, formatting passed across 85 files, and mypy passed across
63 source files. Execution used the original Docker app container as `vscode`.
The [regression tests](../tests/test_analyzer_reliability.py) and
[recorded checks](../data/quality/analyzer_reliability_checks.json) retain the validation scope.

The [final focused inference](../data/quality/analyzer_reliability_complete/) ran the
same seven [diagnostic cases](../data/quality/analyzer_cases.json):

| Case | Workflow result | Calls | Backend seconds | Observed behavior |
| --- | --- | ---: | ---: | --- |
| Exact weekend request | `needs_clarification` | 1 | 4.661 | Asks for currency; discloses two sightseeing days and unresolved costs |
| Exact hotel request | `completed` | 2 | 2.573 | Calculator only; 80 EUR against the supplied 100 EUR ceiling |
| Weekend with EUR and two travelers | `partial` | 8 | 23.645 | Both tools; no priced subtotal, unknown remainder retained |
| Equivalent sights/goulash/transit/taxi wording | `partial` | 9 | 55.370 | Both tools; unresolved coverage/prices remain visible |
| Equivalent hotel wording | `completed` | 2 | 2.784 | 80 EUR; dates and party size unnecessary for group pricing |
| Per-person meals without party size | `needs_clarification` | 2 | 3.651 | Repair exhausted; asks traveler count, no arithmetic |
| Hotel price with unspecified units | `needs_clarification` | 2 | 3.166 | Repair exhausted; asks per-person/group and per-day/one-time basis |

The two exact requests were also run sequentially with **CPU-only per-request
options** (`num_gpu=0`) on the same original Ollama service. The weekend request
returned the currency clarification after one call in **53.190 s**; the hotel
request completed two calls and calculated **80 EUR** in **77.153 s**. The
[CPU results](../data/quality/analyzer_reliability_cpu_final/) and
[device observation](../data/quality/analyzer_reliability_cpu_final/request_options.json)
record the same assessed model digest and **zero model VRAM residency**. No runtime
configuration file or global setting changed. The CPU runner was unloaded before
the normal GPU evaluation, and inference checks did not overlap.

These are workflow observations, not independently certified correct answers.
Two clarifications needed the safe fallback after failed semantic repair. The
[first](../data/quality/analyzer_reliability_after/),
[second](../data/quality/analyzer_reliability_trial2/) and
[third](../data/quality/analyzer_reliability_trial3/) trials retain unsuccessful
variations that motivated the schema constraints; no result was replaced.
Later [diagnostic trials](../data/quality/analyzer_reliability_acceptance/)
also exposed a dropped recommendation intent and a rejected transitive dependency.
The first [incomplete evaluation](../data/evaluation/analyzer_reliability_final/)
exposed f06 day-coverage regression after interests were dropped; the
[focused correction](../data/quality/analyzer_f06_probe/) restored three cited days
without relaxing grounding. A [second incomplete evaluation](../data/evaluation/analyzer_reliability_verified/)
was stopped when a diagnostic still dropped recommendations. These are retained
as incomplete trials, not presented as completed 50-request benchmarks.

An additional [incomplete evaluation](../data/evaluation/analyzer_reliability_release/)
passed automatic checks but exposed unsupported Roman framing in f08 during answer
review. Initial multi-interest decomposition was tightened; the
[focused itinerary rerun](../data/quality/analyzer_itinerary_probe2/) passed both f06
and f08 without relaxing numeric or citation checks. Its f08 museum claims stay
within their quoted subject matter. All interrupted raw records remain intact.

The unchanged original 15-case suite and fixed sequential 50-request workload are
recorded in the [new evaluation](../data/evaluation/analyzer_reliability_complete/).
Complete measured comparisons and the integrity audit are recorded with that run.

All **15 original functional cases pass their unchanged automatic checks**, including
source/citation integrity, tool selection, day coverage, known arithmetic and
optional-cost replanning. The separate [supplied-answer review](../data/quality/analyzer_reliability_answer_review.json)
is **12 provisional pass / 3 partial / 0 fail**: f01 still has overbroad bridge wording,
f02 still has individual claim-to-citation weakness, and f12 still lacks sufficient
free/paid-area distinction. This is not independent source-level verification or
human certification. Workflow statuses are not answer-quality verdicts.

## Measured sequential benchmark

The [completed raw run](../data/evaluation/analyzer_reliability_complete/) contains
one warmup, all 15 original functional cases, and the unchanged **50 sequential
requests** on one reused service. This is not concurrent-user testing. The same
assessed Qwen model, corpus, index and inference setting files were retained on the
RTX 3080 10 GB development system. Initialization **4.771 s** and warmup **11.283 s**
are excluded from the **538.217 s** benchmark workload.

| Metric | Historical quality-final | Analyzer reliability revision | Change |
| --- | ---: | ---: | ---: |
| Mean latency | 11.871 s | 10.762 s | -9.34% |
| Median latency | 12.238 s | 10.965 s | -10.41% |
| p95 latency, nearest rank | 33.926 s | 26.719 s | -21.24% |
| Maximum latency | 35.194 s | 28.685 s | -18.49% |
| Throughput | 0.084224 req/s | 0.092899 req/s | +10.30% |
| Main + nested model calls | 208 | 208 | Unchanged |
| Input tokens | 325,325 | 337,378 | +3.70% |
| Output tokens | 46,587 | 43,312 | -7.03% |
| Terminal workflow-error rate | 0% | 0% | Unchanged |

These are descriptive observations from the recorded runs, not a causal isolation
of individual changes or a guaranteed speedup on CPU or other requests. Input-token
cost increased. Four main validation-error events were repaired within the existing
allowance; zero terminal errors does not mean every initial model decision was valid.
The benchmark had 14 `completed`, 30 `partial`, three `needs_clarification` and three
`unsupported_destination` results, reflecting its predefined mix. Nested retrieval
returned sufficient evidence 38 times and insufficient evidence six times; those
statuses and all partial results remain visible.

The [integrity and comparison audit](../data/quality/analyzer_reliability_integrity.json)
reproduces all 66 records, exact input order, arithmetic, token/call accounting and
summaries. It also audits the four preserved historical evaluation runs. All **62
recorded runtime source hashes** match the completed run, and the four recorded
configuration hashes match the preceding quality-final revision. Historical corpus,
index, criteria, previously existing tests and raw evidence remain unchanged.

Two development files in the older publication inventory used CRLF hashes while
their current Git versions use LF: [Compose](../docker-compose.yml) and
[devcontainer configuration](../.devcontainer/devcontainer.json). Both match `HEAD`
and were untouched by this task; the audit records that historical metadata drift
separately. The [current inventory](../data/quality/analyzer_reliability_publication.json)
records current file hashes, UTF-8 decoding and local Markdown link checks.

## Limits and reproduction

The exact weekend question receives a useful missing-currency question. Requests
remain independent: a later currency-only message does not continue the original
question. Supplying currency enables work but does not establish accommodation
nights, quantities, taxi usage or missing prices. Mixed diagnostic answers remain
partial and can omit requested attractions/day coverage while emphasizing food or
transport. The verifier remains fallible, including culinary wording. A `partial`
workflow is not a grounding certificate or a complete weekend itinerary.

The new GPU and targeted CPU inference checks used the original development project;
they are not a fresh-clone production/browser acceptance test. Rebuild the production
app image to include the fix. The separate review clone was not changed. CPU latency
remains substantial, and attempt limits do not impose a wall-clock SLA.

With the original development containers running:

```powershell
docker compose exec -T -u vscode app uv run pytest -q
docker compose exec -T -u vscode app uv run ruff check .
docker compose exec -T -u vscode app uv run ruff format --check src tests scripts streamlit_app.py
docker compose exec -T -u vscode app uv run mypy src streamlit_app.py
docker compose exec -T -u vscode app uv run python scripts/analyzer_reliability.py --output data/quality/new_analyzer_diagnostic
docker compose exec -T -u vscode app uv run python -m trip_pilot.assessment.runner --profile optimized --output data/evaluation/new_analyzer_evaluation
```

Use new output directories. Original Phase 9 **14 provisional pass / 1 partial /
0 fail**, the separate stricter supplied-answer review **12 pass / 3 partial / 0 fail**,
and historical holdout **6 pass / 2 fail** remain preserved. The holdout was not rerun
and is not a current-revision accuracy estimate.
