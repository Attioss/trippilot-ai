# Usability and architecture review

Historical record for the preceding usability runtime. Current nightly pricing,
clarification continuation and measurements are in the [focused validation report](NIGHTLY_CONTINUATION.md).
Earlier answers, review findings and measurements below are preserved for their recorded revision.

This revision improves ordinary mixed travel requests, with answer completeness
reviewed separately from test counts and workflow statuses. The original
assessment criteria, corpus, model and historical results are preserved.

## Proven causes

- The local-currency request produced a valid Pydantic analyzer decision twice.
  A literal currency anchoring check then rejected HUF because the question said
  “local” rather than HUF or Ft. The [reproduction](../data/quality/usability/before/local.json)
  records two attempts, semantic validation errors and no tool execution. The
  earlier single-call failure had a different repair-eligibility defect: semantic
  checks ran outside the bounded decision wrapper. Its original evidence remains
  in the [preceding reliability report](ANALYZER_RELIABILITY.md).
- Transport preferences were passed as constraints to attraction and restaurant
  searches. The retained [mixed-request result](../data/quality/analyzer_reliability_complete/weekend_eur.json)
  explicitly grades the attraction search as transport evidence and loses the sights.
- Response context was filled in task order. Earlier passages could consume the
  entire byte allowance before transport evidence reached response generation.
- Numeric validation included trailing sentence punctuation: `6.` did not match
  source `6`, and a list separator could make `4,` differ from `4`. Supported tram
  and address claims were rejected. Numeric tokens now exclude trailing punctuation;
  genuinely absent numbers remain rejected. Broad sightseeing search vocabulary is
  normalized so equivalent terms do not change the entire research scope.
- A six-claim itinerary limit, a three-claim information limit and an information-only
  interpretation of some mixed trip requests lost requested topics. Day labels could
  count dinner as the only day-two activity. Rendering then deduplicated passages
  after day assignment, occasionally removing the only suggestion on a day.
- The verifier saw all selected passages together, permitting support to leak between
  citations. Verification is still fallible with isolated references. In a paired
  [component probe](../data/quality/usability/verifier_comparison/), both modes accepted
  unsupported “objective account” wording. Thinking mode took 4.254 versus 0.942 seconds
  for that claim, and 9.746 versus 0.692 seconds for the four-claim archaeology example,
  without changing either verdict. These two probes are not an accuracy study.

The [frozen acceptance cases](../data/quality/usability/cases.json) precede candidate
changes. Failed and incomplete candidates remain in the same evidence directory;
they are not substituted for successful final responses.

## Simpler lifecycle

| Stage | Before | Current implementation |
| --- | --- | --- |
| Analysis | Strict literal matching, optional-field failures could reject the request | One validated local interpretation; normalize currency aliases, disclose weekend/local-currency assumptions, discard unanchored optional values; retain price/provenance guards |
| Planning | Model-generated IDs, dependencies, cost selections; multiple specialized schemas and semantic repair rules | Python constructs typed tasks from validated intent/interests and requested topics; it supplies IDs, ordering, cost IDs and dependencies |
| Research | Trip-wide constraints, nested rewrite plus main evidence replanning | Separate sight/food/transport scopes; scope transport preferences; only the callable RAG subgraph owns bounded evidence rewriting |
| Budget replan | Model generates another plan and cost-ID selection | After an actual over-budget result and explicit authorization, remove optional items and recalculate independently |
| Context | Earlier research consumes the shared context first | Alternate accepted passages across research scopes; prefer the actual named listing over incidental mentions |
| Draft/verify | Narrow claim caps; pooled reference context; expensive thinking verifier | Up to twelve itinerary claims, three simple-information claims; each claim carries its own cited passage to a non-thinking verifier |
| Final answer | Rejected claims could leave an almost empty answer; model day labels | Preserve remaining accepted topic/place extracts, label unresolved topics, deduplicate before assigning sightseeing days; dining/transport remain separate |
| Interface | Independent requests could invite ambiguous short follow-ups | Explicit instructions to resend the original question with missing details; full-request retry guidance, no new conversation infrastructure |

The five main LangGraph nodes remain `analyze_request`, `plan_subtasks`,
`execute_tools`, `validate_results` and `generate_response`. The separate five-node
RAG graph still grades evidence and conditionally rewrites a query, at most once.
Intent, requested interests and RAG decisions use validated local model outputs.
The graph conditionally selects research, arithmetic, both, clarification or an
unsupported-destination response. Budget validation can route back to planning.
Plans, tool arguments/results, original requests, evidence provenance and actual
main/nested model-call accounting remain observable and request-local.

Removed responsibilities include the separate model planner call, three specialized
plan schemas and three task variants, model-generated dependency bookkeeping, transitive-dependency repair,
duplicated main evidence replanning and its no-progress exception path. The shared
call allowance and nested no-progress detection remain bounded safeguards.

## Facts, assumptions and unknown costs

Explicit trip overrides take precedence. Extracted counts must refer to their actual
roles: a duration cannot establish traveler count or a spending ceiling. Absent
ceiling, dates or traveler count do not block destination research. A plain weekend
can use two sightseeing days with disclosure; accommodation nights remain unknown.
Budapest local currency resolves to HUF; HUF, Ft, forints and Hungarian forints are
equivalent. A missing currency can default to local currency with disclosure.
The returned trip details record the provenance category of each optional field.

Monetary values still require a literal user price statement, complete numeric range,
explicit currency and unambiguous price units. Arithmetic remains in the independent
Decimal calculator. No current price, implicit exchange rate or missing cost is
invented. Unpriced weekend estimates expose accommodation, meals, admissions and
requested transport/taxi costs separately. If no item can be priced, the answer says
there is no priced subtotal rather than presenting zero as a trip estimate.
Historical listing prices remain source claims, not current offers or automatically
usable ticket categories. Useful research survives an incomplete budget.

Day grouping is a suggestion over sourced sightseeing passages, not a checked route,
opening-hours schedule or guarantee that the supplied days contain every requested
place. The visible coverage checklist tracks supplied material, not correctness.
Exact-extract fallbacks add no generated factual assertions and preserve attribution.

## Evaluation records

No 50-request benchmark was used during candidate iteration. Reviews assess supplied
answer texts against frozen criteria; they are not independently verified source-level
accuracy, human certification or a concurrent-user load test.

### Realistic acceptance and production interface

The [thirteen questions and verbatim answers](USABILITY_ACCEPTANCE.md) and
[reconciled review](../data/quality/usability/acceptance_reconciled.json) give
**9 pass / 4 partial / 0 fail**. The original all-pass basic coverage review remains
historical evidence, not the current answer-quality verdict. The four partials in
[quality notes](../data/quality/usability/acceptance_quality_notes.json) remain:
weekend/local/Ft add unsupported HUF-or-EUR food-price wording to an EUR-only
passage; f08 adds a district label unsupported by its own museum reference.
Duplicate National Museum records and noisy unselected admission rows also remain.

The rebuilt production image was validated through the actual Streamlit interface
at the isolated local port 18531, with fresh project-specific volumes, CPU embeddings
and the same pinned Qwen3 8B. Initialization and health passed. The existing
original CPU result was reused without another inference. After the CPU
local-currency request, only this validation project's Ollama container was recreated
with the existing NVIDIA override. No runtime edits or new image build intervened.

| Actual browser request | Model state | Request / backend seconds | Calls | Supplied answer and review |
| --- | --- | ---: | ---: | --- |
| [Original weekend](../data/quality/usability/production_cpu_original.json) | CPU, cold model and first app resource initialization | 628.783 / 617.814 | 6 | Parliament, Museum of Ethnography, St Stephen's Basilica, Andrássy Avenue; day two synagogue; Ildikó's goulash; transit/taxi; five unknown HUF cost categories. Useful but sparse second day, repeated caveats. |
| [Weekend + local currency](../data/quality/usability/production_cpu_local.json) | CPU, cold model again after expiry; cached app resources | 656.962 / 656.904 | 6 | Two sightseeing days, Lecsó and Ildikó's goulash, transit/taxi, unknown HUF budget. Partial: Card passage lists ticket/pass/Card alternatives but answer says Card includes tickets/passes; taxi change-currency advice becomes payment advice. |
| [Original weekend](../data/quality/usability/production_gpu_original.json) | GPU, cold model and initial GPU setup; cached app resources | 73.314 / 73.259 | 6 | Both days and every requested topic; partial for the same unsupported food-price currency qualification as acceptance. |
| [Weekend + local currency](../data/quality/usability/production_gpu_local.json) | GPU, warm | 16.420 / 16.364 | 6 | Both days, named goulash restaurants, transit/taxi and HUF unknown categories; same food-price currency partial. |
| [Exact hotel regression](../data/quality/usability/production_gpu_hotel.json) | GPU, warm | 2.176 / 2.124 | 1 | 40 EUR per group per day × 2 = 80 EUR against 100 EUR, enumerated assumptions only; pass. |

Every weekend answer explicitly says no priced subtotal is available. Accommodation,
meals, admissions, public transport and taxi costs remain unresolved; historical EUR
food examples are neither converted nor included in an HUF total. Missing traveler
count and ceiling do not block research. Both sightseeing days are suggestions,
not verified opening-hours routes. Taxi advice remains a historical source claim.
These runs establish recovery and useful coverage; they do not establish perfect
grounding, current advice, complete travel cost or repeated-run reliability.

The [budget/source view record](../data/quality/usability/production_gpu_ui_views.json)
confirms “Not priced” minimum/maximum, absent ceiling, all five unresolved categories,
revision links, exact passages, contributor attribution and CC BY-SA 4.0 links.
Changing tabs and expanding details did not add inference: GPU logs contain exactly
13 calls (6 + 6 + 1). Independent-request guidance tells users to resend the original
question with missing details; no conversation infrastructure was added.

CPU [phase timings](../data/quality/usability/production_cpu_timings_complete.log)
show roughly 53–62 prompt tokens/s and 3.2–3.8 generated tokens/s on the original
request. Its six prompt phases total about 254 seconds and generation about 355
seconds, excluding loading/HTTP overhead. Drafting alone takes 262.511 seconds;
verification takes 103.470 seconds. These are measured CPU limitations, not a timeout
or model-validation failure. No warm complete-weekend CPU repeat was performed.

GPU [timings](../data/quality/usability/production_gpu_timings.log) confirm 37/37
layers offloaded. The cold first analyzer HTTP call took 57.06 seconds; reported
prompt/generation phases were 23.141/8.912 seconds, with loading and other overhead
outside those phases. Later calls run much faster. Cold GPU setup is not included
in the warm benchmark or presented as warm performance.

A CPU [spot sample](../data/quality/usability/production_cpu_resources.json) showed
9.145 GiB model-container RAM, 560.9 MiB app RAM and 1259.11% model-container CPU.
CPU model residency reported 7,904,417,546 bytes and zero VRAM. The GPU
[spot sample](../data/quality/usability/production_gpu_resources.json) reported
7,411,114,966 bytes model VRAM; the RTX 3080 10 GB device showed 9038 MiB total used,
77% utilization and 274.64 W at that instant. Device usage includes desktop/driver
overhead. These spot values are not peaks or energy measurements.

### Runtime freeze and regression review

[Runtime freeze](../data/quality/usability/runtime_freeze.json) follows successful
production recovery/topic coverage with the citation partials retained. Production
source, inference configuration and Streamlit entrypoint match the measured tree.
No runtime edits were made during the resumed validation. Isolated production app
and model services were stopped before final development-GPU measurements; their
volumes and evidence were retained. No concurrent model workload was launched.

The [final checks](../data/quality/usability/checks_final.json) passed: **407 tests in
8.82 seconds**, Ruff, formatting (91 files) and mypy (64 source files). The
[coverage audit](USABILITY_TEST_COVERAGE.md) accounts explicitly for six removed
planner-era tests. Two direct checks were restored for retained cache accounting/
trace reuse and constructed dependencies/cost IDs. The other safety guarantees
remain in authorization, monetary, bounded-execution, grounding and UI tests.
Tests were not removed to obtain a green suite; obsolete model-output fixtures were
changed to reflect removal of the model planner call.

### Original functional suite and repeated holdout

The [final answer packet](USABILITY_FINAL_ANSWERS.md) includes all 23 actual questions,
unchanged criteria and verbatim answers. Its [structured review](../data/quality/usability/final_answer_review.json)
includes full individual reference passages, budgets and deterministic checks.

| Suite on frozen runtime | Automatic checks | Supplied-answer inspection |
| --- | --- | --- |
| Original 15 functional cases | 15/15 pass | 10 pass / 5 partial / 0 fail |
| Existing eight holdout cases | 7/8 pass; h06 fails tool selection | 5 pass / 1 partial / 2 fail |

Functional partials are f01 (construction/opening conflation and unqualified bridge
superlative), f02 (bath/mosaics details in the wrong individual reference), f08
(museum district mismatch), f10 (a rental extract intrudes into a free-only answer)
and f12 (Fisherman's Bastion free-access scope). f06 now supplies every day with
several distinct places but repeats National Museum and exposes conflicting corpus
district headings. f05 supplies named goulash restaurants, but fails to repeat the
attached Edeni Vegan source's temporary-closure note; generic availability caveats
are less useful than that specific source warning. Correct deterministic budgets
remain 202–238 EUR (f07), 130 EUR known with unknown admissions (f08), 200 then
authorized 140 EUR (f09), and 110 EUR known with unknown activity (f15).

The new holdout h02 **fails**: a Metro-section passage about lines 2 and 4 meeting at
Keleti is rewritten as tram line 2, while a general transport passage acquires an
unsupported Danube-sightseeing assertion. The verifier accepts both and every
automatic integrity check passes. The recorded tool input proves that topic
construction replaced the specific tram-line question with “Budapest public
transport metro tickets validation”; grading then declares that metro material
sufficient. The simple topic template loses a specific requested subject here.
h06 **fails** by replying only “Specify a travel
question or a calculation on explicit prices.” It neither searches nor explains
that historical sources cannot guarantee a table tonight. Its analyzer chooses
`clarification`, marks `requires_live_data=false` and supplies no clarification field.
The nonessential clarification is cleared but the clarification intent remains,
leading to the generic response. h08 is **partial**:
the Ottoman tomb history is useful, but an added “key point of access” visiting
assertion exceeds its own Margaret Bridge proximity passage. h04 now supplies
both days with bath-history/architecture ideas; its bath coverage is archaeological,
not a modern operating-spa recommendation.

The historical holdout's h04 day-coverage failure recovers, h06 remains a failure,
and h02 introduces a different factual failure. The new 5/1/2 result is not substituted
for the preserved 6/2 result. These queries were previously used in diagnostics;
neither run is a pristine generalization test or independent accuracy estimate.
No runtime tuning or criterion changes followed this final holdout.

### One final sequential performance run

The [final raw run](../data/evaluation/usability_final/) uses the original fixed
50-request order, one reused service, Qwen3 8B and the unchanged corpus/index on the
RTX 3080 10 GB. It follows one f01 warmup and the original 15 functional cases.
Initialization was 4.929 seconds, warmup 6.795 seconds and the functional sequence
93.920 seconds; all are excluded from the **292.327-second** benchmark. The model
was already resident from the preceding holdout. This is warm sequential testing,
not concurrent-user load or a cold-start test. Exactly one 50-request run was made
for this frozen usability runtime; candidate iteration used the smaller suite.

| Metric | Preceding analyzer revision | Frozen usability revision |
| --- | ---: | ---: |
| Mean / median | 10.762 / 10.965 s | 5.845 / 5.686 s |
| p95 / maximum | 26.719 / 28.685 s | 18.359 / 18.526 s |
| Throughput | 0.092899 requests/s | 0.171041 requests/s |
| Model calls | 208 | 147 |
| Input / output tokens | 337,378 / 43,312 | 281,432 / 25,187 |
| Terminal workflow errors | 0 / 50 | 0 / 50 |

The [measurement analysis](../data/quality/usability/measurement_analysis.json)
reproduces summaries and comparisons: mean **45.69% lower**, p95 **31.29% lower**,
throughput **84.11% higher**, calls **29.33% fewer**, input tokens **16.58% fewer**
and output tokens **41.85% fewer** than the preceding analyzer revision. Against
Phase 9 quality-final, mean/p95 are 50.77%/45.89% lower. Against the original baseline,
mean is 8.90% lower and p95 43.21% lower, but median is **46.53% higher** and input
tokens **40.34% higher**. Against the earlier bounded implementation, p95 is **1.97%
higher**. The original baseline's terminal errors and different answer behaviour
also limit simplistic speed comparisons. No universal speedup or accuracy gain is claimed.

Workflow statuses are **11 completed, 33 partial, 3 needs clarification and
3 unsupported destination**. There are four authorized budget replans, zero nested
retrieval retries, and at most five model calls in any benchmark request. All 50
automatic checks pass; this does not turn them into 50 reviewed correct answers.
The separate 15-case answer review above is stricter and still has five partials.
No full independent semantic review or source refresh was performed for all repeated
benchmark answers.

Ollama's reported benchmark phases sum to **11.607 s prompt processing**,
**252.703 s generation**, **0.137 s loading** and **290.749 s total call duration**.
Total includes additional server overhead beyond those component fields. Generation
averages about 99.7 reported output tokens/s across calls. The main response node
takes 177.631 seconds, about **60.8%** of recorded request time; analysis takes
66.490 seconds and tool execution 47.978 seconds. Planning totals only 0.002 seconds.
Node times include their nested work and must not be added again to model phases.
The bottleneck remains generated response/verification tokens rather than Python
task construction or vector search. Further optional proposals are compacting
repeated prompt metadata without dropping topics, and deduplicating place identities
across corpus records before assigning days; neither is implemented here.

The existing two-second resource sampler collected **196 samples** across warmup,
functional and benchmark execution. Evaluating-process peak RSS was **725.86 MiB**;
app-container cgroup memory ranged **1064.32–1404.15 MiB**. Reported model residency
was **7,411,114,966 bytes VRAM** throughout. These are process/container observations,
not whole-host RAM or model-container CPU/RAM peaks. Production GPU power/utilization
above are separate spot samples. Hardware has 32 GB physical RAM; the observed Docker
VM/container memory ceiling was about 15.5 GiB. No global Docker settings changed.
The preceding analyzer run sampled 736.51 MiB process peak RSS and 1376.01 MiB maximum
app cgroup memory, with the same model VRAM residency. The small RAM differences
and different sampling windows do not establish a memory optimization.

### Integrity, publication inventory and scoped privacy review

The [integrity record](../data/quality/usability/integrity.json) confirms final
functional/holdout source and configuration hashes match the production image and
runtime freeze. It reproduces source excerpts, calculator results, request order,
trace order, actual main/nested calls and summaries. **All 334 historical data files**
from the preceding publication inventory remain byte-identical, including the
original criteria, attributed snapshots, active index and earlier failed results.
Model pins, dependency lockfile, retrieval configuration and third-party terms are
unchanged. Only the previously documented verifier-thinking setting changed in
this usability revision; no source/configuration edits followed its freeze.

The refreshed [publication inventory](../data/quality/usability/publication.json)
includes tracked and untracked eligible source, documentation, attributed data,
active index and evaluation evidence. It excludes Git internals, environments,
model weights, caches, private environment files and production volumes. The payload
is about **104.2 MB** excluding the inventory itself; the largest file remains
9,788,469-byte active chunk metadata, below the per-file publication limit.
The final inventory supplies exact counts and hashes after documentation updates.

Strict UTF-8 decoding and **512 local Markdown file/anchor checks** pass. Narrow credential/
private-key scans find no matches or personal filesystem-path references in eligible
files. A separate inspection of usability JSON/log evidence finds no private-reasoning
fields or think tags; captured analyzer output is public structured JSON. No private
environment/secrets files are present in the publication scope. Public venue names,
addresses, phone numbers and source contributor attribution are intentional corpus
content. This is a scoped repository review, not exhaustive secret, privacy, license
or vulnerability certification. No unrelated repository or corporate resource was
accessed.

### Remaining quality limits and readiness

The exact blocking analyzer failure is repaired, mixed travel requests preserve
their interests, budget unknowns remain honest, and task construction is easier to
explain without another model-generated dependency graph. Both explicit five-node
graphs, autonomous validated local decisions, conditional routing, state, two tools,
local inference, attributed corpus and reproducible Streamlit/Docker deployment remain.
No new dependency or model was introduced. The limited verifier probe supports
removing expensive reasoning for those examples; it does not prove Qwen3 8B sufficient
for every grounding decision or justify a replacement model without comparison.

This is reviewable assessment material with disclosed failures, not a fully reliable
travel service. Claim verification still accepts entity/citation mistakes, inherited
source conflicts and overbroad qualifiers. Exact-extract fallback can introduce
irrelevant material. Itineraries are varied suggestions rather than optimized daily
routes, historical taxi/restaurant advice can be stale, and complete trip costs
usually require explicit price assumptions. GPU warm responses are usable on the
tested hardware; CPU multi-topic latency is unsuitable for interactive use. No
current-price, availability, booking, production-hardening or independent accuracy
claim is made. The runtime remains frozen after validation, including these failures.

## Preserved evidence and licensing

The Phase 9 provisional **14 pass / 1 partial / 0 fail**, the separate stricter
**12 pass / 3 partial / 0 fail** supplied-answer review and historical holdout
**6 pass / 2 fail** remain unchanged. The stricter partial cases are f01 (overbroad
first-permanent-bridge wording), f02 (individual claim-to-citation alignment) and
f12 (free access versus potentially paid areas at Fisherman's Bastion). Holdout
queries had appeared in retrieval diagnostics; eight provisional reviews do not
establish 75% real-world accuracy. New evaluations do not overwrite those records.

No dependencies, model weights, source revisions or evaluation criteria changed.
Application code has no separate permissive open-source license for this assessment.
Wikivoyage CC BY-SA 4.0 attribution, dependency licenses and
[third-party notices](../THIRD_PARTY_NOTICES.md) remain unchanged.
