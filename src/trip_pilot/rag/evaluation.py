"""Measured evidence inspection, without claiming relevance accuracy."""

import statistics
from time import perf_counter
from typing import Any

from trip_pilot.rag.config import RetrievalError
from trip_pilot.rag.retrieval import Retriever


def evaluate_queries(
    retriever: Retriever, queries: list[str], *, top_k: int = 3, repeats: int = 3
) -> dict[str, Any]:
    if not queries or any(not isinstance(query, str) or not query.strip() for query in queries):
        raise RetrievalError("Evaluation requires a nonempty array of nonempty queries")
    if type(repeats) is not int or repeats < 1:
        raise RetrievalError("Evaluation repeats must be a positive integer")
    # Exclude one warmup inference/search from measured warm latency samples.
    retriever.search(queries[0], top_k)
    started = perf_counter()
    results = []
    embedding_ms: list[float] = []
    search_ms: list[float] = []
    for query in queries:
        runs = [retriever.search(query, top_k) for _ in range(repeats)]
        embedding = [run["timings"]["query_embedding_seconds"] * 1000 for run in runs]
        search = [run["timings"]["faiss_search_seconds"] * 1000 for run in runs]
        embedding_ms.extend(embedding)
        search_ms.extend(search)
        results.append(
            {
                "query": query,
                "matches": runs[-1]["matches"],
                "median_query_embedding_ms": statistics.median(embedding),
                "median_faiss_search_ms": statistics.median(search),
            }
        )
    return {
        "queries": results,
        "query_count": len(queries),
        "repeats": repeats,
        "warmup_calls_excluded": 1,
        "samples": len(embedding_ms),
        "warm_median_query_embedding_ms": statistics.median(embedding_ms),
        "warm_median_faiss_search_ms": statistics.median(search_ms),
        "duration_seconds": perf_counter() - started,
        "measurement_scope": "One model/index load before warmup. Query embedding includes token validation, CPU inference and normalization. FAISS time measures only index.search. No labeled ground truth or accuracy estimate.",
    }
