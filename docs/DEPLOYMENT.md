# Production deployment and reproducibility

Current production browser validation and benchmark applicability are in the
[nightly pricing and continuation report](NIGHTLY_CONTINUATION.md). Runtime changes
require rebuilding the app image. Historical clean-build/browser checks remain
separate evidence for their recorded revisions in the [final delivery review](FINAL_DELIVERY.md).
CPU inference can take several minutes for a complete multi-topic request; NVIDIA
acceleration is strongly preferable for interactive use on the assessed hardware.

This is a local assessment deployment. It adds no REST service and leaves the
development Compose/devcontainer files unchanged. Phase 9 updates
agent prompts, hybrid retrieval and claim verification; historical Phase 7 timings
belong to that earlier implementation. See the current quality report for new measurements.
Linux amd64 was validated; other architectures have not been certified against
the locked CPU wheels. Docker Compose v2.30+ supports the optional `gpus: all` override.

## Start, initialize and check

Run from the checkout root. The base configuration requires no GPU:

```powershell
docker compose -f compose.production.yml build app
docker compose -f compose.production.yml up -d --wait --wait-timeout 3600
docker compose -f compose.production.yml logs -f initialize
docker compose -f compose.production.yml ps -a
docker compose -f compose.production.yml exec -T -u vscode app uv run --no-sync python -m trip_pilot.deployment health
```

Open http://localhost:8501 after initialization completes. The health endpoint is
http://localhost:8501/_stcore/health. Streamlit health alone does not load the agent;
the container health check additionally verifies Ollama/model availability. Startup
validates the pinned embedding cache, manifest-selected corpus and native index.
Neither probe generates model output. Initialization is idempotent and does not
overwrite existing data. To explicitly rerun model/resource initialization:

```powershell
docker compose -f compose.production.yml run --rm initialize
```

For NVIDIA hosts, follow the [official Ollama Docker instructions](https://docs.ollama.com/docker)
for the driver/Container Toolkit (Docker Desktop Windows requires supported WSL2 GPU
integration). Add the override on every `up` command:

```powershell
docker compose -f compose.production.yml -f compose.gpu.yml up -d --wait --wait-timeout 3600
```

Omitting the override recreates only this production project's Ollama service in
CPU mode and retains its model volume. Never run `down -v` against existing user
data. `docker compose -f compose.production.yml stop` preserves containers and volumes.
To avoid a development server on 8501, PowerShell users can set
`$env:TRIPPILOT_PORT='18501'` before the commands. The port binds 127.0.0.1 only;
Ollama has no host mapping. Do not expose this unauthenticated prototype publicly.

## What is pinned and persisted

- Python 3.12.11 slim Bookworm and uv 0.12.5 are pinned by image digest in the
  Dockerfile. Ollama 0.40.18 is pinned by image manifest digest in Compose.
- `uv sync --locked --no-dev` installs fresh CPU-only PyTorch/runtime dependencies
  during build. Runtime commands use `uv run --no-sync`: startup cannot silently
  resolve/install a different environment or require a build backend download.
  Source is installed editable inside the image so existing repository-relative
  UI configuration/resource paths remain valid. No host directory is mounted.
- Qwen model: `qwen3:8b`, Q4_K_M, 5,225,388,164 bytes; expected Ollama digest
  `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`.
  Initialization pulls only if absent, then checks `/api/tags`. An unexpected digest
  fails closed; it never overwrites an existing mismatched model automatically.
  Tags can move upstream. If the expected artifact becomes unavailable, obtain that
  assessed artifact from a trusted upstream source and verify it; do not silently
  change the expected digest and reuse historical benchmark claims.
- MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`: approximately
  91.6 MB of selected model/tokenizer files. The safetensors file hashes and library
  versions must match the active index manifest. Inference remains CPU-only.
- Project-scoped named volumes: `app_data` (corpus/index/new outputs),
  `embedding_models` (MiniLM cache), `ollama_models` (Ollama weights).
  `/opt/trip-pilot-seed` contains only the attributed raw/processed corpus and active
  index. Fresh volumes are seeded; existing raw/processed/index directories are
  validated without replacement. A readiness JSON record is written after success.

Base and uv image digests provide reproducible inputs, not a security-update service.
The Debian `libgomp1` package comes from the live Bookworm repository, so the OS layer
is not byte-reproducible forever. Review upstream image/dependency advisories before
external deployment; no comprehensive CVE certification is claimed.

## Hardware and startup expectations

Measured development hardware: i7-13700, RTX 3080 10 GB, roughly 16 GB visible to
Docker. The configured 16,384-token Ollama context reported about 7.41 GB model VRAM
residency; a GPU observation including other allocations was 8,892 MiB. Plan for
8–10 GB **free** VRAM, with additional headroom preferred. Smaller GPUs may partially
offload to CPU and change latency. No GPU is required by the base configuration.

Plan for at least 16 GB available RAM, preferably 24 GB with CPU inference or other
processes, and 25 GB free disk for images, build layers, weights and working data.
These are practical allowances, not a tested minimum specification. Qwen weights
are about 5.2 GB; the app also needs about 92 MB of embedding files. First startup
requires public registry/Hugging Face/Ollama downloads and may take many minutes.
The model pull has a one-hour streaming deadline and 120-second read timeout.
Cached restarts are faster; the first UI request loads shared resources and the LLM.
CPU token generation can be much slower than the published GPU benchmark, and may
hit the unchanged 90-second HTTP read timeout. Streaming progress can extend total call time; this is not a request deadline. CPU results are not GPU latency claims.

## Regenerate data deliberately

The bundled snapshot/index enables reproducible historical evidence without a
Wikivoyage refresh. A fresh live ingestion changes upstream revisions and invalidates
that index; it does not reproduce the original assessment evidence. Configure a real
operator contact in `ingestion.toml` before regular automated refreshes. One writer
per data/index directory is supported. Never run a refresh against a serving index.

Inside the production app (all Python runs as `vscode`):

```powershell
docker compose -f compose.production.yml exec -T -u vscode app uv run --no-sync python -m trip_pilot discover
docker compose -f compose.production.yml exec -T -u vscode app uv run --no-sync python -m trip_pilot ingest
docker compose -f compose.production.yml exec -T -u vscode app uv run --no-sync python -m trip_pilot build-index
docker compose -f compose.production.yml exec -T -u vscode app uv run --no-sync python -m trip_pilot search --query "Roman archaeology" --top-k 3
docker compose -f compose.production.yml exec -T -u vscode app uv run --no-sync python -m trip_pilot agent --query "What can I learn at the House of Terror museum in Budapest?"
```

If startup is blocked by missing resources, use `run --rm --no-deps app` in place
of `exec ... app`, followed by the same `uv run --no-sync ...` command. Run the
initialization service again after repair, then `up -d`. A partial volume requires
explicit owner repair: restore the distributed snapshot or regenerate corpus then
index. Startup never converts missing content into an empty successful application.

Unit tests/dev tools are intentionally absent from the runtime image. Use the
preserved development container and commands in the README for all checks. The
assessment suite and saved evidence are also omitted from the runtime image; run
the evaluation in the development checkout, where its fixed inputs are present.
The runner's `--profile optimized --output <new-directory>` executes both the 15-case
functional evaluation and the fixed sequential 50-request benchmark. Historical
baseline cannot be recreated merely by disabling current limits.

CPU-only evaluators can run tests without the NVIDIA development configuration.
This disposable production-app container mounts the checkout read-only, installs
locked development tools into its own temporary environment, and cannot alter the
host virtual environment or data. In PowerShell, after building the app image:

```powershell
docker compose -f compose.production.yml run --rm --no-deps --user vscode --volume "${PWD}:/workspace:ro" --workdir /workspace --env UV_PROJECT_ENVIRONMENT=/home/vscode/check-venv app sh -c 'uv sync --locked && uv run --no-sync pytest -q -p no:cacheprovider'
```

The first test-container execution downloads packages, not models. The unit tests
themselves use mocked dependencies. Equivalent tool checks use `ruff check --no-cache .`,
`ruff format --check --no-cache src tests scripts streamlit_app.py`, and
`mypy --cache-dir /tmp/trippilot-mypy src streamlit_app.py` after the same sync.

For a new real assessment directly in the CPU/GPU production app, supply the frozen
suite explicitly (the runtime image intentionally omits historical assessment data):

```powershell
docker compose -f compose.production.yml exec -T -u vscode app uv run --no-sync python -c "from pathlib import Path; Path('data/evaluation').mkdir(exist_ok=True)"
docker compose -f compose.production.yml cp data/evaluation/cases.json app:/app/data/evaluation/cases.json
docker compose -f compose.production.yml exec -T -u vscode app uv run --no-sync python -m trip_pilot.assessment.runner --profile optimized --output data/evaluation/owner_run
docker compose -f compose.production.yml cp app:/app/data/evaluation/owner_run ./owner_run
```

Choose a new directory each time and keep it separate from delivered results. The
single runner command repeats the 15 functional cases and 50 sequential benchmark
requests; CPU execution can take substantially longer. This optional reproduction
was not performed during packaging; only the two targeted live smoke requests were
needed. The historical original baseline remains authoritative for that revision.

## Repository artifact policy

Include code, tests, lock/config files, both Docker workflows, docs, all phase reports,
the 21 processed documents and current manifests, original API/revision/discovery
snapshots and attribution, and **only the active measured index generation**. The
active index is small enough for ordinary Git (4.15 MB FAISS plus 9.79 MB JSONL).
Include evaluation cases, all historical and quality-final raw runs (including unsuccessful trials), bound
review notes, integrity/comparison/check records and prior phase validation evidence.
They substantiate claims and are not disposable caches.

Exclude model weights/caches, virtual environments, credentials/`.env`, bytecode,
test/tool caches, local staging, transient production volumes/results, and obsolete
duplicate index generations. These regenerate from public pinned model downloads
and included corpus. The explicit active-generation exception in `.gitignore` and
`.dockerignore` must be updated together if a future intentional rebuild is delivered.
Never replace the measured historical evaluation directories with new results.
`.gitattributes` prevents Windows line-ending conversion of checksummed data/evidence;
source/configuration use LF consistently. Preserve this policy in the delivery checkout.

Repository inventories identify eligible files and hashes, including source,
attributed snapshots, tests and measured evidence. The analyzer reliability report
distinguishes its new results from historical packaging validation.
No large model downloads, host virtual environment, secrets or historical evaluation
files are copied into the runtime image. Git evidence includes public venue contact
details and source excerpts intentionally; runtime census includes generic container
paths and hardware information. See the delivery review for scan limitations.

## Isolated validation

The Phase 8 delivery image was built from `.delivery-staging`, containing only declared
production inputs and the selected source artifacts, without a host virtual
environment or development bind mount. It ran under Compose project
`trippilot-delivery-check`, port 18501, and separate named volumes. The verification
used the same files/commands above with `-p trippilot-delivery-check` and staging file
paths; GPU and CPU checks are distinguished in the delivery report. This project
does not own or modify `pwc_chatbot` development resources.
