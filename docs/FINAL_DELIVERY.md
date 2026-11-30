# Final delivery report

The current [nightly pricing and clarification validation](NIGHTLY_CONTINUATION.md)
adds explicit accommodation nights and session-local continuation without a new model
stage or dependency. Both exact production flows return **153,000 HUF** expenses and
**27,000 HUF** remaining, execute research and arithmetic, and preserve sourced travel
coverage. Itinerary quality remains partial. **421 tests**, Ruff, formatting and mypy
pass. The [new exact answer packet](NIGHTLY_FINAL_ANSWERS.md) records 10 pass / 5 partial
for the original 15 and 5 pass / 1 partial / 2 fail for the eight holdout cases. Current
measurements, hash checks and publication scope are linked from that report.

The final runtime's fixed sequential 50-request run measures **6.027 s mean**,
**18.969 s p95**, **0.165862 requests/s**, **147 model calls** and **zero terminal
errors**, with all automatic checks passing. Mean/p95 are 3.12%/3.32% higher than
the preceding usability runtime. No historical benchmark is relabelled as a
measurement of this modified code.

The following usability/reliability and Phase 9 sections retain evidence for their
recorded earlier runtimes. Their timings, test counts and browser results are
historical and do not measure the subsequent nightly/continuation implementation.


## Scope and validation

The preceding [usability and architecture review](USABILITY_REVIEW.md) replaces model
planner bookkeeping with typed Python tasks, accepts reasonable currency/weekend
interpretations and preserves requested topics through research and response selection.
The full suite passes **407 tests**, Ruff, formatting and mypy. The
[realistic acceptance packet](USABILITY_ACCEPTANCE.md) contains actual questions and
answers, with a separate stricter citation review and explicit remaining limitations.
Runtime source and one inference setting changed; model, dependencies, corpus and
original evaluation criteria remain preserved. Current measurements and production
browser evidence are linked in the usability review. The sections below retain
historical results for their recorded revisions.

The final original-suite answer inspection is **10 pass / 5 partial / 0 fail**,
although all 15 automatic checks pass. The repeated holdout is **5 pass / 1 partial /
2 fail**, with a wrong tram/metro attribution and an unhelpful availability
clarification. The thirteen realistic acceptance answers retain **9 pass / 4 partial /
0 fail**. Production CPU and GPU browser requests recover useful travel coverage;
CPU latency remains 10–11 minutes, warm GPU local-currency latency is 16.420 seconds.
These are supplied-answer inspections, not independent accuracy certification.
The [current validation report](USABILITY_REVIEW.md) links exact answers, timings,
test-coverage audit, runtime freeze and publication integrity.

The final fixed 50-request sequential benchmark measured **5.845 s mean**, **18.359 s
p95**, **0.171041 requests/s**, **147 model calls** and **zero terminal errors**.
The [raw run](../data/evaluation/usability_final/) and
[measurement analysis](../data/quality/usability/measurement_analysis.json) separate
warm performance from cold production startup and retain the answer-quality failures.

The preceding revision included a targeted [analyzer reliability fix](ANALYZER_RELIABILITY.md)
with **397 passing offline tests**, focused real inference and a separate repetition
of the original functional/sequential evaluation. Runtime code changed; inference
configuration, models, corpus and original criteria remain unchanged. The remaining
sections preserve the preceding delivery's evidence and explicitly historical results.
That preceding repeat passed all 15 fixed automatic functional checks; the separate
supplied-answer review remains 12 provisional pass / 3 partial / 0 fail. See the
[reliability report](ANALYZER_RELIABILITY.md) for its measurements and limitations.
Its complete 50-request sequential run measured 10.762 s mean, 26.719 s p95,
0.092899 req/s, 208 model calls and zero terminal workflow errors. Source/configuration
hashes, arithmetic and actual call accounting passed the new integrity audit.

The previous documentation-only delivery kept runtime inference code/configuration,
models, corpus and criteria unchanged from its quality-final run. Earlier test cleanup
made verifier verdicts explicit, covered missing-verdict extract fallback and
separate unsupported versus irrelevant claim rejection, and consolidated offline
network guards. The resulting full suite passed **371 tests in 8.67 s**.

Source snapshots, active vectors and historical benchmark/failed-run evidence are
preserved. The [cleanup report](CLEANUP_REPORT.md) and
[removal record](../data/quality/cleanup_removals.json) document discarded temporary
artifacts; earlier contracts and packaging reviews remain in the history archive.

## Historical regression and benchmark applicability

[Exact final checks](../data/quality/final_delivery/checks.json): pytest **371 passed**,
Ruff clean, 82 files formatting-clean, mypy clean across 62 files, `uv sync --locked`
clean. The preceding 368-test suite also passed before that cleanup.
All execution occurred in the project app container as `vscode`. These are preserved
validation results; the documentation polish did not rerun tests or inference.

[Historical applicability](../data/quality/final_delivery/benchmark_applicability.json)
confirmed unchanged runtime hashes during that documentation-only delivery. It does
not cover the subsequent analyzer fix, which has its own new evaluation.
The preserved [quality-final run](../data/evaluation/quality_final/), baseline,
failed optimized trial, optimized-final and quality-final artifact integrity is
recomputed; original criteria and native index remain unchanged.

Historical quality-final 50-request sequential benchmark: mean **11.871 s**, median **12.238 s**, p95
**33.926 s**, throughput **0.08422 req/s**, **208** model calls and **0% model errors**.
Quality-first mean/tail latency and tokens worsened despite fewer calls/errors;
[full comparisons](../data/QUALITY_IMPROVEMENT_REPORT.md) retain absolute/% changes.
Response drafting/verification was the measured bottleneck. Reference-isolated
verification and adaptive verification reasoning were proposals at that revision;
the current usability review records which changes were subsequently implemented
and their measured trade-offs.

## Functional answer review

The original Phase 9 evaluation remains **14 provisional pass / 1 partial / 0 fail**.
The [historical review](QUALITY_FUNCTIONAL_REVIEW.md) and its
[JSON evidence](../data/quality/functional_review.json) retain those verdicts and
the verbatim responses; no historical evaluation or acceptance criterion was changed.

A separate, stricter answer-level review gives **12 pass / 3 partial / 0 fail**:

| Case | Additional verdict | Reason |
| --- | --- | --- |
| f01 | Partial | The first-permanent-bridge wording is overly broad; the Budapest qualification is not consistent across the answer. |
| f02 | Partial | Individual claim-to-citation alignment is weak: mosaics/paintings details are absent from the first claim's attached listing, although present in another reference. |
| f12 | Partial | The answer insufficiently distinguishes free access from potentially paid areas at Fisherman's Bastion. A general historical-pricing caveat does not resolve that distinction. |

The other 12 cases remain pass in this additional review. It assesses the **supplied
answer texts against the supplied criteria**, not independently verified source-level
accuracy or human certification. Model verification and deterministic source-integrity
checks do not establish that every claim is supported by its attached citation.
Workflow statuses remain separate from answer-quality verdicts.

The separate holdout remains **6 pass / 2 fail**. The two failures are h04
(missing day two and unsupported bath-history framing) and h06 (unnecessary
clarification instead of explaining the limits of table-availability confirmation).
The [holdout review](../data/quality/holdout_review.json) is provisional, not independent
human ground truth. Its queries appeared in retrieval-only diagnostics, so it is
not an untouched generalization test and does not establish 75% real-world accuracy.
No post-holdout tuning or criteria changes were made.

## Production and browser validation

These production/browser checks predate the analyzer fix. The current code was
validated in the original development container; rebuild the production app image
to include it. No new fresh-clone CPU/browser acceptance result is claimed.

The production image was successfully built. Recovery checks and final inspection
confirmed app/Ollama health and initialization exit 0.
No rebuild was necessary because final edits are outside declared image inputs.
Final image census verifies UID 1000, CPU-only torch 2.15.0, 2,703 chunks, exact
index/source/config hashes and the assessed Qwen digest. HTTP health returned 200/ok.

Inference checks ran **sequentially**. The development model was unloaded before
production CPU inference; CPU was unloaded before the same production Ollama service
was recreated with the existing GPU override. No global Docker settings/engine or
unrelated container was changed.

| Actual check | Result / evidence |
| --- | --- |
| Production CPU fallback, real assumed-price budget | **Passed**: 202–238 EUR = hotel 130 + meals 72–108, 2 LLM calls, 112.060 s, zero model VRAM residency. [Raw result](../data/quality/production_cpu_smoke.json) |
| Production GPU browser, real sourced museum answer | **Passed smoke**: supported museum-history answer with one exact source, revision 5396099, contributor/license links and limitations. Partial workflow correctly disclosed omitted proposals. 5 calls, 67.201 s backend / 67.254 s request. [Observed browser record](../data/quality/final_delivery/browser_smoke.json) |
| GPU residency | **Verified**: 7,411,114,966 bytes model VRAM after the sourced browser request. [Observation](../data/quality/final_delivery/gpu_residency.json) |
| Sidebar rerender | Existing museum message/metrics unchanged after toggle/restore; prior real AppTest verifies exact result equality, and offline tests verify no duplicate invocation. [AppTest](../data/quality/ui_smoke.json) |
| Natural-language hotel-budget browser request | **Failed**: model validation error after one call, 2.028 s backend; no false budget rendered. The exact request is retained below and in the browser record. |
| Browser budget example | **Passed**: 180–210 EUR = hotel 120 + meals 60–90, 2 calls, 3.001 s backend / 3.053 s request. Correct scoped min/max and assumption notices visible. |

The failed request was: “Calculate only an assumed hotel cost of 40 EUR per group
per day for 2 days, against a 100 EUR budget. No sightseeing recommendations.”
The successful example was: “Calculate only these assumed costs for 2 travelers for
3 days: hotel 40 EUR per group per day; meals 10-15 EUR per person per day.
Budget 300 EUR. No research is needed.”

An earlier incomplete CPU/browser attempt encountered Docker Desktop engine HTTP
500/timeouts; successful checks followed engine recovery. That historical evidence
is retained. CPU/GPU smoke times are not warm-benchmark replacements. Browser
verification is limited to these paths, not a comprehensive browser test or
accuracy certification.

### Verified startup commands

From the repository root, CPU-compatible default:

```powershell
docker compose -f compose.production.yml build app
docker compose -f compose.production.yml up -d --wait --wait-timeout 3600
```

NVIDIA override:

```powershell
docker compose -f compose.production.yml -f compose.gpu.yml up -d --wait --wait-timeout 3600
```

Open http://localhost:8501. The actual isolated checks used
`-p trippilot-delivery-check`, `TRIPPILOT_PORT=18501`, and the same files. Existing
production validation used the GPU override; development resources remain separate.
See [deployment](DEPLOYMENT.md) for model initialization, recovery, health and tests.

## Repository structure and assessment readiness

The [README](../README.md#repository-and-attribution) maps production/development
packaging, main agent, RAG, retrieval, UI, assessment, scripts/tests, attributed data
and preserved evaluation evidence. [Requirements traceability](REQUIREMENTS_TRACEABILITY.md)
maps the supplied assessment requirements, including optional Compose/optimization
implementation.

Final [publication inventory](../data/quality/final_delivery/publication.json) covers
tracked **and untracked** eligible files, sizes, narrow secret/privacy patterns,
encoding/links and ignore/attribute behavior. It excludes caches/weights/environments,
private materials and staging. This is a scoped audit, not exhaustive secret/CVE
certification. Public Wikivoyage venue contacts are intentional attributed source data.
Legacy package/development-environment identifiers are related technical project
labels, not employer documents or corporate-resource links. Historical evidence
is preserved rather than rewritten to hide development history.

The preceding delivery's eligible payload was about **59.6 MB**, excluding model weights, local
environments/caches and Git internals. The largest file is active chunk metadata
(about 9.79 MB); no eligible file reaches GitHub's 100 MiB per-file limit. Exact
counts/hashes and narrow scan results are in the publication inventory. Required
source, configuration, attributed snapshots, active index and evaluation evidence
are eligible. The inventory includes tracked and untracked files.
The [preceding inventory](../data/quality/analyzer_reliability_publication.json) includes
the subsequent reliability fix and its new measured evidence.

## Licensing and limitations

Application code is provided for this assessment submission without a separate
permissive open-source license. Wikivoyage text remains attributed under
[CC BY-SA 4.0](../data/LICENSE.md); that license does not implicitly license application
code. Dependency licenses and [third-party notices](../THIRD_PARTY_NOTICES.md)
remain unchanged.

Remaining product limits include historical source truth, English/Budapest coverage,
fallible intent/verifier decisions, sparse itineraries, CPU latency, independent
requests and no live booking/route solver. Local deployment has no authentication
and is not hardened for public hosting.

## Documentation integrity

The current [integrity record](../data/quality/usability/integrity.json) and
[publication inventory](../data/quality/usability/publication.json) cover the frozen
usability runtime and final measurements. Production and evaluation hashes match;
334 protected historical data files remain unchanged. Strict UTF-8/local-link checks
and the scoped secret/privacy review pass. The eligible payload is about 104.2 MB,
excluding model weights, environments, caches, private files and the inventory itself.
Exact scope, per-file hashes and remaining quality limitations are recorded in the
[usability validation report](USABILITY_REVIEW.md).

The [previous publication inventory](../data/quality/final_delivery/publication.json)
records the documentation-only delivery's UTF-8/link checks and unchanged runtime
hashes. The subsequent analyzer fix changes runtime/test files and adds new measured
evidence; its [review](ANALYZER_RELIABILITY.md) records the new validation separately.
Original criteria, corpus/index and historical raw results remain preserved.
