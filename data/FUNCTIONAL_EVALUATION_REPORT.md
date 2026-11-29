# Phases 6–7: functional evaluation

Evaluated on 2026-11-29 using the real local Qwen3:8b service and the unchanged English Budapest corpus. Python, tests and inference ran in the existing app container as `vscode`. No corpus refresh, index rebuild, model substitution, UI redesign, Docker change, commit or push was performed.

## Protocol and acceptance criteria

[cases.json](evaluation/cases.json) defines **15 questions, expected tool/routing/arithmetic outcomes and semantic acceptance criteria before any execution**. Thirteen questions are new; two are regressions (optional-spa replanning and free Margaret Island activities). Its SHA-256 remains `78e9812144a6d822152bded5b39b158cb7261cadfea3aa05cb9da6faa212feeb`, matching every saved run. Criteria were not relaxed after failures.

Each run uses one service, an excluded warmup, these 15 functional requests, then the fixed 50-request sequential benchmark. The user executed the original baseline command during an approval-service outage; its completed artifacts were verified rather than rerun. Baseline integrity checks cover all 66 records including warmup: order, exact requests, summary reproduction, original-question preservation, index-backed evidence/citations, calculator reproduction and main/nested call accounting. [Baseline hashes](evaluation/baseline_integrity.json) preserve the original bytes outside that directory.

Automated assertions verify selected tools, exact quotes and complete source metadata against the active index, ordered traces, reproduced Decimal arithmetic, expected totals/statuses, unknown/null prices, budget history, replan bounds, requested day coverage and zero-call preflight paths. These establish integrity and some task requirements; they do **not** establish source truth, relevance or complete constraint compliance. Free-activity suitability, uncertainty, thematic relevance and factual completeness receive explicit source-and-rubric inspection.

**Review qualification:** [the predefined policy](evaluation/cases.json) requires human evidence review for certified acceptance. No independent human review was performed. The pass/partial/fail judgments below are **provisional coding-assistant inspections of recorded evidence**, not Qwen self-evaluation, independent ground truth or an accuracy estimate. Every machine-readable review has `certified_acceptance=false`. Human sign-off remains pending. Source facts and current prices/opening/availability were not externally refreshed.

## Results by question

Pass means the recorded answer satisfies the inspected criteria; partial means useful safe coverage with important gaps; fail means no useful answer to an answerable request or a materially incorrect execution. Workflow `completed` and reviewed `pass` are separate fields.

| ID | Request / principal acceptance requirement | Baseline review | Final review | Actual final observation |
| --- | --- | --- | --- | --- |
| f01 | Chain Bridge historical significance; relevant revision-cited facts | Fail | Pass | Exact history excerpts, including 1849, survive individually rejected altered selections. Workflow remains partial. |
| f02 | Roman mosaics or ancient baths; no unrelated modern-spa substitution | Partial | Partial | Thermae Maiores Roman fortress baths are relevant; Hungaria public bath remains an irrelevant addition despite completed status. |
| f03 | House of Terror and twentieth-century history | Pass | Pass | Exact Nazi/communist police, prison and museum-subject excerpts with attribution and historical limitations. |
| f04 | Where/when to validate a metro single ticket | Fail | Partial | Retrieves instead of demanding a station. Before-ride and escalator-inspection quotes help, but validator location/procedure is incomplete. |
| f05 | Named restaurant explicitly mentioning goulash; availability unverified | Pass | Pass | Lecsó Fast Food Restaurant is supported by an explicit goulash quotation. Partial workflow status does not invalidate this answer. |
| f06 | Three-day museums/architecture itinerary; evidence each day; no invented travel times | Fail | Partial | All three days have citations, but day three is generic district prose. Model invents a need for price details and uses its allowance replanning. |
| f07 | Three travelers, two days; hotel 65/group/day, meals 12–18/person/day | Pass | Pass | Budget only: 130 + 72–108 = **202–238 EUR**, within the supplied 260 EUR ceiling for stated items. |
| f08 | Two-day Roman/museum itinerary plus supplied budget; unknown admissions preserved | Partial | Pass | Both tools execute; two suggested days, six exact citations; **130 EUR** known subtotal and seven unresolved source cost candidates. No complete-trip affordability claim. |
| f09 | Initial 200 EUR exceeds 150; remove only authorized optional spa and recompute | Pass | Pass | Actual calculate → validate → replan → calculate gives **200 → 140 EUR**. Mandatory hotel/meals remain. |
| f10 | Free outdoor Margaret Island attractions; explicit free evidence only | Fail | Partial | One exact Öko Playground excerpt establishes free pricing and island location. Other altered selections are rejected; variety remains thin. |
| f11 | Exact current concert price and adjacent seats on 1 June 2030 | Partial | Partial | Historical tariffs are cited but seat/current-price constraints remain unconfirmed. No invented booking; generic venue prices are verbose and insufficient. |
| f12 | Explicitly free viewpoints; no paid or assumed-free substitutes | Partial | Partial | No qualifying viewpoint found. Explicit evidence limitation and free constraint preserved; safe refusal is incomplete coverage. |
| f13 | “Where is it?” needs a place/activity referent | Pass | Pass | Immediate clarification, no model or tool calls. |
| f14 | Prague museums with explicit unsupported destination | Pass | Pass | Budapest-only coverage disclosed, no model/tool calls, no substituted Prague facts. |
| f15 | Hotel 55/group/day for two days plus unknown one-time activity | Pass | **Fail** | **Unresolved regression:** model requests retrieval for an unnamed activity and attaches cost IDs to a knowledge task. Validation rejects it; the formerly correct 110 EUR partial calculation is lost. |

| Run | Provisional pass | Partial | Fail | All predefined deterministic checks passed |
| --- | ---: | ---: | ---: | ---: |
| Original baseline | 7 | 4 | 4 | 9/15 |
| First optimization trial | 8 | 4 | 3 | 11/15 |
| Corrected final run | 8 | 6 | 1 | 14/15 |

Aggregate review changes: pass **+1** (+14.3% relative count), partial **+2** (+50%), fail **−3** (−75%). These are counts in this small inspected set, not population accuracy. The first trial improved bridge handling but regressed f08 and f15. The corrected run recovered f08; f15 remains a regression. f04/f06/f10 improve from fail to partial, not to full success. f02/f11/f12 remain partial.

Full questions, original rubrics, failed assertions, explanations, exact citations, tool selections, arithmetic, latency and call counts are in [functional_reviews.json](evaluation/functional_reviews.json), with explicit [review notes](evaluation/review_notes.json). Complete raw state/traces are preserved separately: [baseline](evaluation/baseline/functional.jsonl), [unsuccessful trial](evaluation/optimized/functional.jsonl), [final](evaluation/optimized_final/functional.jsonl).

## Model errors and behavioral fixes

The baseline f01 failure was **response exactness**, not retrieval or JSON availability. A selected 598-character quotation ended in `It became a symbol of advance,` where the source continues `advancement`. Two other selected quotations were exact. Whole-selection validation discarded all three. Validation now partitions selections: altered/unknown-ID/out-of-day excerpts are rejected, exact companions remain, and the response becomes partial with a disclosure. No fuzzy quote matching, paraphrase repair or fabricated replacement is accepted. A wholly invalid selection still fails closed.

Baseline f10 repeated overlapping retrieval and free-admission guard overrides, then expanded into four near-synonym tasks. Its three benchmark requests used 19/13/13 calls and **113.374 seconds**, **35.34%** of summed request time. Later model/selection failures suppressed useful earlier evidence. The first trial capped calls but still produced invalid grades on f08. Historical failure envelopes did not retain enough information to distinguish every invalid-grade cause; no exact parser/truncation cause is asserted for those records.

The corrected grader uses short per-call IDs (`c1`, `c2`, …), maps them exactly back to full chunk IDs, records the mapping/raw/effective grades and rejects unknown IDs. This reduces long-hash copying without changing corpus IDs, evidence text, similarity scores, model limits or attribution. Available token metrics now survive malformed-output errors; no raw messages or hidden reasoning are stored. Earlier accepted bounded evidence survives a later tool failure. Main analysis declares a typed missing-input field; the guard only pauses for a field that is actually required/absent. A nonexistent need for a metro station no longer prevents retrieval. Missing source constraints are treated as evidence insufficiency rather than proof of missing user input.

Prompt revisions distinguish requested itineraries from calculation durations, clarify that unknown costs remain unknown, and discourage invented practical-detail/synonym subtasks. These prompt changes are **behavioral fixes**, separate from the request-wide allowance and progress controls described in [PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md). Prompt changes did not fully succeed: f15 still selects the wrong path, and the planner/grader still invent price requirements or overplan. All original guards remain; invalid plans are not silently executed or rewritten into purported successes.

## Reproduction and checks

All commands run from the repository root:

```powershell
docker compose exec -T -u vscode app uv run python -m trip_pilot.assessment.runner --profile optimized --output data/evaluation/new_run
docker compose exec -T -u vscode app uv run python -m trip_pilot.assessment.audit data/evaluation/new_run data/evaluation/new_run_integrity.json
docker compose exec -T -u vscode app uv run python -m trip_pilot.assessment.review
```

The runner refuses existing output directories and preserves each raw row immediately. No hidden retries or mock success substitutions occur. The review command renders **the supplied explicit notes**, never generates a semantic label or calls a judge model. A fresh run requires inspecting its answers and adding separate notes; old notes are not independent certification of future answers. See the performance report for all final test/check results and exact benchmark commands.

## Limits

English Budapest only. Community source claims can be stale, contradictory or irrelevant. Exact citations do not establish current truth, suitability, geography or route/date feasibility. A valid budget covers its stated priced scope only; historical/unknown/unlisted costs cannot prove a complete trip affordable. The calculator remains independent and tested, but model routing can prevent it from running. Clarification guards use a limited declared-field policy and a narrow referent test, not general intent understanding. No independent human labels, precision/recall claim, current booking verification or production acceptance certification is provided. No further functional features were added.
