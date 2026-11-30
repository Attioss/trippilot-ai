# Nightly pricing and pending clarification validation

This focused revision adds accommodation-night arithmetic and bounded continuation
of an outstanding clarification. The two five-node graphs, tools, grounding,
conditional routing and execution limits remain intact. No dependency, model,
source revision, inference setting or assessment criterion changed in this revision.

## Proven causes and changes

The [preserved real failure](../data/quality/nightly_continuation/before/nightly_exact.json)
contains two Pydantic-valid analyzer decisions for the supplied hotel request.
The schema could represent day or one-time rates, but not night rates or a separate
accommodation-night count. The model therefore selected `per_group_day` for the
explicit nightly hotel price. Semantic anchoring rejected that mismatch and the
repair repeated it. The clarification fallback asked for information already given;
neither knowledge nor arithmetic ran. This was a representational/validation defect,
not evidence that the original request lacked a price basis.

[Price-basis interpretation](../src/trip_pilot/agent/price_basis.py),
[analysis validation](../src/trip_pilot/agent/planning.py) and the
[calculator](../src/trip_pilot/agent/budget.py) now support per-person/group nightly
rates with an independent explicit `nights` count. Sightseeing days never fill an
absent night count. Clear literal wording corrects a model's optional unit field;
ambiguous or contradictory wording remains unresolved. Unambiguous English comma
grouping anchors `30,000` to the canonical monetary value without accepting ambiguous
formats such as `1,00`. One-time costs and comma-grouped budget ceilings also retain
their explicit meanings. The calculator computes the remainder independently and
qualifies it as money left after enumerated known costs only.

Previously the UI deliberately treated every message as independent. It retained a
transcript but no pending original request, so “for 2 person/night” reached analysis
without the hotel or trip context. [Session state](../src/trip_pilot/ui/state.py) now
retains the original request, clarification target and structured context. The next
message adds a typed, scoped reply; completed transcripts never become model context.
This adds no model stage. A reply executes the existing workflow with its clarified
request. At most three replies of 600 characters are retained. Ambiguous alternatives
or contradictory bases require clarification or an explicit “Correction: …”; changed
monetary amounts/currencies require cancellation and a new request. No changed price
is silently selected. Clear replies such as “two” can answer the specifically asked
duration or night-count question.

Successful completion and cancellation clear pending state. The visible cancel/start
new-request button and New conversation action support unrelated requests. State is
session-local, and submissions are consumed before inference so rerenders cannot replay
them. A supplied total attraction-ticket assumption also prevents unrelated historical
listing prices from being appended on top of that same budget category; missing-cost
behaviour for requests without that assumption remains covered.

## Rebuilt production GPU interface

The [targeted criteria](../data/quality/nightly_continuation/production_criteria.json)
precede validation of the rebuilt production image. Testing reused only this
repository's isolated production project and existing model/data volumes, at the
local validation port. It did not validate a fresh download again. Qwen3 8B used
37/37 GPU-offloaded layers; embeddings remained CPU-only. No concurrent model
workload was launched. The development model was unloaded before production work;
production app/model services were stopped before final development evaluation.

| Actual production interaction | Request / backend seconds | Model calls | Targeted result |
| --- | ---: | ---: | --- |
| [Exact fully specified request](../data/quality/nightly_continuation/production_exact.json) | 38.552 / 27.858 | 6 | Both tools; correct five rows, total and remainder; two sourced sightseeing days, goulash and transit |
| Hotel line made genuinely ambiguous: `Hotel: 30,000 HUF for two nights.` | 10.511 / 10.460 | 2 | Specific hotel price-basis clarification and visible pending state |
| [Natural reply: `for 2 person/night`](../data/quality/nightly_continuation/production_continuation.json) | 22.276 / 22.220 | 6 | Original trip and all five costs retained; two-person group/night interpretation; correct total/remainder; pending state cleared |
| [Cancel and unrelated House of Terror question](../data/quality/nightly_continuation/production_session_controls.json) | 7.619 / 7.566 for museum request | 4 | Cancellation clears pending state; no old trip or hotel budget enters the new answer |

The exact original request and verbatim visible answers are preserved in these
browser records. The expected deterministic calculation is:

| Supplied assumption | Calculation | HUF |
| --- | --- | ---: |
| Hotel | 30,000 per group/night × 2 nights | 60,000 |
| Food | 12,000 per person/day × 2 people × 2 days | 48,000 |
| Public transportation | 5,000 per person, once × 2 people | 10,000 |
| Taxi | 15,000 per group, once | 15,000 |
| Attraction tickets | 10,000 per person, once × 2 people | 20,000 |
| Total | Sum of the five assumptions | **153,000** |
| Remaining after known costs | 180,000 − 153,000 | **27,000** |

Both actual browser answers match every row. Supplied prices remain assumptions,
not current offers. Research supplies Castle Hill/Belváros, historical buildings,
named Lecsó and Ildikó goulash restaurants, underground information and a labelled
historical taxi extract. The exact answer also includes the National Museum. The
second day relies on peripheral Kőbánya/Óbuda selections rather than a strong main-
attractions route, and restaurant weekend opening suitability is unverified. The
continued answer also carries its resolved clarification question into an unresolved
constraint warning. These are **partial itinerary/answer quality findings**, not
blanket PASS verdicts. The unrelated museum answer additionally retains unsupported
“objective documentation” wording and a misspelled avenue. No broad quality claim
is inferred from the targeted arithmetic and continuation recovery.

[Timing logs](../data/quality/nightly_continuation/production_gpu_timings.log) contain
exactly 18 chat calls: 6 + 2 + 6 + 0 for an independent ambiguous pronoun question +
4 for the unrelated museum question. Detail expansion, budget-tab changes, cancellation
and a fresh browser session add no inference. The fresh session has no prior messages
or pending request. Initial exact-request timing includes cold model loading and first
app resources; it is not a warm latency measurement. The continuation is warm. No new
CPU measurement was made for this focused revision; earlier CPU figures apply to their
recorded runtime only.

## Regression coverage and measurement applicability

[Final offline checks](../data/quality/nightly_continuation/checks_final.json):
**421 tests pass in 9.18 seconds**, Ruff clean, 93 files formatting-clean and mypy
clean across 65 source files. All checks run in the original development app container
as `vscode`, with mocked inference and no network in unit tests.

[Targeted regressions](../tests/test_nightly_continuation.py) cover the actual request,
group/person nightly arithmetic, night counts independent of five sightseeing days,
missing nights, grouped/ambiguous prices, preserved costs/constraints, natural replies,
explicit corrections, zero-inference rejection of changed amounts/contradictory bases,
bounded state, session isolation, cancellation and at-most-once processing. Actual
[Streamlit AppTests](../tests/test_streamlit_ui.py) exercise pending replies, rerenders
and cancellation. No test was deleted for this fix. The old rejection of valid
`1,000 EUR` is replaced with rejection of genuinely ambiguous `1,00 EUR`, with positive
grouping coverage. The old wrong-model-unit test now verifies correction to the literal
per-person/day basis and exact 40–60 result; invented amounts/currencies and unauthorized
optional omission remain rejected. The earlier
[planner-test accounting](USABILITY_TEST_COVERAGE.md) remains applicable and preserved.

Runtime prompts, schemas, analysis and arithmetic changed, so the earlier 5.845-second
mean benchmark cannot measure this revision. The accepted runtime is
[frozen by hashes](../data/quality/nightly_continuation/runtime_freeze.json), and the
original 15 cases, existing eight holdout cases and one fixed sequential 50-request
benchmark are repeated in new output directories. Historical records and original
criteria are never overwritten. Measurements and supplied-answer review follow below.

## Final evaluation on the frozen runtime

The [verbatim answer packet](NIGHTLY_FINAL_ANSWERS.md) and
[individual structured review](../data/quality/nightly_continuation/final_answer_review.json)
retain actual questions, unchanged criteria, complete answers and each claim's own
excerpt. Reviews assess these supplied texts and criteria, not independent source-level
accuracy or human certification. No tuning followed the final evaluations.

| Suite | Automatic checks | Supplied-answer review |
| --- | --- | --- |
| Original 15 functional cases | 15/15 pass | **10 pass / 5 partial / 0 fail** |
| Existing eight holdout cases | 7/8 pass; h06 tool selection fails | **5 pass / 1 partial / 2 fail** |
| Fixed 50 sequential requests | 50/50 pass; no terminal errors | Not 50 independently reviewed correct answers |

Functional partials remain f01 (construction/opening conflation and broad bridge
superlative), f02 (bath/mosaic detail assigned to the wrong individual reference),
f08 (museum district contradicts its own reference), f10 (rental extract intrudes into
a free-only answer) and f12 (Fisherman's Bastion free-access scope). f06 supplies varied
suggestions for all three days, but repeats National Museum records and inherited
conflicting district headings. f05 meets the named-goulash criterion but omits its
Edeni Vegan source's specific temporary-closure warning. Neither of these limitations
is hidden by a pass on the narrower frozen criterion.

The holdout again fails h02: metro line 2/4 evidence is rewritten as tram line 2,
and a general transport source acquires unsupported Danube-sightseeing wording. h06
again returns only a generic clarification instead of research and an explicit live-
availability limitation. h08 remains partial for unsupported “key point of access”
wording. The remaining five meet their supplied criteria. These are known remaining
model/topic-selection weaknesses outside the two targeted repairs. No new runtime
tuning was undertaken after observing them.

The [new raw run](../data/evaluation/nightly_continuation_final/) uses the original
fixed workload/order and one reused development service on the RTX 3080 10 GB, with
the same model/corpus/index. The model was resident after the holdout. Initialization
**5.150 s**, warmup **6.707 s** and the 15-case functional sequence **97.799 s** are
excluded from the **301.455 s** benchmark. Exactly one 50-request run was made for
this frozen revision. This is warm sequential testing, not concurrent-user load.

| Metric | Preceding usability runtime | Nightly/continuation runtime |
| --- | ---: | ---: |
| Mean / median | 5.845 / 5.686 s | **6.027 / 5.920 s** |
| p95 / maximum | 18.359 / 18.526 s | **18.969 / 19.791 s** |
| Throughput | 0.171041 requests/s | **0.165862 requests/s** |
| Model calls | 147 | **147** |
| Input / output tokens | 281,432 / 25,187 | **289,792 / 24,772** |
| Terminal errors | 0/50 | **0/50** |

[Reproduced comparisons](../data/quality/nightly_continuation/measurement_analysis.json)
show mean **3.12% higher**, p95 **3.32% higher**, throughput **3.03% lower**, input
tokens **2.97% higher** and output tokens **1.65% lower**. Model calls are unchanged.
This is a usability repair with a small measured latency cost, not a speed optimization;
a single run does not establish statistical significance. Workload statuses are
11 completed, 33 partial, 3 needs clarification and 3 unsupported destination. Four
authorized budget replans, zero nested retries and at most five calls per request
remain bounded. Known arithmetic remains 202–238 EUR (f07), 130 EUR plus unknown
admissions (f08), 200 then authorized 140 EUR (f09), and 110 EUR plus unknown activity
(f15). Remaining amounts are explicitly after known costs only.

Reported model phases total **11.883 s prompt processing**, **259.135 s generation**,
**0.155 s loading** and **299.670 s total call duration**; total includes other server
overhead, so component phases do not exhaust it. Generation remains the main cost.
The initial production analyzer HTTP call was 9.97 s, with 0.587 s prompt processing
and 5.002 s generation; the balance includes loading and server overhead, which these
browser logs do not separate precisely. The full 38.552 s initial UI duration also
includes first app resources. These are separate from warm benchmark measurements.

The two-second sampler retained **202 samples** across warmup, functional and benchmark
execution. App-process peak RSS was **734.98 MiB** and app-cgroup memory ranged
**1254.28–1504.22 MiB**. Ollama reported **7,411,114,966 bytes VRAM** model residency.
These are not whole-host peaks or model-container CPU/RAM peak measurements. Against
the preceding 725.86 MiB process / 1404.15 MiB maximum app-cgroup sample, the observed
RAM values are higher; different cache state and sampling windows limit interpretation.
No memory optimization or energy-consumption claim is made. Hardware and Docker memory
settings were not changed.

## Integrity and publication scope

The [integrity audit](../data/quality/nightly_continuation/integrity.json) confirms
that measured source/configuration hashes match the rebuilt production image and
the runtime freeze. No runtime edits followed acceptance. Inference configuration,
retrieval configuration and dependency-lock hashes also match the preceding production
revision. Source excerpts, citation IDs, deterministic arithmetic, original request
order, main/nested traces, call totals and saved summaries reproduce. All **440
historical data files** in the preceding publication inventory remain byte-identical.
Original criteria, failed responses and raw evaluations are preserved.

The refreshed [publication inventory](../data/quality/nightly_continuation/publication.json)
covers eligible tracked/untracked source, documentation, attributed corpus, active
index and evaluation evidence: approximately **113.3 MB**, with the largest file
still **9,788,469 bytes**. It excludes Git internals, environments, model weights,
caches, private environment files and production volumes. Exact counts/hashes are
in the inventory. Strict UTF-8 decoding and all local Markdown file/anchor checks
pass. Narrow credential/private-key patterns and personal filesystem-path scans
have no findings. A separate [new-evidence check](../data/quality/nightly_continuation/evidence_privacy_review.json)
finds no nonempty private-reasoning fields or think tags. Public structured analyzer
decisions and intentional public venue contacts remain. This is a scoped review,
not exhaustive security, privacy or license certification.

The targeted blockers are repaired and the submission is reviewable with disclosed
answer-quality failures. It is not a fully reliable travel service. No staging,
commit, merge or push was performed. Only the original repository and its own isolated
validation resources were used; the separate review clone and unrelated projects were
not modified.

## Preserved evidence and limitations

The preceding [usability report](USABILITY_REVIEW.md), its 13 actual answers and
reconciled **9 pass / 4 partial / 0 fail** remain historical evidence. Its four partial
findings in [quality notes](../data/quality/usability/acceptance_quality_notes.json)
remain unchanged. Original Phase 9 **14 pass / 1 partial / 0 fail**, separate stricter
**12 pass / 3 partial / 0 fail** and historical holdout **6 pass / 2 fail** are preserved.
Those answer reviews assess supplied texts and criteria; none establishes independently
verified source-level accuracy or human certification. Previously used holdout questions
are not a pristine generalization test.

No current price, booking, route feasibility, public-hosting or independent accuracy
claim is made. Grounding can still accept unsupported qualifiers, entity/citation
mistakes and inherited source conflicts. Clarification continuation is deliberately
bounded to one pending request, requires explicit cancellation before an unrelated
request, and may still need clearer user wording when the price basis is genuinely
ambiguous. English/Budapest remains the supported scope.

Application code receives no separate permissive open-source license for this
assessment. Existing Wikivoyage CC BY-SA 4.0 attribution, dependency licenses and
[third-party notices](../THIRD_PARTY_NOTICES.md) remain unchanged.
