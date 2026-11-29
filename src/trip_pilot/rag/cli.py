"""CLI operations shared by index building, evidence search and local evaluation."""

import json
import logging
from pathlib import Path
from time import perf_counter

from trip_pilot.rag.config import RetrievalError, load_retrieval_config
from trip_pilot.rag.corpus import load_corpus
from trip_pilot.rag.embeddings import SentenceTransformerEmbedder
from trip_pilot.rag.evaluation import evaluate_queries
from trip_pilot.rag.index import build_index, index_configuration, load_index
from trip_pilot.rag.retrieval import Retriever
from trip_pilot.storage import read_json, utc_now, write_json


def run_retrieval(
    command: str,
    config_path: Path,
    *,
    query: str | None = None,
    top_k: int = 5,
    offline: bool = False,
    force: bool = False,
    queries_path: Path = Path("data/search_queries.json"),
    repeats: int = 3,
) -> int:
    try:
        started = perf_counter()
        config = load_retrieval_config(config_path)
        if command == "search" and (not query or not query.strip()):
            raise RetrievalError("Provide a nonempty --query for search")
        if type(top_k) is not int or top_k < 1:
            raise RetrievalError("top_k must be a positive integer")
        corpus = load_corpus(config.data_dir, config.destinations)
        if command != "build-index":
            load_index(config.index_dir)  # Fail early for missing/damaged indexes.
        model_started = perf_counter()
        embedder = SentenceTransformerEmbedder(config, offline=offline or command != "build-index")
        model_load_seconds = perf_counter() - model_started
        if command == "build-index":
            result = build_index(
                corpus, embedder, config.max_chunk_tokens, config.index_dir, force=force
            )
            result["model_load_seconds"] = model_load_seconds
            result["total_seconds"] = perf_counter() - started
        else:
            index, chunks, manifest = load_index(
                config.index_dir, index_configuration(corpus, embedder, config.max_chunk_tokens)
            )
            retriever = Retriever(
                index, chunks, embedder, manifest, hybrid=config.search_mode == "hybrid"
            )
            if command == "search":
                result = retriever.search(query or "", top_k)
            else:
                queries = read_json(queries_path)["queries"]
                result = evaluate_queries(retriever, queries, top_k=top_k, repeats=repeats)
                result.update(
                    {
                        "created_at": utc_now(),
                        "index_fingerprint": manifest["fingerprint"],
                        "model_load_seconds": model_load_seconds,
                    }
                )
                write_json(config.index_dir / "evaluation.json", result)
                result = {
                    **{key: value for key, value in result.items() if key != "queries"},
                    "results_path": str(config.index_dir / "evaluation.json"),
                    "queries": [
                        {
                            "query": entry["query"],
                            "top_matches": [
                                {
                                    "chunk_id": match["chunk_id"],
                                    "score": match["score"],
                                    "page_title": match["sources"][0]["page_title"],
                                    "section_path": match["sources"][0]["section_path"],
                                }
                                for match in entry["matches"]
                            ],
                        }
                        for entry in result["queries"]
                    ],
                }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (RetrievalError, OSError, ValueError, KeyError, TypeError) as exc:
        logging.error("Retrieval error: %s", exc)
        return 1
