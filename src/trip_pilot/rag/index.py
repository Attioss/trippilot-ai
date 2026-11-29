"""Checksummed native FAISS and JSONL persistence; no pickle loading."""

import json
import logging
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Any

import faiss
import numpy as np

from trip_pilot.rag.chunking import (
    CHUNKER_VERSION,
    Chunk,
    canonical,
    chunk_corpus,
    chunk_identifier,
)
from trip_pilot.rag.config import RetrievalError
from trip_pilot.rag.corpus import Corpus
from trip_pilot.rag.embeddings import Embedder, normalized
from trip_pilot.storage import atomic_write, digest, read_json, utc_now, write_json

INDEX_SCHEMA = 1
LOGGER = logging.getLogger(__name__)


def index_configuration(corpus: Corpus, embedder: Embedder, max_tokens: int) -> dict[str, Any]:
    return {
        "schema_version": INDEX_SCHEMA,
        "corpus": corpus.sources,
        "embedding": embedder.descriptor,
        "chunking": {
            "version": CHUNKER_VERSION,
            "max_tokens": max_tokens,
            "overlap_tokens": 0,
            "heading_context": True,
            "exact_listing_block_deduplication": True,
            "exact_chunk_deduplication": True,
            "split_policy": "sentence-word-character",
            "special_tokens_in_budget": True,
            "listing_embedding_fields": [
                "type",
                "name",
                "alt",
                "price",
                "address",
                "hours",
                "content",
                "directions",
                "checkin",
                "checkout",
            ],
            "listing_metadata": "complete original Phase 1 record, including raw fields",
            "text_normalization": "trim fragment edges; preserve paragraph boundaries; prepend destination/title/section context",
        },
        "index": {
            "type": "IndexFlatIP",
            "normalized": True,
            "dtype": "float32",
            "faiss_version": version("faiss-cpu"),
        },
    }


def load_index(
    index_dir: Path, expected_configuration: dict[str, Any] | None = None
) -> tuple[Any, list[Chunk], dict[str, Any]]:
    try:
        manifest = read_json(index_dir / "manifest.json")
        configuration = manifest["configuration"]
        if (
            manifest["schema_version"] != INDEX_SCHEMA
            or configuration["index"]["type"] != "IndexFlatIP"
        ):
            raise RetrievalError("Unsupported index format; run build-index")
        if digest(canonical(configuration)) != manifest["fingerprint"]:
            raise RetrievalError(
                "Index manifest configuration fingerprint is corrupt; run build-index"
            )
        if expected_configuration is not None and configuration != expected_configuration:
            raise RetrievalError("Index configuration or corpus has changed; run build-index")
        artifacts: dict[str, bytes] = {}
        for name in ("vectors", "chunks"):
            record = manifest["artifacts"][name]
            path = (index_dir / record["path"]).resolve()
            if not path.is_relative_to(index_dir.resolve()):
                raise RetrievalError("Index artifact path escapes index directory")
            content = path.read_bytes()
            if digest(content) != record["sha256"] or len(content) != record["bytes"]:
                raise RetrievalError(f"Corrupt {name} artifact; run build-index")
            artifacts[name] = content
        chunks: list[Chunk] = []
        for line in artifacts["chunks"].decode().splitlines():
            value = json.loads(line)
            chunk = Chunk(**value)
            if (
                not chunk.text.strip()
                or not chunk.sources
                or chunk.chunk_id != chunk_identifier(chunk.kind, chunk.text, chunk.sources)
            ):
                raise RetrievalError("Chunk metadata identity is corrupt; run build-index")
            chunks.append(chunk)
        dimension = configuration["embedding"]["dimension"]
        if type(dimension) is not int or dimension < 1 or dimension > 65536:
            raise RetrievalError("Invalid embedding dimension in index manifest")
        # Calculate the installed native format's header rather than assume a format version.
        header_size = len(faiss.serialize_index(faiss.IndexFlatIP(dimension)))
        expected_bytes = len(chunks) * dimension * 4 + header_size
        if (
            not chunks
            or len(chunks) != manifest["chunk_count"]
            or len(artifacts["vectors"]) != expected_bytes
        ):
            raise RetrievalError("Index artifact count/size is inconsistent; run build-index")
        index = faiss.deserialize_index(np.frombuffer(artifacts["vectors"], dtype=np.uint8).copy())
        if (
            not isinstance(index, faiss.IndexFlatIP)
            or index.d != dimension
            or index.ntotal != len(chunks)
            or index.metric_type != faiss.METRIC_INNER_PRODUCT
        ):
            raise RetrievalError("FAISS type, dimension or count mismatch; run build-index")
        vectors = index.reconstruct_n(0, index.ntotal)
        if not np.isfinite(vectors).all() or not np.allclose(
            np.linalg.norm(vectors, axis=1), 1.0, atol=1e-5
        ):
            raise RetrievalError("FAISS vectors are not finite normalized vectors; run build-index")
        if len({chunk.chunk_id for chunk in chunks}) != len(chunks):
            raise RetrievalError("Duplicate chunk IDs in index metadata; run build-index")
        return index, chunks, manifest
    except RetrievalError:
        raise
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, UnicodeError) as exc:
        raise RetrievalError(
            f"Missing or corrupt index in {index_dir}; run build-index: {exc}"
        ) from exc


def build_index(
    corpus: Corpus, embedder: Embedder, max_tokens: int, index_dir: Path, *, force: bool = False
) -> dict[str, Any]:
    started = perf_counter()
    configuration = index_configuration(corpus, embedder, max_tokens)
    fingerprint = digest(canonical(configuration))
    if not force:
        try:
            _, _, manifest = load_index(index_dir, configuration)
            return {
                "reused": True,
                "duration_seconds": perf_counter() - started,
                "manifest": manifest,
            }
        except RetrievalError as exc:
            LOGGER.info("Building index: %s", exc)
    chunk_start = perf_counter()
    chunks, statistics = chunk_corpus(corpus, embedder, max_tokens)
    chunk_seconds = perf_counter() - chunk_start
    embed_start = perf_counter()
    vectors = normalized(
        embedder.encode([chunk.text for chunk in chunks]),
        len(chunks),
        embedder.descriptor["dimension"],
    )
    embedding_seconds = perf_counter() - embed_start
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    generation = Path("generations") / fingerprint
    vector_bytes = faiss.serialize_index(index).tobytes()
    chunk_bytes = b"".join(canonical(chunk.to_dict()) + b"\n" for chunk in chunks)
    artifacts = {}
    for name, filename, content in (
        ("vectors", "index.faiss", vector_bytes),
        ("chunks", "chunks.jsonl", chunk_bytes),
    ):
        path = generation / filename
        atomic_write(index_dir / path, content)
        artifacts[name] = {
            "path": path.as_posix(),
            "sha256": digest(content),
            "bytes": len(content),
        }
    manifest = {
        "schema_version": INDEX_SCHEMA,
        "created_at": utc_now(),
        "fingerprint": fingerprint,
        "configuration": configuration,
        "source_manifests": corpus.manifests,
        "chunk_count": len(chunks),
        "statistics": statistics,
        "artifacts": artifacts,
        "timings": {
            "chunking_seconds": chunk_seconds,
            "embedding_seconds": embedding_seconds,
            "build_seconds": perf_counter() - started,
        },
        "max_observed_chunk_tokens": max(chunk.token_count for chunk in chunks),
    }
    # Commit the generation by switching the JSON manifest only after both artifacts exist.
    write_json(index_dir / "manifest.json", manifest)
    return {"reused": False, "duration_seconds": perf_counter() - started, "manifest": manifest}
