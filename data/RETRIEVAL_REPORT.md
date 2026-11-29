# Budapest Phase 2 retrieval report

Validation ran on 2026-11-29 Budapest time (2026-11-28 UTC) in the existing Docker `app` container as `vscode`. All Python execution, dependency installation, model inference, indexing and tests used `uv` inside that container. Docker infrastructure was unchanged; nothing was committed or pushed. Phase 1 source documents and manifests were reused without re-ingestion.

## Architecture and files

The pipeline is current destination manifests → validated source documents → section/listing chunks → batched local CPU embeddings → normalized native FAISS IndexFlatIP → attributed evidence retrieval. Configuration is in [retrieval.toml](../retrieval.toml).

Created modules under [src/trip_pilot/rag/](../src/trip_pilot/rag/):

- [config.py](../src/trip_pilot/rag/config.py): settings and actionable retrieval errors.
- [corpus.py](../src/trip_pilot/rag/corpus.py): authoritative manifest selection, source validation and content hashes.
- [chunking.py](../src/trip_pilot/rag/chunking.py): tokenizer-aware structure preservation, duplicate handling and chunk IDs.
- [embeddings.py](../src/trip_pilot/rag/embeddings.py): reusable protocol, CPU adapter, normalization and truncation guards.
- [index.py](../src/trip_pilot/rag/index.py): native FAISS/JSONL generations, checksums, reuse, rebuild and corruption detection.
- [retrieval.py](../src/trip_pilot/rag/retrieval.py): query validation, ranked evidence and separate latency measurements.
- [evaluation.py](../src/trip_pilot/rag/evaluation.py): repeated warm measurements and evidence capture.
- [cli.py](../src/trip_pilot/rag/cli.py) and [package initialization](../src/trip_pilot/rag/__init__.py).

Added [deterministic retrieval tests](../tests/test_rag.py) and [12 example queries](search_queries.json). Updated the [module CLI](../src/trip_pilot/__main__.py), [README](../README.md), [specification](../PROJECT_SPEC.md), [contributor instructions](../AGENTS.md), [dependency configuration](../pyproject.toml), [lockfile](../uv.lock) and [ignore rules](../.gitignore).

## Model and corpus measurements

| Measure | Observed value |
| --- | ---: |
| Current manifest-listed documents | 21 |
| Embedding model | sentence-transformers/all-MiniLM-L6-v2 |
| Resolved immutable model revision | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` |
| Model parameters | 22,713,216 |
| Downloaded model/tokenizer files | 91,567,913 bytes / 87.33 MiB |
| Vector dimension | 384 |
| Inference | CPU float32; batch size 32; 4 PyTorch threads |
| PyTorch | 2.15.0+cpu; CUDA version null; no installed NVIDIA CUDA or Triton packages |
| Sentence Transformers / Transformers | 6.3.0 / 5.24.1 |
| NumPy / FAISS CPU | 2.5.5 / 1.16.0 |
| Maximum complete chunk input | 224 tokens, including 2 special tokens |
| Model maximum input | 256 tokens |
| Chunk candidates after listing-block removal | 2,708 |
| Identical chunk candidates merged | 5 |
| Final indexed chunks | 2,703 |
| Prose chunks / listing fragments | 370 / 2,333 |
| Exact duplicate listing prose blocks removed | 2,109 |
| Original listing records preserved in metadata | 2,193 |
| Active native FAISS bytes | 4,151,853 / 3.96 MiB |
| Active chunk JSONL bytes | 9,788,469 / 9.34 MiB |
| Active vectors + JSONL + manifest bytes | 13,949,137 |

The compact model supports inexpensive local sentence/paragraph encoding without consuming Ollama GPU capacity. IndexFlatIP provides exact exhaustive cosine ranking for this small corpus after normalization. **This model is primarily intended for English retrieval. No multilingual retrieval quality has been tested or established.** The initial public model download is a network operation; inference and subsequent search/evaluation use the local cache. Weights are loaded from safetensors, without remote model code or pickle artifacts.

Every listing fragment preserves the entire original Phase 1 listing record, including original price strings, coordinates and source template. Administrative fields remain in metadata, while descriptive fields are embedded. Exact duplicate chunks merge their attribution records; near-duplicate venue descriptions and conflicting historical records remain distinct. There is no currency conversion, entity matching, geographic distance filtering or inference about present-day prices/availability.

## Index build and reproducibility

The final active index fingerprint is `709f521ef0598d93244e2765b0350900046b2dbc060f4da1c3c46541da7bc056`.

| Timing/check | Observed result |
| --- | ---: |
| Forced build, excluding model initialization | 29.305 s |
| Chunk construction | 2.079 s |
| Batched CPU document embedding | 27.049 s |
| Model initialization in that validation run | 2.945 s |
| Model initialization + build intervals | 32.250 s |
| Warm unchanged-index validation/reuse | 0.274 s |
| Forced rebuild vector checksum equality | Identical |
| Forced rebuild JSONL checksum equality | Identical |
| Reused artifact bytes and modification times | All unchanged |
| Original listing metadata and provenance | All source records matched |
| Maximum vector unit-norm error | 1.1920928955078125e-7 |

An unchanged build was tested with the embedding method replaced by a function that would fail if called; reuse succeeded without inference. A forced rebuild reproduced the previous chunker-1.1.0 artifacts exactly. Vector SHA-256: `d2a4d9d6af7960e50683ca5b0d00f62cfa015c5f173294f00ec8c8e3d2cd3747`. Chunk JSONL SHA-256: `418c2a801c597d7c3207003622bb655b7a509c8bd479074efd90d0955e57a13a`.

The manifest fingerprints document bytes, model/tokenizer hashes, pinned revision, library versions, dimensions, normalization and embedding/chunking settings. Run timestamps alone do not trigger rebuilding. All 2,703 complete chunk inputs were recounted with the real tokenizer and met the budget. All 2,193 original listing records, including raw price/coordinate fields, were checked for equality against the source documents. Source provenance fields were also checked for equality.

Artifacts are native FAISS and JSONL with SHA-256 verification before loading, dimension/type/count checks, normalized-vector checks and metadata identity checks. The root manifest switches to a completed generation after both artifacts are written. Previous generations remain on disk and are excluded from the active sizes above. Checksums detect accidental damage; they are not signatures establishing the trustworthiness of files supplied by someone else. Reproducibility was verified on this container; cross-hardware floating-point byte identity is not promised.

Evidence: [active manifest](index/manifest.json), [complete validation record](index/validation.json), and [generation artifacts](index/generations/709f521ef0598d93244e2765b0350900046b2dbc060f4da1c3c46541da7bc056/).

## Twelve representative searches

The following are actual top-three result inspections using the real model and corpus. Scores below are the measured top-one cosine similarities, rounded to four decimals. Observations are qualitative inspections of returned source evidence, not labeled relevance judgments or an accuracy estimate. Complete matched text, scores, chunk IDs and attribution are in [evaluation.json](index/evaluation.json).

| Query | Top-one score | Observed evidence and weakness |
| --- | ---: | --- |
| Where can I explore the medieval history of Buda Castle? | 0.5853 | Budavár introduction first; Castle Museum second includes medieval palace/chapel evidence. The introduction is broader than the requested history. |
| Which historic buildings can I visit near the Hungarian Parliament and the Danube? | 0.7520 | Parliament listing first and central sightseeing prose second. The third result is a museum in Óbuda, so semantic ranking does not enforce proximity. |
| How can I get from Budapest airport to the city center using public transportation? | 0.7227 | Airport-bus timetable, stops and source fare text. The chunk starts “This runs”; its antecedent/bus identifier lies outside the fragment. Other top results are broad transport text. |
| How do I buy and validate tickets for the Budapest metro? | 0.6530 | Ticket inspection guidance first; ticket/pass purchase information and metro guidance follow. Evidence is distributed rather than a single complete procedure. |
| Where can I eat traditional Hungarian goulash in a restaurant? | 0.7442 | General Hungarian dining prose first; Lecsó restaurant with explicit goulash description second. Generic prose outranks the specific venue. |
| Are there vegetarian or vegan restaurants in Budapest? | 0.7829 | Edeni Vegan, vegetarian/vegan overview and another Édeni Vegán record. The first source explicitly says temporarily closed as of June 2025; an older overlapping record lists hours without that closure. Retrieval does not resolve the conflict. |
| Which museum has Hungarian paintings and fine art? | 0.8199 | Hungarian National Gallery fragments first and second; Museum of Fine Arts third. Multiple fragments from one venue reduce result diversity. |
| Where can I see Roman ruins and archaeological exhibits in Aquincum? | 0.6484 | Aquincum Museum and Archaeological Park first, Hercules Villa second and the Aquincum introduction third; these contain Roman/archaeological evidence. |
| Where can I enjoy city views without paying an entrance fee? | 0.3469 | Paid shopping/cinema and escape-game listings appear before general walking advice. This is a clear observed failure to enforce the free-view constraint. |
| What free outdoor activities are available on Margaret Island? | 0.4671 | Rose Garden with explicit “Free”, an island-description fragment mentioning rentals, and Öko Playground with “Free”. Not every retrieved activity is established as free. |
| Where should I go in the evening? | 0.3751 | Night-safety prose, a hostel and a very thin bars/nightclubs section. The question is underspecified and results are mixed. |
| How much does it cost? | 0.2304 | Market overcharging text, paintball pricing and a hostel price. Without an identified activity/place, there is no coherent cost answer. |

Prices and source advice in retrieved evidence were not independently refreshed or verified. Scores are ranking signals, not calibrated confidence probabilities. No precision, recall or retrieval accuracy is claimed without ground truth. No reranker, lexical search, constraint filter, diversity selector or clarification workflow was added in Phase 2.

## Warm retrieval latency

The final evaluation loaded the cached model and index once, excluded one warmup call, and ran each of the twelve queries five times at `top_k=3`: **60 measured warm searches**.

- Median query embedding: **5.067 ms**.
- Median native FAISS search: **0.225 ms**.
- Model initialization in this evaluation process: **3.809 s**, excluded from warm timings.

The embedding timer includes adapter token validation, inference and vector normalization. The native search timer measures only `index.search`; loading, outer query checks, metadata formatting and JSON output are excluded. Warm latency is measured operational performance on this container, not an SLA or a cross-machine benchmark.

## Tests and commands

Final checks all ran with `docker compose exec -T -u vscode app`:

| Command | Actual result |
| --- | --- |
| `uv run pytest -q` | **108 passed in 0.78s**, no warnings |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check src tests` | 26 files already formatted |
| `uv run mypy src` | No issues in 18 source files |
| `uv sync --locked` | Succeeded; 62 packages checked |
| Editor diagnostics | No errors in source/tests |

The existing 65 ingestion tests remain passing; 43 new tests cover chunking, special-token budgets, long Unicode splits, listing/provenance preservation, duplicate handling, CPU batching, truncation guards, normalized ranking, native persistence, missing/corrupt/incompatible artifacts, source/configuration changes, stale-file exclusion, reuse, invalid inputs and measured evaluation output. Tests use deterministic or mocked adapters and require neither internet nor model downloads.

Example commands:

```powershell
docker compose exec -T -u vscode app uv run python -m trip_pilot build-index --offline
docker compose exec -T -u vscode app uv run python -m trip_pilot search --query "Roman ruins and archaeology in Aquincum" --top-k 3
docker compose exec -T -u vscode app uv run python -m trip_pilot evaluate --top-k 3 --repeats 5
```

Only Phase 2 was implemented. LangGraph, generated answers, Streamlit and budget calculation remain out of scope.
