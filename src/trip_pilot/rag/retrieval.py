"""Reusable query interface returning evidence and complete attribution."""

import re
from time import perf_counter
from typing import Any

from trip_pilot.rag.chunking import Chunk
from trip_pilot.rag.config import RetrievalError
from trip_pilot.rag.constraints import requests_free_admission, supports_free_admission
from trip_pilot.rag.embeddings import Embedder, normalized
from trip_pilot.rag.lexical import LexicalIndex, fuse


class Retriever:
    def __init__(
        self,
        index: Any,
        chunks: list[Chunk],
        embedder: Embedder,
        manifest: dict[str, Any],
        *,
        hybrid: bool = False,
    ) -> None:
        if manifest["configuration"]["embedding"] != embedder.descriptor:
            raise RetrievalError("Query embedding configuration differs from the indexed model")
        self.index, self.chunks, self.embedder = index, chunks, embedder
        self.lexical = LexicalIndex([chunk.text for chunk in chunks]) if hybrid else None
        self.free_positions = (
            {i for i, chunk in enumerate(chunks) if supports_free_admission(chunk.to_dict())}
            if hybrid
            else set()
        )

    def search(self, query: str, top_k: int = 5) -> dict[str, Any]:
        if not isinstance(query, str) or not query.strip():
            raise RetrievalError("Query must be nonempty text")
        if type(top_k) is not int or top_k < 1:
            raise RetrievalError("top_k must be a positive integer")
        query = query.strip()
        if self.embedder.token_count(query) > self.embedder.descriptor["max_sequence_tokens"]:
            raise RetrievalError("Query exceeds the model token limit; shorten the query")
        free_required = bool(self.lexical and requests_free_admission(query))
        ranking_query = (
            re.sub(
                r"\b(?:explicitly|free|admission|entry|entrance|required constraints)\b",
                " ",
                query,
                flags=re.I,
            )
            if free_required
            else query
        )
        ranking_query = ranking_query.strip() or query
        started = perf_counter()
        vector = normalized(self.embedder.encode([ranking_query]), 1, self.index.d)
        embedding_seconds = perf_counter() - started
        started = perf_counter()
        scores, positions = self.index.search(
            vector, len(self.chunks) if self.lexical else min(top_k, len(self.chunks))
        )
        search_seconds = perf_counter() - started
        ranked = [int(position) for position in positions[0]]
        cosine = dict(zip(ranked, map(float, scores[0]), strict=True))
        lexical_started = perf_counter()
        if self.lexical:
            eligible = self.free_positions if free_required else set(ranked)
            ranked = fuse(
                [position for position in ranked if position in eligible],
                self.lexical.rank(ranking_query, eligible),
            )[:top_k]
        lexical_seconds = perf_counter() - lexical_started
        matches = []
        for position in ranked:
            chunk = self.chunks[int(position)]
            matches.append({**chunk.to_dict(), "score": cosine[position]})
        return {
            "query": query,
            "top_k": top_k,
            "matches": matches,
            "timings": {
                "query_embedding_seconds": embedding_seconds,
                "faiss_search_seconds": search_seconds,
                "lexical_search_seconds": lexical_seconds,
            },
            "strategy": "hybrid_bm25_rrf" if self.lexical else "semantic",
            "ranking_query": ranking_query,
        }
