# Phase 8 delivery-readiness report

Validated 2026-11-29. Scope: production packaging, final focused review and assessment
handoff. No product/inference behavior was tuned, model/corpus/index/criteria changed,
development infrastructure modified, or commit/push/remote created. All Python ran
inside the existing development app or the isolated production app, as `vscode`.

## Created and modified delivery files

Created root [Dockerfile](../Dockerfile), [.gitattributes](../.gitattributes), [production Compose](../compose.production.yml),
[NVIDIA override](../compose.gpu.yml), [.dockerignore](../.dockerignore),
[deployment bootstrap](../src/trip_pilot/deployment.py), [six tests](../tests/test_deployment.py),
[deployment guide](../docs/DEPLOYMENT.md), [review](../docs/CODE_REVIEW.md),
[requirements table](../docs/REQUIREMENTS_TRACEABILITY.md),
[15-case exact-response packet](../docs/FUNCTIONAL_REVIEW.md),
[third-party notices](../THIRD_PARTY_NOTICES.md), [data license](LICENSE.md),
[offline delivery exporter](../scripts/delivery_review.py),
[live UI smoke script](../scripts/production_smoke.py),
[CPU smoke script](../scripts/cpu_smoke.py) and [machine-readable evidence](delivery/).
Reworked [README](../README.md) into the submission overview; updated
[specification](../PROJECT_SPEC.md), [contributor scope](../AGENTS.md) and
[Git ignore policy](../.gitignore). Earlier phase source/configurations and reports
are preserved; their currently untracked status predates this phase.

## Production build and isolation

Built successfully from `.delivery-staging`, a separate directory containing only
declared code/config/static resources and the selected corpus/index seed. It has no
host virtual environment or undeclared host mount. Build context was about 22.03 MB;
the runtime installed 95 locked dependencies plus the project. The final build uses
digest-pinned Python 3.12.11, uv 0.12.5 and Ollama 0.40.18. Application image:

`sha256:c602264617fcebc6395421f6b3336a2e0567f4eedd3286c530551f58e02dd7b2`

Docker reported 2,348,883,108 bytes image size (about 2.19 GiB). This includes CPU
Python dependencies and the small source/index seed, not model weights. Layer/image
sizes are not registry transfer-size or total disk-usage estimates. apt `libgomp1`
comes from the live Debian repository; permanent byte-identical OS rebuilds and a
comprehensive CVE certification are not claimed.

Compose project `trippilot-delivery-check` uses its own network and three named
volumes: app data, MiniLM cache and Ollama models. The app mounts only these named
volumes, with no repository/development bind mount. Streamlit is published at
`127.0.0.1:18501`; Ollama has no host port. Existing `pwc_chatbot` development
containers/data/volumes remain intact. No Docker security settings were altered.

Fresh initialization downloaded Qwen into the new Ollama volume, verified the
assessed digest, fetched ten pinned MiniLM files from the public source, and loaded
the bundled 21-document/2,703-chunk index without rebuilding. Subsequent initialization
reused the files and reported `seeded: false`. The verified fingerprint remains
`709f521ef0598d93244e2765b0350900046b2dbc060f4da1c3c46541da7bc056`.
The original development model cache and corpus were not used as hidden dependencies.

[Runtime census](delivery/runtime.json) confirms UID 1000, Python 3.12.11,
torch 2.15.0+cpu, null CUDA, no NVIDIA/Triton Python packages, FAISS CPU 1.16.0,
Sentence Transformers 6.3.0, LangGraph 1.2.24 and Streamlit 1.67.0. No `.venv`, `.git`,
tests or evaluation evidence is present under the image's application directory.
Shared dependencies still load once per real UI service; request state stays local.

## Verified startup commands

From the checkout, CPU-compatible production startup is:

```powershell
docker compose -f compose.production.yml build app
docker compose -f compose.production.yml up -d --wait --wait-timeout 3600
docker compose -f compose.production.yml exec -T -u vscode app uv run --no-sync python -m trip_pilot.deployment health
```

Open http://localhost:8501. NVIDIA users add `-f compose.gpu.yml` to lifecycle commands
after setting up the host driver/Container Toolkit. [Full instructions](../docs/DEPLOYMENT.md)
include initialization, ingestion, index, chat, tests and evaluation commands.

The exact isolated commands executed used the same production files copied into
staging and the collision-free host port:

```powershell
$env:TRIPPILOT_PORT='18501'
docker compose -p trippilot-delivery-check -f .delivery-staging/compose.production.yml build app
# GPU launch and real UI inference:
docker compose -p trippilot-delivery-check -f .delivery-staging/compose.production.yml -f .delivery-staging/compose.gpu.yml up -d
# CPU fallback: recreate this isolated Ollama service without GPU requests.
docker compose -p trippilot-delivery-check -f .delivery-staging/compose.production.yml up -d ollama
# Final CPU startup/readiness verification:
docker compose -p trippilot-delivery-check -f .delivery-staging/compose.production.yml up -d --wait --wait-timeout 3600
docker compose -p trippilot-delivery-check -f .delivery-staging/compose.production.yml exec -T -u vscode app uv run --no-sync python -m trip_pilot.deployment health
```

The documented root configuration and the tested staging configuration have identical
runtime inputs. No separate production `trippilot` project was created merely to
duplicate the test. Docker reports app and Ollama healthy and initializer exited 0.
HTTP health returned **200 / `ok`** both inside the app and through the host mapping.
An immediate probe after initial container recreation returned connection refused
while Streamlit was still starting; it passed after readiness. The final `--wait`
command avoids assuming an immediately started process is already healthy.

## Actual live smoke tests

| Check | Actual result | Evidence |
| --- | --- | --- |
| NVIDIA model-backed Streamlit AppTest | Completed, 4 LLM calls, 64.416 s backend / 75.248 s complete harness including initialization and rerender. Three historical subject-matter quotes plus an extra source audioguide excerpt, all citing the real House of Terror revision. | [Full response, sources and traces](delivery/gpu_ui_smoke.json) |
| Model loading within the GPU smoke | Analyze node 57.464 s; reported load duration 25.261 s. Main plan 0.984 s, knowledge tool 1.141 s, response selection 4.820 s. | Same raw output; cold request, **not warm benchmark** |
| AppTest ordinary rerender | Stored result exactly unchanged; same single submitted turn; no duplicate backend invocation. Health 200 / ok. | GPU UI smoke record |
| CPU fallback real local request | Completed scoped budget, hotel 130 + meals 72–108 = **202–238 EUR**, against assumed 260 EUR. Calculator only, 2 LLM calls, **115.340 s** backend. | [CPU output/trace](delivery/cpu_smoke.json) |
| CPU/GPU mode verification | GPU `/api/ps` reported 7,411,114,966 bytes VRAM after knowledge smoke. CPU reported **0 VRAM**, 7,904,417,546 bytes model residency, context 16,384; Docker had no CPU-container GPU device request. | GPU observation recorded during inspection; CPU residency in raw smoke |
| Real browser | Landing page, clickable ambiguous example “How much does it cost?”, clarification “Which activity or place do you mean?”, and execution expander all rendered. 0 LLM calls, 0.004 s rounded backend, 12.569 s displayed processing. Static graph distinguished from actual events. | [Observed browser record](delivery/browser_smoke.json) |

The live smoke tests used image `3bbaee239d31?`. The final `c602264617fc?` image
only narrows the Docker configuration-file allowlist; its agent source, configuration,
dependencies and seed bytes are identical. That final image was rebuilt, restarted
and passed health/readiness without unnecessarily repeating inference.

The GPU model-backed question ran through Streamlit's real AppTest harness, not a
browser. The browser check covered the real clarification path; it did not repeat a
model-backed request. A chart worker fallback console warning was observed; the
graph rendered successfully. No UI redesign or fake result was introduced.

CPU support is functional but slow on this host. Neither this single GPU cold smoke
nor the CPU smoke estimates throughput, concurrency, warm performance or quality
across hardware. The unchanged HTTP read timeout is not a total request deadline;
streaming progress can keep a call alive beyond 90 seconds. These measurements do
not replace the earlier benchmark.

## Final review, assessment and preservation

The [severity-classified review](../docs/CODE_REVIEW.md) identified and resolved the
production packaging gap, startup dependency-resynchronization issue and Windows
Git line-ending conversion risk for checksummed artifacts. The new `.gitattributes`
preserves exact data/evidence bytes and LF code/configuration across platforms. No remaining
critical/high issue was found within its focused scope. Open medium limitations include
f15's safe-but-unsuccessful plan, incomplete relevance/free/itinerary coverage,
non-deadline execution limits and local-only hosting. No broad refactor was warranted.

[Source verification](delivery/source_verification.json) confirms existing agent,
RAG, retrieval and UI inference sources plus configurations match the final measured
run. Two offline assessment helpers (`audit.py`, `comparison.py`) differ from its
pre-run source census because they were finalized for reporting during Phase 7;
they do not alter inference. Phase 8 adds deployment code separately. The original
lockfile, frozen suite, corpus/index and all six files in each retained run are
unchanged. [Fresh audits](delivery/integrity.json) reproduce all three run summaries
and validate **1 warmup + 15 functional + 50 benchmark** records per run, including
citations, arithmetic, trace ordering and call accounting. No baseline rerun occurred.

The concise README honestly preserves the measured trade-off: p95 −44.30%, max
−55.18%, errors 12%→6%, but mean +24.80%, throughput −19.87%, input/output tokens
+40.09%/+15.21%. Final functional judgments remain **8 provisional pass / 6 partial /
1 fail**, not independent accuracy. The unsuccessful trial and f15 regression remain
visible. [Traceability](../docs/REQUIREMENTS_TRACEABILITY.md) covers requirements
available in the conversation; an external original rubric was not found in the
repository and still needs owner reconciliation. The exact-response table/JSON
supports independent review without changing criteria.

Wikimedia [reuse terms](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use/en#7._Licensing_of_Content)
allow attribution through article links, which identify contributors through history.
The [CC BY-SA 4.0 license](https://creativecommons.org/licenses/by-sa/4.0/) requires
appropriate attribution, licensing/modification notices and applicable ShareAlike
terms on adaptations. The included data notice records those changes, with original
and revision URLs retained per document/chunk. No media is bundled. Code licensing
remains an owner decision; the data license is not implicitly a code license.

## Final checks and Git handoff

All commands ran in the existing app container as `vscode`, using uv. Exact stdout,
stderr, durations and return codes are retained in [checks.json](delivery/checks.json).

| Check | Actual result |
| --- | --- |
| `uv run pytest -q` | **344 passed in 7.74 s** (338 existing + 6 new) |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check src tests scripts streamlit_app.py` | 77 files already formatted |
| `uv run mypy src streamlit_app.py` | No issues in 58 source files |
| `uv sync --locked` | Resolved 111 / checked 108 packages successfully |
| Fresh CPU-compatible disposable production app test environment | **344 passed in 10.03 s**; locked sync freshly installed 108 packages, read-only checkout and separate container-local venv; no development host environment used. [Evidence](delivery/clean_test_container.json) |
| Clean image build/start and GPU/CPU real inference | Passed, with latencies above |
| Run integrity and frozen acceptance criteria | All original/trial/final artifacts unchanged |

The [repository inventory](delivery/repository_inventory.json) lists eligible delivery
paths, byte sizes/hashes and largest files. The active JSONL (9,788,469 bytes) is the
largest intended file; no intended file approaches GitHub's 100 MB per-file limit.
Model weights/caches, venvs, staging and two obsolete index generations are ignored,
not deleted. No existing development data or container was removed. Narrow private-key,
GitHub/Hugging Face/AWS-token patterns found no credentials. Public venue phone/email
information in Wikivoyage is intentional source data, not private owner contacts.
The sole personal-path pattern hit is the scanner's own regex, not an actual user path.
This is a scoped scan, not a comprehensive secret/privacy certification.

Only README was previously tracked; earlier implementation files and new delivery
files remain untracked. The active index, required packaging, source/tests/configs,
attribution, reports and raw evidence are **Git-eligible**, not yet staged/committed.
Owner review must include them before the first delivery commit. No commit, push or
remote creation has been performed. The isolated production project is left running
in CPU mode on localhost 18501 with its dedicated volumes preserved.

Manual actions before submission: review/sign off the 15 actual answers and f15
limitation, reconcile any external rubric, select an appropriate code license, review
the delivery inventory/advisories, then explicitly authorize staging/commit/publication.
No further implementation is required for this scoped owner-review handoff.
