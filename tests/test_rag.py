"""Deterministic retrieval tests: no real model loading or internet access."""

import copy
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from trip_pilot.parser import clean_wikitext
from trip_pilot.rag.chunking import chunk_corpus
from trip_pilot.rag.config import RetrievalConfig, RetrievalError, load_retrieval_config
from trip_pilot.rag.corpus import Corpus, load_corpus
from trip_pilot.rag.embeddings import SentenceTransformerEmbedder, Vectors, normalized
from trip_pilot.rag.evaluation import evaluate_queries
from trip_pilot.rag.index import build_index, index_configuration, load_index
from trip_pilot.rag.retrieval import Retriever
from trip_pilot.storage import read_json, write_json


class DeterministicEmbedder:
    def __init__(self) -> None:
        self.calls = 0
        self.descriptor: dict[str, Any] = {
            "model_name": "test-only",
            "resolved_revision": "a" * 40,
            "dimension": 3,
            "max_sequence_tokens": 64,
            "normalize": True,
        }

    def token_count(self, text: str) -> int:
        return len(text.split()) + 2  # Includes synthetic special tokens.

    def encode(self, texts: Sequence[str]) -> Vectors:
        self.calls += 1
        vectors = []
        for text in texts:
            words = text.lower().split()
            vectors.append(
                [
                    1 + words.count("castle") * 4,
                    1 + words.count("metro") * 4,
                    1 + words.count("restaurant") * 4,
                ]
            )
        return np.array(vectors, dtype=np.float32)


@pytest.fixture
def embedder() -> DeterministicEmbedder:
    return DeterministicEmbedder()


@pytest.fixture
def corpus() -> Corpus:
    provenance = {
        "source_url": "https://en.wikivoyage.org/wiki/Budapest",
        "revision_url": "https://en.wikivoyage.org/w/index.php?oldid=10",
        "revision_id": 10,
        "page_id": 1,
        "revision_timestamp": "2026-01-01T00:00:00Z",
        "retrieved_at": "2026-11-28T00:00:00Z",
        "license": {"name": "CC BY-SA", "url": "https://creativecommons.org/licenses/by-sa/4.0/"},
        "attribution": "Wikivoyage contributors",
        "history_url": "https://example.org/history",
    }
    document = {
        "schema_version": 1,
        "destination": "Budapest",
        "language": "en",
        "title": "Budapest",
        "provenance": provenance,
        "document_path": "processed/en/1.json",
        "listings": [],
        "sections": [
            {
                "path": ["See", "History"],
                "blocks": [{"kind": "paragraph", "text": "A medieval castle with royal history."}],
            },
            {
                "path": ["Get around"],
                "blocks": [
                    {"kind": "paragraph", "text": "Use the metro for public transportation."}
                ],
            },
            {
                "path": ["Eat"],
                "blocks": [{"kind": "paragraph", "text": "A restaurant serves Hungarian food."}],
            },
        ],
    }
    return Corpus(
        [document],
        [{"path": "processed/en/1.json", "sha256": "source-hash", "revision_id": 10}],
        ["processed/manifests/budapest.json"],
    )


def add_listing(corpus: Corpus) -> dict[str, Any]:
    listing = {
        "kind": "see",
        "section_path": ["See", "History"],
        "fields": {
            "name": "Castle Museum",
            "price": "Adult 500 HUF; students free",
            "lat": "47.50",
            "long": "19.04",
            "content": "Royal history and medieval castle exhibits.",
        },
        "raw_fields": {
            "price": "Adult {{HUF|500}}; students free",
            "lat": "47.50",
            "long": "19.04",
        },
        "price": "Adult 500 HUF; students free",
        "source_wikitext": "{{see|name=Castle Museum|price=Adult {{HUF|500}}; students free|lat=47.50|long=19.04|content=Royal history and medieval castle exhibits.}}",
    }
    corpus.documents[0]["listings"].append(listing)
    return listing


def test_chunk_structure_ids_and_provenance(
    corpus: Corpus, embedder: DeterministicEmbedder
) -> None:
    chunks, stats = chunk_corpus(corpus, embedder, 48)
    repeated, _ = chunk_corpus(corpus, embedder, 48)
    assert [c.to_dict() for c in chunks] == [c.to_dict() for c in repeated]
    assert stats["indexed_chunks"] == 3
    assert all(c.token_count <= 48 for c in chunks)
    assert chunks[0].sources[0]["section_path"] == ["See", "History"]
    assert chunks[0].sources[0]["revision_id"] == 10
    assert chunks[0].sources[0]["license"]["name"] == "CC BY-SA"
    assert "History" in chunks[0].text and "Budapest" in chunks[0].text
    changed = copy.deepcopy(corpus)
    changed.documents[0]["provenance"]["revision_id"] = 11
    assert chunk_corpus(changed, embedder, 48)[0][0].chunk_id != chunks[0].chunk_id


def test_listing_metadata_and_duplicate_flattened_block_removal(
    corpus: Corpus, embedder: DeterministicEmbedder
) -> None:
    listing = add_listing(corpus)
    corpus.documents[0]["sections"][0]["blocks"].append(
        {"kind": "list_item", "text": clean_wikitext(listing["source_wikitext"])}
    )
    chunks, stats = chunk_corpus(corpus, embedder, 48)
    matched = [c for c in chunks if c.kind == "listing"]
    assert matched
    assert stats["duplicate_listing_blocks_removed"] == 1
    assert (
        matched[0].sources[0]["listing"]["raw_fields"]["price"]
        == "Adult {{HUF|500}}; students free"
    )
    assert matched[0].sources[0]["listing"]["fields"]["lat"] == "47.50"
    assert "500 HUF" in matched[0].text
    assert "price" not in chunks[0].sources[0]


def test_long_paragraph_split_without_losing_words(
    corpus: Corpus, embedder: DeterministicEmbedder
) -> None:
    text = " ".join(f"word{i}" for i in range(160))
    corpus.documents[0]["sections"] = [{"path": ["History"], "blocks": [{"text": text}]}]
    chunks, _ = chunk_corpus(corpus, embedder, 40)
    assert len(chunks) > 1
    assert all(chunk.token_count <= 40 for chunk in chunks)
    body = " ".join(chunk.text.split("\n\n", 1)[1] for chunk in chunks)
    assert body.split() == text.split()


def test_paragraphs_stay_in_one_section(corpus: Corpus, embedder: DeterministicEmbedder) -> None:
    corpus.documents[0]["sections"][0]["blocks"].append({"text": "Second meaningful paragraph."})
    chunks, _ = chunk_corpus(corpus, embedder, 48)
    assert "history.\n\nSecond meaningful paragraph." in chunks[0].text
    assert "metro" not in chunks[0].text


def test_exact_duplicate_chunks_merge_all_origins(
    corpus: Corpus, embedder: DeterministicEmbedder
) -> None:
    corpus.documents[0]["sections"].append(copy.deepcopy(corpus.documents[0]["sections"][0]))
    chunks, stats = chunk_corpus(corpus, embedder, 48)
    assert len(chunks) == 3 and stats["duplicate_chunks_merged"] == 1
    assert len(chunks[0].sources) == 2


@pytest.mark.parametrize("budget", [0, -1, 64, 100])
def test_invalid_chunk_budget(corpus: Corpus, embedder: DeterministicEmbedder, budget: int) -> None:
    with pytest.raises(RetrievalError):
        chunk_corpus(corpus, embedder, budget)


def test_heading_over_budget_fails(corpus: Corpus, embedder: DeterministicEmbedder) -> None:
    corpus.documents[0]["sections"][0]["path"] = ["large heading " * 100]
    with pytest.raises(RetrievalError, match="heading"):
        chunk_corpus(corpus, embedder, 48)


def test_empty_corpus_fails(embedder: DeterministicEmbedder) -> None:
    with pytest.raises(RetrievalError, match="no indexable"):
        chunk_corpus(Corpus([], [], []), embedder, 48)


def test_listing_administrative_fields_stay_in_metadata_without_tail_chunks(
    corpus: Corpus, embedder: DeterministicEmbedder
) -> None:
    listing = add_listing(corpus)
    listing["fields"]["phone"] = "contact " * 200
    listing["fields"]["url"] = "https://example.org/museum"
    chunks, _ = chunk_corpus(corpus, embedder, 48)
    listings = [chunk for chunk in chunks if chunk.kind == "listing"]
    assert len(listings) == 1
    assert "contact" not in listings[0].text
    assert listings[0].sources[0]["listing"]["fields"]["phone"] == "contact " * 200
    assert listings[0].sources[0]["listing"]["fields"]["long"] == "19.04"


def test_native_persistence_normalization_ranking_and_provenance(
    tmp_path: Path, corpus: Corpus, embedder: DeterministicEmbedder
) -> None:
    result = build_index(corpus, embedder, 48, tmp_path)
    configuration = index_configuration(corpus, embedder, 48)
    index, chunks, manifest = load_index(tmp_path, configuration)
    assert index.ntotal == 3 and index.d == 3
    assert result["reused"] is False
    assert np.allclose(np.linalg.norm(index.reconstruct_n(0, 3), axis=1), 1)
    retriever = Retriever(index, chunks, embedder, manifest)
    response = retriever.search("castle", 99)
    assert len(response["matches"]) == 3
    assert "castle" in response["matches"][0]["text"]
    scores = [match["score"] for match in response["matches"]]
    assert scores == sorted(scores, reverse=True)
    assert -1.00001 <= scores[0] <= 1.00001
    assert response["matches"][0]["sources"][0]["revision_url"].endswith("oldid=10")
    assert not list(tmp_path.rglob("*.pkl"))


def test_unchanged_index_reuses_without_embedding_or_rewriting(
    tmp_path: Path, corpus: Corpus, embedder: DeterministicEmbedder
) -> None:
    build_index(corpus, embedder, 48, tmp_path)
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file()}
    result = build_index(corpus, embedder, 48, tmp_path)
    assert result["reused"] and embedder.calls == 1
    assert before == {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in before}


@pytest.mark.parametrize("change", ["source", "chunking", "model"])
def test_configuration_change_triggers_rebuild(
    tmp_path: Path, corpus: Corpus, embedder: DeterministicEmbedder, change: str
) -> None:
    first = build_index(corpus, embedder, 48, tmp_path)
    budget = 48
    if change == "source":
        corpus.sources[0]["sha256"] = "changed-source-hash"
    elif change == "chunking":
        budget = 40
    else:
        embedder.descriptor["resolved_revision"] = "b" * 40
    second = build_index(corpus, embedder, budget, tmp_path)
    assert not second["reused"]
    assert first["manifest"]["fingerprint"] != second["manifest"]["fingerprint"]
    assert embedder.calls == 2


@pytest.mark.parametrize("artifact", ["vectors", "chunks", "manifest"])
def test_corrupt_artifact_fails_and_is_rebuildable(
    tmp_path: Path, corpus: Corpus, embedder: DeterministicEmbedder, artifact: str
) -> None:
    result = build_index(corpus, embedder, 48, tmp_path)
    path = tmp_path / (
        "manifest.json"
        if artifact == "manifest"
        else result["manifest"]["artifacts"][artifact]["path"]
    )
    path.write_bytes(b"damaged")
    with pytest.raises(RetrievalError, match="corrupt|Corrupt"):
        load_index(tmp_path)
    assert not build_index(corpus, embedder, 48, tmp_path)["reused"]
    assert load_index(tmp_path)[0].ntotal == 3


def test_missing_and_incompatible_indexes(
    tmp_path: Path, corpus: Corpus, embedder: DeterministicEmbedder
) -> None:
    with pytest.raises(RetrievalError, match="build-index"):
        load_index(tmp_path)
    build_index(corpus, embedder, 48, tmp_path)
    with pytest.raises(RetrievalError, match="changed"):
        load_index(tmp_path, index_configuration(corpus, embedder, 40))
    index, chunks, manifest = load_index(tmp_path)
    embedder.descriptor["dimension"] = 4
    with pytest.raises(RetrievalError, match="differs"):
        Retriever(index, chunks, embedder, manifest)


@pytest.mark.parametrize(
    "query,top_k",
    [("", 5), ("  ", 5), ("castle", 0), ("castle", -1), ("castle", True), ("long " * 100, 5)],
)
def test_invalid_search_inputs(
    tmp_path: Path, corpus: Corpus, embedder: DeterministicEmbedder, query: str, top_k: int
) -> None:
    build_index(corpus, embedder, 48, tmp_path)
    index, chunks, manifest = load_index(tmp_path)
    with pytest.raises(RetrievalError):
        Retriever(index, chunks, embedder, manifest).search(query, top_k)


@pytest.mark.parametrize(
    "vectors", [np.array([[0, 0, 0]]), np.array([[float("nan"), 1, 2]]), np.ones((2, 4))]
)
def test_invalid_embedding_outputs(vectors: Vectors) -> None:
    with pytest.raises(RetrievalError):
        normalized(vectors, 1, 3)


def write_corpus(tmp_path: Path, corpus: Corpus) -> Path:
    document_path = tmp_path / "processed/en/1.json"
    write_json(document_path, corpus.documents[0])
    manifest = {
        "destination": "Budapest",
        "verified_pages": 1,
        "errors": [],
        "documents": [
            {"path": "processed/en/1.json", "title": "Budapest", "page_id": 1, "revision_id": 10}
        ],
    }
    write_json(tmp_path / "processed/manifests/budapest.json", manifest)
    return document_path


def test_manifest_loader_ignores_stale_files_and_run_timestamps(
    tmp_path: Path, corpus: Corpus
) -> None:
    write_corpus(tmp_path, corpus)
    (tmp_path / "processed/en/stale.json").write_text("not valid JSON")
    loaded = load_corpus(tmp_path, ("Budapest",))
    assert len(loaded.documents) == 1
    path = tmp_path / "processed/manifests/budapest.json"
    manifest = read_json(path)
    manifest["completed_at"] = "new run timestamp"
    write_json(path, manifest)
    assert load_corpus(tmp_path, ("Budapest",)).sources == loaded.sources


@pytest.mark.parametrize(
    "damage", ["missing", "wrong_revision", "wrong_schema", "partial", "traversal"]
)
def test_manifest_loader_rejects_invalid_current_documents(
    tmp_path: Path, corpus: Corpus, damage: str
) -> None:
    path = write_corpus(tmp_path, corpus)
    manifest_path = tmp_path / "processed/manifests/budapest.json"
    manifest = read_json(manifest_path)
    if damage == "missing":
        path.unlink()
    elif damage == "wrong_revision":
        document = read_json(path)
        document["provenance"]["revision_id"] = 11
        write_json(path, document)
    elif damage == "wrong_schema":
        document = read_json(path)
        document["schema_version"] = 999
        write_json(path, document)
    elif damage == "partial":
        manifest["errors"] = [{"error": "failed"}]
    else:
        manifest["documents"][0]["path"] = "../outside.json"
    write_json(manifest_path, manifest)
    with pytest.raises(RetrievalError):
        load_corpus(tmp_path, ("Budapest",))


def test_source_content_changes_fingerprint_without_revision_change(
    tmp_path: Path, corpus: Corpus
) -> None:
    path = write_corpus(tmp_path, corpus)
    first = load_corpus(tmp_path, ("Budapest",))
    document = read_json(path)
    document["sections"][0]["blocks"][0]["text"] += " More context."
    write_json(path, document)
    assert first.sources != load_corpus(tmp_path, ("Budapest",)).sources


def test_missing_destination_manifest(tmp_path: Path) -> None:
    with pytest.raises(RetrievalError, match="No ingestion manifest"):
        load_corpus(tmp_path, ("Budapest",))


def test_configuration_validation_and_relative_paths(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        replace(RetrievalConfig(), model_revision="main")
    with pytest.raises(ValueError):
        replace(RetrievalConfig(), batch_size=0)
    path = tmp_path / "rag.toml"
    path.write_text('destinations = ["Budapest"]\nindex_dir = "my-index"')
    assert load_retrieval_config(path).index_dir == tmp_path / "my-index"
    path.write_text("unknown_setting = true")
    with pytest.raises(ValueError):
        load_retrieval_config(path)


def test_evaluation_records_measured_latency_without_accuracy_claim(
    tmp_path: Path, corpus: Corpus, embedder: DeterministicEmbedder
) -> None:
    build_index(corpus, embedder, 48, tmp_path)
    index, chunks, manifest = load_index(tmp_path)
    result = evaluate_queries(
        Retriever(index, chunks, embedder, manifest), ["castle", "metro"], top_k=2, repeats=2
    )
    assert result["samples"] == 4 and result["warmup_calls_excluded"] == 1
    assert result["warm_median_query_embedding_ms"] >= 0
    assert result["warm_median_faiss_search_ms"] >= 0
    assert "No labeled ground truth" in result["measurement_scope"]


def test_adapter_batches_on_cpu_and_rejects_overlong_text_without_model_download() -> None:
    calls: list[dict[str, Any]] = []

    def encode(texts: list[str], **kwargs: Any) -> Vectors:
        calls.append(kwargs)
        return np.ones((len(texts), 3), dtype=np.float32)

    adapter = SentenceTransformerEmbedder.__new__(SentenceTransformerEmbedder)
    adapter.config = replace(RetrievalConfig(), batch_size=7)
    adapter._descriptor = {"max_sequence_tokens": 8, "dimension": 3}
    adapter.model = SimpleNamespace(
        tokenizer=SimpleNamespace(encode=lambda text, **kwargs: list(range(len(text.split()) + 2))),
        encode=encode,
    )
    result = adapter.encode(["castle", "metro"])
    assert result.shape == (2, 3)
    assert calls[0]["device"] == "cpu" and calls[0]["batch_size"] == 7
    assert calls[0]["prompt"] == "" and calls[0]["normalize_embeddings"] is True
    with pytest.raises(RetrievalError, match="silent truncation"):
        adapter.encode(["too long " * 10])
    with pytest.raises(RetrievalError, match="nonempty"):
        adapter.encode([" "])
    assert len(calls) == 1


def test_character_fallback_preserves_unicode(
    corpus: Corpus, embedder: DeterministicEmbedder
) -> None:
    embedder.token_count = lambda text: len(text) + 2
    text = "".join(chr(0x400 + index) for index in range(90))
    corpus.documents[0]["sections"] = [{"path": ["See"], "blocks": [{"text": text}]}]
    chunks, _ = chunk_corpus(corpus, embedder, 50)
    assert len(chunks) > 1
    assert "".join(chunk.text.split("\n\n", 1)[1] for chunk in chunks) == text
    assert all(chunk.token_count <= 50 for chunk in chunks)


def test_cli_invalid_query_fails_without_loading_model(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from trip_pilot.rag.cli import run_retrieval

    path = tmp_path / "rag.toml"
    path.write_text('destinations = ["Budapest"]')
    assert run_retrieval("search", path, query=" ") == 1
