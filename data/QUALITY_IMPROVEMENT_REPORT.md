# Phase 9 quality-first audit and evaluation

The model, English Budapest corpus, embedding revision, FAISS vectors and original
acceptance criteria are unchanged. Phase 9 intentionally changes inference behavior;
Phase 7 timings apply to their earlier source hashes. All judgments below are
coding-assistant source/rubric inspections pending independent owner review, not
validated accuracy or the local model's own grading treated as ground truth.

## Requirements and repository audit

The original assessment attachment remains private. The owner subsequently supplied a verified requirement summary; it is mapped in traceability without claiming direct PDF inspection. Dockerfile is mandatory; Compose and optimization implementation are optional. There is no stated mandatory response-time threshold.
13/15 passes is an internal aspiration, not a retroactive acceptance criterion.
See [reassessed traceability](../docs/REQUIREMENTS_TRACEABILITY.md),
[cleanup inventory](../docs/CLEANUP_REPORT.md) and [code review](../docs/CODE_REVIEW.md).

All direct dependencies have real uses, including explicit tracing suppression;
none was removed merely because it is also transitive. No production module was
proved dead. Five apparent unreferenced fixtures execute through pytest. Redundant
compatibility checks, duplicated prompt policy and an unused production environment
entry were removed. Main decision accounting and free-admission policy were
consolidated. Live smoke scripts now have import guards. Documentation/commands
were corrected; historical reports and original raw source/evaluation bytes remain.

## Individual historical failure analysis

The [prechange census](quality/prechange.json) and
[actual prior response analysis](quality/prior_response_analysis.json) preserve the
starting implementation and all 15 outputs. Original questions/criteria:
[frozen suite](evaluation/cases.json), SHA256
`78e9812144a6d822152bded5b39b158cb7261cadfea3aa05cb9da6faa212feeb`.

| Case | Prior issue / origin | Targeted response and final observation |
| --- | --- | --- |
| f01 | Earlier repeated model errors came from copied-quote validation; Phase 7 fixed some quote handling but retained repetition. | Draft claims/IDs with Python-attached exact text; final significance answer is useful but repetitive, with a potentially overbroad first-permanent phrase for owner review. |
| f02 | Retrieval/response mixed modern spas with Roman archaeology. | Lexical named-site relevance and topic verifier remove the modern-spa substitution. One surviving claim has a mismatched individual reference; partial, not a clean grounding success. |
| f03 | Quote copying and source-selection fragility. | Natural museum-history synthesis survives while rejected proposals are omitted. |
| f04 | Retrieval/selection supplied generic ticket buying without precise metro validation. | Hybrid evidence includes machines before downward escalators and validation before boarding; no refreshed fare assertion. |
| f05 | Previously acceptable named goulash source, retained as regression. | Three named restaurants have explicit goulash text, including vegetarian qualification and availability caveat. |
| f06 | Planning/response used a generic district introduction for a whole day. | Distinct museum/architecture topics and concrete day assignments yield three named, varied suggestions; still sparse, not route-checked. |
| f07 | Previously correct deterministic arithmetic, retained. | 202–238 EUR, calculator only, scoped to supplied assumptions. |
| f08 | Analysis sometimes chose budget-only because the cost table dominated intent. | Single intent plus compact payload preserves sightseeing and arithmetic; two knowledge tasks and budget execute, 130 EUR known with admissions unresolved. Extra unselected candidate costs make the budget verbose. |
| f09 | Previously correct authorized optional-cost replan, retained. | Actual 200 → validation/replan → 140 EUR; only authorized spa omitted. |
| f10 | Free island evidence was missed; repeated retrieval/planning consumed 13–19 baseline calls. | Explicit-free candidate filtering plus topical semantic/lexical ranking returns Rose Garden, island parks/ruins and Public Zoo; no paid rentals represented as free. |
| f11 | Insufficient source coverage: historical guides cannot confirm future adjacent seats/current tariffs. Response offered distracting historical prices. | Explicit live-data capability flag; returns inability to confirm without fabricating a concert or price. More similar searches cannot supply missing live data. |
| f12 | Retrieval/grading found unrelated free venues instead of viewpoints; non-thinking verifier accepted off-topic padding. | Remove already-satisfied free words from topic ranking, cap information claims, verify relevance separately. Final three viewpoints have explicit historical free fields; present access is unverified. |
| f13 | Ambiguous referent. | Zero-call clarification preserved. |
| f14 | Unsupported destination. | Zero-call explicit Budapest-only response preserved. |
| f15 | Analysis/planning converted an unspecified unknown cost into invalid lookup work. | Budget intent includes unknown items without guessing or retrieval; 110 EUR known plus null activity, partially priced. |

## Selected implementation and rejected experiments

Hybrid retrieval uses a small shared in-memory BM25 index and rank fusion over the
existing vectors. Scores remain the original cosine values and may not descend in
fused order; they are not probabilities. Free candidates require unconditional
price evidence; this favors precision and can miss valid free prose/conditional offers.
The [retrieval probe](quality/retrieval_probe.json) includes original and holdout
queries with semantic/hybrid evidence, including the metro query where the first
hybrid result alone was worse; the larger bounded evidence pool retained the useful
metro passage. This is not a labeled retrieval-accuracy benchmark.

One typed analysis intent replaces contradictory independent booleans. Unknown
prices remain arithmetic inputs. A failed knowledge task no longer suppresses
independent budget work; earlier useful evidence/calculations survive later errors.
One bounded main structured-output repair uses the validation error and counts every
attempt. No-progress and unavailable-service failures are not blindly repaired.
The shared configurable allowance rises from eight to 16; tasks/replans/retries
stay finite. No code branches on evaluation IDs or exact benchmark questions.

Natural drafts identify source aliases; Python attaches exact complete chunks.
Number/day checks run before separate support/relevance verification. Unsupported
claims are omitted when detected; if verification is unavailable, only labelled
exact extracts remain. This does **not** guarantee entailment: f02 shows the verifier
can mix support between nearby references. Prompt injection controls, literal UI
rendering, source provenance and Decimal arithmetic remain intact.

Experiments retained as evidence, not hidden:

- [Analysis reasoning probe](quality/reasoning_probe.json): both modes classified
  f15/f06 correctly after schema/payload fixes. f06 non-thinking 1.001 s / 93 output
  tokens versus thinking 4.818 s / 447. f15 non-thinking included cold model load,
  so its timings are not a fair speed comparison. Reasoning for analysis was rejected.
- [Verifier probe](quality/verifier_reasoning_probe.json): non-thinking accepted
  six free-viewpoint claims including three irrelevant ones. Thinking rejected those
  three (15.720 s / 1,405 output tokens versus 3.087 s / 154). Both modes accepted
  the museum diagnostic claims. This narrow observed gain justified thinking only
  for final verification, not a claim that it is a reliable independent judge.
- [Local reranker probe](quality/reranker_probe.json): Apache-2.0
  `cross-encoder/ms-marco-MiniLM-L6-v2`, revision
  `233902d25c440f23af6f7d6e94d2946bac0bee0a`, CPU, approximately 90 MB,
  0.43–0.72 s per 40-candidate query. Some named results improved, others promoted
  off-topic cards/events. No consistent gain established; no reranker/dependency or
  model change retained. Public model metadata is saved in
  [model diagnostic](quality/reranker_model.json).
- Conversation memory was deferred: no evidence it fixes these single-request
  failures, while reference resolution/constraint merging would add scope and tests.
- [Trial 1](quality/trial_1/) exposed a real computed-field round-trip bug (13 model
  errors); it was corrected and covered by the real-adapter mock test. Trials
  [2](quality/trial_2/), [3](quality/trial_3/) and [4](quality/trial_4/) retain failed
  synthesis, mixed-intent and day-label attempts. They are not substituted for the
  selected final run, and their timings are diagnostic rather than comparable load tests.

## Functional results

Final original-case run: **14 provisional pass, 1 partial, 0 fail**, compared with
Phase 7's 8/6/1 and original baseline 7/4/4. Every predefined deterministic check
passed. The remaining partial is f02's individual citation alignment. A pass means
the original case criteria were met under source inspection, not that every answer
is optimally written or current factual truth has been independently established.
All verdicts require owner review, particularly historical free-admission claims,
source errors and vague qualifiers. Workflow status remains separate: filtering a
bad proposal or carrying unknown costs can correctly leave a `partial` status.

[Hash-bound review notes](quality/review_notes.json),
[machine-readable review](quality/functional_reviews.json),
[exact 15-case owner packet](../docs/QUALITY_FUNCTIONAL_REVIEW.md), and
[raw final execution](evaluation/quality_final/functional.jsonl) preserve questions,
unchanged criteria, exact final responses, citations, budgets and all traces.

The eight-case [holdout](quality/holdout.json) was defined before changes and includes
collection comparison, tram sightseeing, free Roman remains, bath/architecture
planning, unknown-price ranges, live table availability, missing duration and Ottoman
history. Its queries participated in retrieval-only diagnostics; it is a separate
agent-level check, not statistically blind independent ground truth.

Holdout result: **6 provisional pass / 0 partial / 2 fail**. Four information/free/history
cases, scoped unknown-price arithmetic and missing-duration clarification met their
criteria. h04 misclassified a two-day request as information, omitted day 2 and
retained unsupported bath-history framing for a modern hotel. h06 misclassified
a table-availability guarantee as clarification and never explained the capability
limit. These are genuine generalization failures, not hidden as safe partials.
No post-holdout tuning was performed. [Bound review](quality/holdout_review.json)
and [raw responses/criteria](quality/holdout_final/) preserve both failures. Mean
10.565 s, 30 model calls, 44,157 input tokens; no model-error workflow status despite
two semantic failures. This directly illustrates why workflow status is not correctness.

## Performance and final delivery validation

The selected [raw run](evaluation/quality_final/) completed all 50 requests using
one reused service. Total workload elapsed time is **593.653 s**; measured request
time sums to 593.538 s. Initialization was 7.468 s and warmup 19.302 s, excluded from
warm throughput. Original runtime versions, i7-13700/RTX 3080 10 GB, Ollama 0.40.18,
Qwen digest, index fingerprint and artifact hashes compare equal. No other inference
or heavy tests/build ran during the timed workload. This is sequential testing,
not concurrent-user capacity, and a single run per selected profile, not an isolated
ablation or statistical significance claim.

| Metric | Original baseline | Phase 7 optimized | Phase 9 quality | Change vs Phase 7 |
| --- | ---: | ---: | ---: | ---: |
| Mean latency | 6.415 s | 8.006 s | 11.871 s | +3.864 s / +48.27% |
| Median | 3.881 s | 6.950 s | 12.238 s | +5.289 s / +76.10% |
| p95 (nearest rank) | 32.326 s | 18.004 s | 33.926 s | +15.922 s / +88.44% |
| Maximum | 41.919 s | 18.789 s | 35.194 s | +16.404 s / +87.31% |
| Throughput | 0.15585 req/s | 0.12487 req/s | 0.08422 req/s | −32.55% |
| LLM calls | 168 | 224 | 208 | −16 / −7.14% |
| Input tokens | 200,538 | 280,926 | 325,325 | +44,399 / +15.80% |
| Output tokens | 29,443 | 33,920 | 46,587 | +12,667 / +37.34% |
| Model-error rate | 12% | 6% | 0% | −6 percentage points |
| Retrieval retries | 10 | 17 | 3 | −14 |
| Main replans | 7 | 21 | 4 | −17 |

All 208 calls have token metrics. Output counts include reasoning-generation cost;
the private text is discarded. Mean calls/request is 4.16, maximum seven: the
16-call allowance is a ceiling, not a quota, and no request hit it. Six retrieval
results were reused without counting their old calls/tokens again. There were no
same-context early-stop events in this selected workload; fewer retries/replans
cannot be attributed solely to that control. Both natural synthesis and better
tool decisions changed model work, so there is no isolated causal speedup claim.

Workflow counts: **14 completed, 30 partial, 3 needs_clarification, 3 unsupported**;
completion 28%, partial 60%, errors 0%. These are not functional verdicts. All
arithmetic/source/trace integrity checks reproduce; source integrity does not prove
semantic entailment. The 50 benchmark answers were not all independently semantically
graded. Compared with the original baseline, mean is +85.04%, throughput −45.96%,
p95 +4.95%, maximum −16.04%; there is no overall latency improvement.

Main node totals: analysis 71.035 s, planning 63.602 s, tool execution 85.191 s,
validation 0.00056 s, response generation/verification **373.561 s** (about 63% of
request time). Knowledge calls average 1.936 s, deterministic calculation 0.000169 s;
retrieval nodes average 0.0105 s. Model decode totals 502.709 s and prompt evaluation
55.499 s. The dominant cost is generation/verification, not vector search or money.
Detailed per-node/tool distributions, all events, token counts and absolute/percentage
comparisons are in [summary](evaluation/quality_final/summary.json),
[vs optimized](quality/performance_vs_optimized.json),
[vs baseline](quality/performance_vs_baseline.json).

Resource sampling spans warmup + functional + benchmark: peak app RSS 756,240 KiB,
observed app cgroup memory peak 3,775,008,768 bytes, Ollama resident VRAM
7,411,114,966 bytes. App process CPU averaged 4.19% of one core over that interval;
it excludes the separate Ollama process. GPU utilization/power were not directly
available to the app sampler; residency is not a utilization measurement. No
benchmark-wide GPU average is invented. Original raw samples remain available.

## Final delivery cleanup and regression

After owner recovery of Docker Desktop, final work changed only tests, documentation,
review tooling and ignored staging/cache artifacts. The test client no longer converts
legacy schemas or automatically approves missing verifier outputs. Tests queue current
intent/claim/check contracts, cover independent relevance/support failure and missing
verdict fallback, and share one offline network guard. No model, corpus, runtime source,
inference configuration or criteria changed. All recorded source/config hashes and
the production image census match the existing benchmark; it was not rerun.

Final checks: **371 tests passed in 8.67 s**, Ruff clean, 82 files formatting-clean,
mypy clean across 62 files and locked sync passed. Historical raw artifacts and the
holdout reproduce unchanged. [Machine checks](quality/final_delivery/checks.json),
[applicability](quality/final_delivery/benchmark_applicability.json) and
[integrity](quality/final_delivery/integrity.json) substantiate these results.

Resumed production CPU inference returned 202–238 EUR correctly in 112.060 s using
two model calls and zero model VRAM residency. It was unloaded before switching the
same isolated service to GPU. A real browser museum request displayed a cited source,
pinned revision/license and execution metrics; a sidebar rerender preserved the
message and metrics. The budget example displayed correct 180–210 EUR coverage.
A separate natural-language hotel-budget request failed validation after one call;
that failure is preserved, not substituted by the example. These smoke results are
outside the frozen suites and do not alter their verdicts or the benchmark's 0% error
rate. [Browser observations](quality/final_delivery/browser_smoke.json) and
[full delivery report](../docs/FINAL_DELIVERY.md) distinguish every outcome.

The owner supplied a verified assessment requirement summary during final review.
Traceability now uses it; the private PDF was not inspected or included. Compose and
optimization implementation are optional; no latency/accuracy/memory threshold is
invented. Future performance proposals target the actual response/verification cost:
isolate each claim's verification context to its own reference, and evaluate an
adaptive verification reasoning budget. Both need paired quality/latency testing;
neither is an implemented or measured speedup. Independent human review, a code
license and owner-controlled Git publication remain pending.
