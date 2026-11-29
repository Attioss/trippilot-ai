# Phases 6–7: sequential performance assessment and bounded execution

Measured on 2026-11-29 in the existing Docker environment. All Python, inference, tests and checks ran in `app` as `vscode`. The original baseline was executed once by the user and then audited; it was not rerun. Model, corpus, embeddings, index, UI and Docker infrastructure are unchanged. No commit or push was made.

**Observed result:** the corrected version reduced p95/max latency and errors, but increased mean/median latency, total calls and tokens. This is **not an overall throughput improvement**. Behavioral coverage changes and performance controls were measured together; no isolated live ablation or statistical significance is claimed.

## Workload and measurement protocol

[cases.json](evaluation/cases.json) freezes 15 requests, their acceptance criteria and the exact 50-request sequence before baseline execution. Suite SHA-256: `78e9812144a6d822152bded5b39b158cb7261cadfea3aa05cb9da6faa212feeb`. Each case appears three times, then f01/f05/f08/f09/f12 appear once more. Mixture: **17 simple, 7 complex, 10 budget, 16 difficult requests**. Six difficult requests are intentional zero-call ambiguity/unsupported fast paths. Repeated questions and prefix caches are part of this fixed workload, not a population sample.

Each profile constructs **one reused complete agent service**, performs one excluded f01 warmup, executes the 15 functional cases, then executes the same 50 requests **sequentially**. There are no concurrent users, parallel requests, UI/browser timing, synthetic responses, hidden reruns or external APIs. The preceding functional requests also warm model/prompt caches. No unrelated model requests were issued during a measured sequence.

Per-request wall time surrounds `service.invoke`. The benchmark loop timer includes the calls plus deterministic auditing/JSONL writing/printing; throughput is 50 divided by that loop duration. Request sums exclude that small runner overhead. p95 uses nearest rank, `sorted[ceil(0.95*n)-1]`, so it is the 48th value for 50 samples. Raw rows are flushed after every request; an exception is retained and the runner continues without a hidden retry. Errors are exception/model/input/retrieval error statuses; partial and completed rates count those exact statuses. Clarification/unsupported are separate categories. None of these are correctness rates.

Raw artifacts are immutable and stored separately:

| Run | Purpose | Records and metadata |
| --- | --- | --- |
| [baseline/](evaluation/baseline/) | Original Phase 5 service, original prompts, no new performance controls | 1 warmup + 15 functional + 50 benchmark; config/environment/source/lock hashes; resources; summaries |
| [optimized/](evaluation/optimized/) | Unsuccessful first trial: allowance/progress controls and initial behavioral fixes | Same sequence, preserved with actual regressions |
| [optimized_final/](evaluation/optimized_final/) | Corrected short-ID grading and missing-input policy | Same sequence; final comparison below |

Across these three recorded runs there are **150 benchmark invocations, 45 functional invocations and three warmups**. The extra optimization trial was retained because it exposed real regressions; the original baseline was never repeated or replaced. The final comparison uses only the original baseline and corrected final profile.

Both [baseline integrity](evaluation/baseline_integrity.json) and [final integrity](evaluation/optimized_final_integrity.json) verify completeness, exact inputs/order, index-backed evidence/source/license metadata, verbatim citations, arithmetic reproduction, nested/main trace order and call accounting. Baseline file hashes remain unchanged. [comparison.json](evaluation/comparison.json) contains exact values, absolute/percentage changes, per-case breakdowns, runtime comparability checks, resources and stop/cache observations. [trial comparison](evaluation/trial_comparison.json) retains unsuccessful results.

## Runtime identity and initialization

| Item | Recorded value |
| --- | --- |
| CPU | Intel Core i7-13700; 24 logical CPUs visible to the WSL2 container |
| GPU | NVIDIA GeForce RTX 3080, 10,240 MiB; driver 621.14 |
| Container-visible RAM | 16,253,908 KiB total; not a claim about complete Windows host RAM |
| Python / Ollama server | 3.12.11 / 0.40.18 |
| Model | qwen3:8b, Q4_K_M, 8.2B; 5,225,388,164-byte model artifact |
| Model digest, all runs | `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` |
| Local generation | Temperature 0, seed 0, thinking false, context 16,384; main 1,200 output tokens, nested 384; 90 s timeout |
| Graph bounds | Four tasks per plan; at most one main replan; one nested retrieval rewrite/retry |
| Retrieval | Unchanged CPU MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; four CPU threads; normalized 384-dimensional IndexFlatIP; 2,703 chunks |
| Index fingerprint | `709f521ef0598d93244e2765b0350900046b2dbc060f4da1c3c46541da7bc056` |
| Dependencies | LangGraph 1.2.24, langchain-ollama 1.2.0, langchain-core 1.8.5, Ollama Python 0.6.3, Pydantic 2.14.4 |
| Retrieval/UI dependencies | sentence-transformers 6.3.0, FAISS CPU 1.16.0, NumPy 2.5.5, PyTorch 2.15.0+cpu, Streamlit 1.67.0 |

Native vector SHA-256 remains `d2a4d9d6af7960e50683ca5b0d00f62cfa015c5f173294f00ec8c8e3d2cd3747`; chunk JSONL SHA-256 remains `418c2a801c597d7c3207003622bb655b7a509c8bd479074efd90d0955e57a13a`. Runtime/package/model/corpus checks match between original and final runs. No dependency installation was necessary for these standard-library assessment modules.

| Excluded setup | Baseline | First trial | Final |
| --- | ---: | ---: | ---: |
| `load_travel_agent` factory seconds | 6.225 | 6.148 | 4.676 |
| Warmup request seconds | 14.190 | 16.030 | 10.541 |
| Ollama model resident before setup | No | No | Yes |

The factory timer excludes Python startup/imports and the separate environment census. Baseline/trial warmups include cold Ollama loading; the final run followed the trial with the model resident. All **measured benchmark requests** run after warmup and 15 functional cases. Setup numbers therefore do not establish a cold-start optimization. Runs occurred at different times; GPU thermals, OS activity, file/prefix caches and deterministic-seed variations were not fully controlled. The resource sampler polls at approximately two-second intervals in every profile. Some offline development tests overlapped the unsuccessful trial; none overlapped the final timed sequence.

## Original baseline and final comparison

Every column below comes from its saved 50-request run. Percentage changes are `(final−baseline)/baseline`; percentage-point changes apply to rates.

| Metric | Baseline | First trial | Final | Final − baseline | Relative change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Benchmark loop seconds | 320.829 | 351.420 | 400.410 | +79.580 | +24.80% |
| Sum of request seconds | 320.767 | 351.353 | 400.321 | +79.554 | +24.80% |
| Mean latency seconds | 6.415 | 7.027 | 8.006 | +1.591 | +24.80% |
| Median latency seconds | 3.881 | 5.011 | 6.950 | +3.069 | +79.09% |
| p95 latency seconds | 32.326 | 23.809 | 18.004 | −14.322 | −44.30% |
| Maximum latency seconds | 41.919 | 24.818 | 18.789 | −23.129 | −55.18% |
| Throughput requests/second | 0.155846 | 0.142280 | 0.124872 | −0.030974 | −19.87% |
| Total LLM calls | 168 | 158 | 224 | +56 | +33.33% |
| Mean calls/request | 3.36 | 3.16 | 4.48 | +1.12 | +33.33% |
| Maximum calls/request | 19 | 8 | 8 | −11 | −57.89% |
| Reported input tokens | 200,538 | 190,088 | 280,926 | +80,388 | +40.09% |
| Reported output tokens | 29,443 | 29,560 | 33,920 | +4,477 | +15.21% |
| Error rate | 12% | 14% | 6% | −6 points | −50% |
| Partial workflow rate | 16% | 26% | 50% | +34 points | +212.5% |
| Completed workflow rate | 34% | 28% | 32% | −2 points | −5.88% |
| Retrieval retries | 10 | 6 | 17 | +7 | +70% |
| Main replans | 7 | 7 | 21 | +14 | +200% |

Status counts: baseline **17 completed / 8 partial / 16 clarification / 6 model_error / 3 unsupported**; final **16 / 25 / 3 / 3 / 3**. Final clarifications are the intended missing-referent case. Final model errors are the three f15 repeats. A partially priced, explicitly limited itinerary can be a successful functional answer; a completed answer can still be irrelevant/incomplete.

Baseline and final benchmark calls all have token metrics (**168/168 and 224/224**). Trial metrics cover **154/158** calls; missing malformed-grade metrics make its token total incomplete. The baseline *functional* set also lacks metrics for one failed call. Missing metrics are not invented as known token usage; aggregate helpers sum available counts and expose coverage. Cached nested traces are excluded from new calls/tokens/timings. The final benchmark recorded **three exact retrieval cache hits**, **14 requests with blocked decisions** and never more than eight actual decision attempts per request.

The 15-question functional results are **7 pass / 4 partial / 4 fail → 8 / 6 / 1**, provisional coding-assistant reviews with human sign-off pending. The first trial was **8 / 4 / 3**. These are separate from workflow statuses and not independent accuracy estimates. [FUNCTIONAL_EVALUATION_REPORT.md](FUNCTIONAL_EVALUATION_REPORT.md) explains every case and the unresolved f15 regression. Functional mean latency rose **7.094 → 7.545 s**, while maximum fell **43.150 → 16.742 s**.

## Bottlenecks observed

Baseline main model-decision calls took **174.109 s** and nested grading/rewriting nodes **146.010 s**. Together they account for approximately **99.8%** of request time, including client/validation overhead. Ollama reported **278.166 s decoding** and **20.942 s prompt evaluation**. By comparison, all 52 retrieval nodes total **0.424 s**, and deterministic calculator work totals **0.0026 s**. FAISS/embeddings and monetary arithmetic were not the dominant bottlenecks, so neither index nor embedding model was changed.

The three free-island f10 requests alone consumed **113.374 s (35.34%)** and **45 calls**. Their final counterparts take **37.843 s**, mean **12.614 s versus 37.791 s (−66.62%)**, and **24 calls versus 45 (−46.67%)**, retaining useful but thin free evidence. The long original path repeatedly overselected records without explicit free admission, rewrote queries and expanded near-synonym subtasks; later failures could suppress earlier evidence.

The aggregate mean worsened because other paths now do more work. f04 changes from a fast unnecessary clarification to actual retrieval (**1.054 → 6.927 s mean**); f08 changes from arithmetic only to both tools (**2.917 → 18.237 s**); f11 changes from an unhelpful clarification to bounded evidence/uncertainty handling (**1.101 → 16.357 s**). f06/f12 still overplan or chase missing coverage. Final main decisions take **320.997 s**, nested decision nodes **78.242 s**; response selection and repeated planning are now larger costs. Ollama reports **342.055 s decoding / 27.165 s prompt evaluation**. Reducing long-ID grading cost did not offset the additional paths and output across the whole workload.

## Changes, kept distinct

**Performance control 1 — shared call allowance.** [limits.py](../src/trip_pilot/agentic_rag/limits.py) creates a request-local `ContextVar` allowance in the public `TravelAgent.invoke`. Main and nested grade/rewrite decisions claim it before invoking the model. [travel_agent.toml](../travel_agent.toml) sets eight calls, including a one-call reservation for final selection. Actual failed calls count; rejected pre-call decisions and cached reuse do not. Limit usage/blocked purposes are returned. Limits are configurable from 3–64; omitting the setting yields `None`/unlimited, while graph bounds/timeouts remain. This is a decision-attempt bound, not a request deadline or token cap.

**Performance control 2 — conservative no-progress termination.** Independently controlled by `early_termination`, propagated from main config to nested RAG. After rewriting, an unchanged presented evidence-ID set skips regrading. Main knowledge tasks with no new accepted evidence or candidate IDs defer further knowledge work. Deferred task IDs are retained; independent calculator tasks can still run, and authorized budget reductions can still replan. Partial results preserve exact evidence/attribution and unresolved constraints. Unit ablation verifies identical-context grading drops from three to two calls without losing accepted sources, while new contexts are still graded.

Live evidence is more limited: the final run records **seven main early-stop events**, often after the shared allowance was reached, and **zero nested same-context stops**. Different IDs frequently appeared after rewriting. No standalone live latency gain is attributed to this second control. It remains conservative and fails to identify many semantically repetitive paths; the shared cap provides the effective hard bound.

**Behavioral fixes, not isolated performance optimizations:** versioned analysis/planning/selection prompts; exact excerpt partitioning instead of discarding valid companions; preserving earlier evidence after later tool failures; short grading aliases restored strictly to full IDs; typed essential-missing-input checks; treating unmet source constraints as insufficiency; preserving available metrics for malformed outputs. All provenance/listing metadata and constraints remain; no inferred current prices, fuzzy citation repair, paid calls or hidden reasoning are introduced.

The first trial cut total calls to 158 but mean latency increased **9.54%**, throughput fell **8.70%** and error rate rose **12% → 14%**. It regressed f08 and f15. That unsuccessful trial is retained. Correcting grading and clarification recovered useful mixed-task execution and lowered errors, but calls/tokens/mean latency increased further. The final f15 analyzer/plan failure remains unresolved; the calculator itself is unchanged and passes unknown-price tests. The combined changes cannot demonstrate an isolated benefit of either control, nor guarantee that a lower call cap preserves quality on other tasks.

## Node and tool latency

Seconds per recorded node/tool visit; nested timings are included inside main tool timings and must not be added again. Final nested means include nodes that execute without a model call because of the allowance, so these are **node** latencies, not pure generation speed. Raw traces and available model timings distinguish the two.

| Node/tool | Baseline visits | Mean s | p95 s | Final visits | Mean s | p95 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Main analyze_request | 50 | 1.202422 | 2.482486 | 50 | 1.356155 | 2.715822 |
| Main plan_subtasks | 45 | 1.076690 | 2.784329 | 65 | 1.503549 | 3.216294 |
| Main execute_tools | 60 | 2.442264 | 7.624450 | 96 | 0.824564 | 2.580997 |
| Main validate_results | 45 | 0.000009 | 0.000014 | 59 | 0.000012 | 0.000018 |
| Main generate_response | 50 | 1.310865 | 5.074616 | 50 | 3.109359 | 8.208240 |
| RAG prepare_query | 42 | 0.000206 | 0.000290 | 77 | 0.000198 | 0.000281 |
| RAG retrieve_evidence | 52 | 0.008144 | 0.015044 | 94 | 0.007698 | 0.010658 |
| RAG grade_evidence | 52 | 2.745786 | 4.119025 | 94 | 0.779899 | 1.282214 |
| RAG rewrite_query | 10 | 0.322873 | 0.395571 | 30 | 0.164378 | 0.357664 |
| RAG return_evidence | 42 | 0.000003 | 0.000005 | 77 | 0.000063 | 0.000158 |
| Knowledge tool, uncached | 42 | 3.488881 | 7.697438 | 77 | 1.027954 | 2.595518 |
| Knowledge reuse | 0 | — | — | 3 | 0.000596 | 0.000611 |
| Budget tool | 18 | 0.000144 | 0.000264 | 16 | 0.000192 | 0.000328 |

## Resource observations

The app sampler observes warmup + functional + benchmark, not just the 50 measured requests. Baseline/final process peak RSS is **741,188 / 742,312 KiB**. Process CPU increases **15.089 / 23.157 CPU-seconds** over sampled wall intervals **440.838 / 523.659 s**, approximately **3.42% / 4.42% of one core**. This excludes the separate Ollama process and is not overall CPU utilization. App cgroup peak RAM is **3,642,519,552 / 3,908,083,712 bytes**, including other app processes/file cache; no RAM-reduction claim follows.

Ollama reports peak model residency **7,411,114,966 bytes in VRAM** for all profiles at context 16,384. `nvidia-smi` is unavailable in the app container. A read-only CLI observation from the existing Ollama container during the first trial recorded **92% GPU utilization**, **8,892 MiB used**, **71.4°C** and **318.43 W**: [gpu_observation.csv](evaluation/gpu_observation.csv). This is one timestamped sample, not a benchmark average/maximum or a baseline comparison. No Python ran in Ollama, and no GPU/container configuration changed.

## Files, commands and final checks

Created eight small assessment modules using the standard library and existing dependencies under [assessment/](../src/trip_pilot/assessment/): criteria checking, metrics, local runtime sampling, opt-in runner, immutable-run audit, comparison and explicit-note review, plus package initialization. Created [shared limit control](../src/trip_pilot/agentic_rag/limits.py), [assessment tests](../tests/test_assessment.py), [graph/limit regression tests](../tests/test_execution_limits.py), frozen inputs, raw artifacts, both reports and machine-readable reviews/comparisons. Updated only focused main/RAG config/schema/graph/LLM/prompt/grounding/planning/service modules, [travel_agent.toml](../travel_agent.toml), [README](../README.md), [PROJECT_SPEC](../PROJECT_SPEC.md) and [AGENTS](../AGENTS.md). The UI and calculator code are unchanged.

Exact live commands used (the existing baseline directory must not be reused):

```powershell
# Original baseline: executed once by the user; preserved, not rerun.
docker compose exec -T -u vscode app uv run python -m trip_pilot.assessment.runner --profile baseline --output data/evaluation/baseline
# First unsuccessful trial, retained.
docker compose exec -T -u vscode app uv run python -m trip_pilot.assessment.runner --profile optimized --output data/evaluation/optimized
# Corrected confirmation, after trial evidence identified regressions.
docker compose exec -T -u vscode app uv run python -m trip_pilot.assessment.runner --profile optimized --output data/evaluation/optimized_final
```

Recompute without inference:

```powershell
docker compose exec -T -u vscode app uv run python -m trip_pilot.assessment.comparison data/evaluation/baseline data/evaluation/optimized_final data/evaluation/comparison.json
docker compose exec -T -u vscode app uv run python -m trip_pilot.assessment.review
docker compose exec -T -u vscode app uv run python -m trip_pilot.assessment.audit data/evaluation/optimized_final data/evaluation/optimized_final_integrity.json
```

`--profile baseline` on current code disables only the two performance controls; it does not restore historical prompts/behavior. Historical source hashes and original raw results are retained. Each new live run needs a new directory and separate evidence review. Review notes are bound to the functional artifact SHA-256, preventing labels from silently transferring to changed responses. Neither audit nor comparison invokes an LLM judge.

| Final check, prefixed with `docker compose exec -T -u vscode app` | Actual result |
| --- | --- |
| `uv run pytest -q` | **338 passed in 7.98 s**, including all 298 previous tests and 40 new tests |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check src tests streamlit_app.py` | 72 files already formatted |
| `uv run mypy src streamlit_app.py` | No issues in 57 source files |
| `uv sync --locked` | Resolved 111 / checked 108 packages successfully |
| Original/final run integrity | All 66 records per run verified; source/citation/arithmetic/call/trace checks passed |

[final_verification.json](evaluation/final_verification.json) additionally confirms original baseline bytes, frozen suite, lockfile and native index hashes remain unchanged, and production source files match the corrected measured run. Offline reporting/audit helpers were finalized after inference; they do not alter recorded agent execution. [checks.json](evaluation/checks.json) records the actual final check outcomes.

Tests block network access and mock model/retrieval dependencies. They cover percentiles/rates/invalid measurements, cache-excluded totals, immutable raw writes, failure persistence without runner retries, suite/input validation, raw tampering, provisional review and artifact binding, shared main/nested call bounds, request/thread isolation, source retention, valid multi-tool/budget replanning under limits, unchanged/new evidence contexts, deferred knowledge versus arithmetic, nonessential/essential clarification, short alias restoration/rejection and malformed-output metric preservation. Live runs are explicit CLI operations, never ordinary unit tests.

## Remaining limitations

The budget cap bounds tail model-call growth but can leave useful work deferred. Same-context stopping does not detect semantic repetition across different IDs. The final workload uses more replans and calls despite the lower maximum per request. Prompt following, relevance and price-lookup intent remain fallible; f15 is a known regression and the conservative plan validator stops it. No broad performance/quality improvement, independently labeled accuracy, statistical confidence, concurrency capacity, SLA, request deadline or current booking/price truth is established. Only one original baseline, one failed trial and one corrected run were measured. Further model/prompt tuning, semantic reranking, concurrency infrastructure and UI changes were not implemented. Work stops after Phase 7.
