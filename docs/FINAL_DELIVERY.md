# Final delivery report

## Scope and validation

Runtime inference code/configuration, models, corpus and evaluation criteria are
unchanged from the measured quality-final run. Previously completed test cleanup
made verifier verdicts explicit, covered missing-verdict extract fallback and
separate unsupported versus irrelevant claim rejection, and consolidated offline
network guards. The resulting full suite passed **371 tests in 8.67 s**.

Source snapshots, active vectors and historical benchmark/failed-run evidence are
preserved. The [cleanup report](CLEANUP_REPORT.md) and
[removal record](../data/quality/cleanup_removals.json) document discarded temporary
artifacts; earlier contracts and packaging reviews remain in the history archive.

## Regression and benchmark applicability

[Exact final checks](../data/quality/final_delivery/checks.json): pytest **371 passed**,
Ruff clean, 82 files formatting-clean, mypy clean across 62 files, `uv sync --locked`
clean. The preceding 368-test suite also passed before that cleanup.
All execution occurred in the project app container as `vscode`. These are preserved
validation results; the documentation polish did not rerun tests or inference.

[Applicability](../data/quality/final_delivery/benchmark_applicability.json) confirms
zero differences in all recorded runtime source and four configuration hashes.
Production image source/config hashes also match. Therefore the existing
[quality-final run](../data/evaluation/quality_final/) is reused, not rerun. Baseline,
failed optimized trial, optimized-final and quality-final artifact integrity is
recomputed; original criteria and native index remain unchanged.

Current 50-request sequential benchmark: mean **11.871 s**, median **12.238 s**, p95
**33.926 s**, throughput **0.08422 req/s**, **208** model calls and **0% model errors**.
Quality-first mean/tail latency and tokens worsened despite fewer calls/errors;
[full comparisons](../data/QUALITY_IMPROVEMENT_REPORT.md) retain absolute/% changes.
Response drafting/verification is the measured bottleneck. Two future proposals
are reference-isolated verification context and an adaptive verification reasoning
budget; both need paired quality tests and are not claimed implemented speedups.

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

The eligible delivery payload is about **59.6 MB**, excluding model weights, local
environments/caches and Git internals. The largest file is active chunk metadata
(about 9.79 MB); no eligible file reaches GitHub's 100 MiB per-file limit. Exact
counts/hashes and narrow scan results are in the publication inventory. Required
source, configuration, attributed snapshots, active index and evaluation evidence
are eligible. The inventory includes tracked and untracked files.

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

This documentation-only polish preserves runtime source/configuration, tests,
dependencies, corpus/index, original criteria and historical raw results. The
refreshed [publication inventory](../data/quality/final_delivery/publication.json)
records UTF-8 and local-link checks and SHA-256 comparisons with the measured
runtime and previous inventory. No inference or performance benchmark was repeated.
