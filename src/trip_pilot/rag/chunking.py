"""Structure-aware chunks with exact token budgets and deterministic attribution."""

import json
import re
from dataclasses import asdict, dataclass
from typing import Any

from trip_pilot.parser import clean_wikitext
from trip_pilot.rag.config import RetrievalError
from trip_pilot.rag.corpus import Corpus
from trip_pilot.rag.embeddings import Embedder
from trip_pilot.storage import digest

CHUNKER_VERSION = "1.1.0"


@dataclass
class Chunk:
    chunk_id: str
    kind: str
    text: str
    token_count: int
    sources: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def chunk_identifier(kind: str, text: str, sources: list[dict[str, Any]]) -> str:
    return digest(canonical({"kind": kind, "text": text, "sources": sources}))


def _pieces(text: str, header: str, embedder: Embedder, budget: int) -> list[str]:
    """Keep text intact when possible; split at sentences/words before character fallback."""
    remaining = text.strip()
    result: list[str] = []
    while remaining:
        if embedder.token_count(header + remaining) <= budget:
            result.append(remaining)
            break
        low, high, fit = 1, len(remaining), 0
        while low <= high:
            middle = (low + high) // 2
            if embedder.token_count(header + remaining[:middle]) <= budget:
                fit, low = middle, middle + 1
            else:
                high = middle - 1
        if not fit:
            raise RetrievalError("Chunk heading leaves no room for content; increase token budget")
        prefix = remaining[:fit]
        sentences = [m.end() for m in re.finditer(r"[.!?]\s+", prefix) if m.end() >= fit // 2]
        whitespace = [m.start() for m in re.finditer(r"\s+", prefix) if m.start() >= fit // 2]
        boundary = sentences[-1] if sentences else (whitespace[-1] if whitespace else fit)
        piece = remaining[:boundary].strip()
        if not piece or embedder.token_count(header + piece) > budget:
            raise RetrievalError("Unable to split source text within the exact tokenizer budget")
        result.append(piece)
        remaining = remaining[boundary:].strip()
    return result


def chunk_corpus(
    corpus: Corpus, embedder: Embedder, max_tokens: int
) -> tuple[list[Chunk], dict[str, int]]:
    if (
        type(max_tokens) is not int
        or max_tokens < 1
        or max_tokens >= embedder.descriptor["max_sequence_tokens"]
    ):
        raise RetrievalError(
            "Chunk token budget must be positive and below the embedding model limit"
        )
    unique: dict[tuple[str, str], Chunk] = {}
    stats = {
        "candidate_chunks": 0,
        "duplicate_chunks_merged": 0,
        "duplicate_listing_blocks_removed": 0,
        "listing_records": 0,
    }

    def emit(kind: str, text: str, source: dict[str, Any]) -> None:
        tokens = embedder.token_count(text)
        if tokens > max_tokens:
            raise RetrievalError("Chunk exceeds its tokenizer budget")
        stats["candidate_chunks"] += 1
        key = (kind, text)
        if key in unique:
            stats["duplicate_chunks_merged"] += 1
            if source not in unique[key].sources:
                unique[key].sources.append(source)
        else:
            unique[key] = Chunk("", kind, text, tokens, [source])

    for document in corpus.documents:
        title = document["title"]
        base_source = {
            **document["provenance"],
            "destination": document["destination"],
            "page_title": title,
            "language": document["language"],
            "document_path": document["document_path"],
        }
        flattened: dict[tuple[str, ...], set[str]] = {}
        for listing in document["listings"]:
            path = tuple(listing["section_path"])
            flattened.setdefault(path, set()).add(clean_wikitext(listing["source_wikitext"]))
        for section_index, section in enumerate(document["sections"]):
            path = section["path"]
            header = (
                f"{document['destination']} | {title}\n{' > '.join(path) or 'Introduction'}\n\n"
            )
            if embedder.token_count(header) >= max_tokens:
                raise RetrievalError(f"Section heading exceeds chunk budget: {title}: {path}")
            pending: list[str] = []
            block_indices: list[int] = []

            def flush() -> None:
                if pending:
                    emit(
                        "prose",
                        header + "\n\n".join(pending),
                        {
                            **base_source,
                            "section_path": list(path),
                            "section_index": section_index,
                            "block_indices": list(block_indices),
                        },
                    )
                pending.clear()
                block_indices.clear()

            for block_index, block in enumerate(section["blocks"]):
                text = block["text"].strip()
                if not text:
                    continue
                if text in flattened.get(tuple(path), set()):
                    stats["duplicate_listing_blocks_removed"] += 1
                    continue
                for piece in _pieces(text, header, embedder, max_tokens):
                    candidate = header + "\n\n".join([*pending, piece])
                    if pending and embedder.token_count(candidate) > max_tokens:
                        flush()
                    pending.append(piece)
                    block_indices.append(block_index)
            flush()
        for listing_index, listing in enumerate(document["listings"]):
            stats["listing_records"] += 1
            path = listing["section_path"]
            fields = listing["fields"]
            name = fields.get("name", "").strip()
            # Full raw fields (including unconverted prices/coordinates) remain in metadata.
            header = f"{document['destination']} | {title}\n{' > '.join(path) or 'Introduction'}\nListing: {name}\n\n"
            body = [f"Type: {fields.get('type') or listing['kind']}"]
            keys = [
                "alt",
                "price",
                "address",
                "hours",
                "content",
                "directions",
                "checkin",
                "checkout",
            ]
            # Contact details, URLs, coordinates and dates remain in complete source
            # metadata. Embedding those administrative fields creates weak tail chunks.
            body.extend(f"{key.capitalize()}: {fields[key]}" for key in keys if fields.get(key))
            if embedder.token_count(header) >= max_tokens:
                raise RetrievalError(f"Listing heading exceeds chunk budget: {title}: {name}")
            for fragment_index, piece in enumerate(
                _pieces("\n".join(body), header, embedder, max_tokens)
            ):
                emit(
                    "listing",
                    header + piece,
                    {
                        **base_source,
                        "section_path": list(path),
                        "listing_index": listing_index,
                        "fragment_index": fragment_index,
                        "listing": listing,
                    },
                )
    chunks = list(unique.values())
    for chunk in chunks:
        chunk.sources.sort(key=canonical)
        chunk.chunk_id = chunk_identifier(chunk.kind, chunk.text, chunk.sources)
    if not chunks:
        raise RetrievalError("Current corpus contains no indexable text")
    stats["indexed_chunks"] = len(chunks)
    return chunks, stats
