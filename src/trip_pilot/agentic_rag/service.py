"""Load persistent retrieval dependencies once, outside every graph node."""

from pathlib import Path

from trip_pilot.agentic_rag.config import AgenticRAGConfig
from trip_pilot.agentic_rag.graph import RAGSubgraph
from trip_pilot.agentic_rag.llm import OllamaDecisionClient
from trip_pilot.rag.config import load_retrieval_config
from trip_pilot.rag.corpus import load_corpus
from trip_pilot.rag.embeddings import SentenceTransformerEmbedder
from trip_pilot.rag.index import index_configuration, load_index
from trip_pilot.rag.retrieval import Retriever


def load_rag_subgraph(
    config: AgenticRAGConfig, retrieval_config_path: Path = Path("retrieval.toml")
) -> RAGSubgraph:
    retrieval_config = load_retrieval_config(retrieval_config_path)
    corpus = load_corpus(retrieval_config.data_dir, retrieval_config.destinations)
    embedder = SentenceTransformerEmbedder(retrieval_config, offline=True)
    index, chunks, manifest = load_index(
        retrieval_config.index_dir,
        index_configuration(corpus, embedder, retrieval_config.max_chunk_tokens),
    )
    return RAGSubgraph(
        Retriever(
            index, chunks, embedder, manifest, hybrid=retrieval_config.search_mode == "hybrid"
        ),
        OllamaDecisionClient(config),
        retrieval_config.destinations,
        config,
        query_token_count=embedder.token_count,
        query_token_limit=embedder.descriptor["max_sequence_tokens"],
    )
