"""Reusable embedding interface and a pinned, CPU-only Sentence Transformers adapter."""

from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from trip_pilot.rag.config import RetrievalConfig, RetrievalError
from trip_pilot.storage import digest

Vectors = NDArray[np.float32]


class Embedder(Protocol):
    @property
    def descriptor(self) -> dict[str, Any]: ...

    def token_count(self, text: str) -> int: ...

    def encode(self, texts: Sequence[str]) -> Vectors: ...


def normalized(vectors: Vectors, rows: int, dimension: int) -> Vectors:
    result = np.ascontiguousarray(vectors, dtype=np.float32)
    if result.shape != (rows, dimension) or not np.isfinite(result).all():
        raise RetrievalError("Embedding output has invalid shape or nonfinite values")
    norms = np.linalg.norm(result, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or (norms <= 0).any():
        raise RetrievalError("Embedding output contains zero or unnormalizable vectors")
    return np.ascontiguousarray(result / norms, dtype=np.float32)


class SentenceTransformerEmbedder:
    def __init__(self, config: RetrievalConfig, *, offline: bool = False) -> None:
        # Lazy imports keep deterministic unit tests independent of real model loading.
        import torch
        from huggingface_hub import snapshot_download
        from sentence_transformers import SentenceTransformer

        self.config = config
        torch.set_num_threads(config.cpu_threads)
        torch.manual_seed(0)
        torch.use_deterministic_algorithms(True)
        try:
            snapshot = Path(
                snapshot_download(
                    config.model_name,
                    revision=config.model_revision,
                    cache_dir=str(config.model_cache_dir),
                    local_files_only=offline,
                    token=False,
                    allow_patterns=[
                        "config.json",
                        "config_sentence_transformers.json",
                        "sentence_bert_config.json",
                        "modules.json",
                        "tokenizer.json",
                        "tokenizer_config.json",
                        "special_tokens_map.json",
                        "vocab.txt",
                        "model.safetensors",
                        "1_Pooling/config.json",
                        "2_Normalize/config.json",
                    ],
                )
            )
            self.model = SentenceTransformer(
                str(snapshot),
                device="cpu",
                local_files_only=True,
                trust_remote_code=False,
                model_kwargs={"use_safetensors": True},
            )
            self.model.eval()
        except (OSError, ValueError, RuntimeError) as exc:
            raise RetrievalError(
                f"Cannot load pinned CPU model; build once with downloads enabled, then use the cache: {exc}"
            ) from exc
        if snapshot.name != config.model_revision:
            raise RetrievalError("Resolved model snapshot does not match configured revision")
        dimension = self.model.get_embedding_dimension()
        if not dimension:
            raise RetrievalError("Model does not expose an embedding dimension")
        files = sorted(path for path in snapshot.rglob("*") if path.is_file())
        self._descriptor: dict[str, Any] = {
            "model_name": config.model_name,
            "resolved_revision": snapshot.name,
            "dimension": int(dimension),
            "max_sequence_tokens": int(self.model.max_seq_length),
            "device": "cpu",
            "dtype": "float32",
            "normalize": True,
            "batch_size": config.batch_size,
            "cpu_threads": config.cpu_threads,
            "prompt": "",
            "seed": 0,
            "deterministic_algorithms": True,
            "model_files": {
                str(path.relative_to(snapshot)): digest(path.read_bytes()) for path in files
            },
            "model_files_bytes": sum(path.stat().st_size for path in files),
            "parameter_count": sum(param.numel() for param in self.model.parameters()),
            "versions": {
                name: version(name)
                for name in (
                    "torch",
                    "sentence-transformers",
                    "transformers",
                    "tokenizers",
                    "numpy",
                )
            },
        }
        if config.max_chunk_tokens >= self._descriptor["max_sequence_tokens"]:
            raise RetrievalError(
                "max_chunk_tokens must be below the model's maximum sequence length"
            )

    @property
    def descriptor(self) -> dict[str, Any]:
        return self._descriptor

    def token_count(self, text: str) -> int:
        return len(
            self.model.tokenizer.encode(
                text, add_special_tokens=True, truncation=False, verbose=False
            )
        )

    def encode(self, texts: Sequence[str]) -> Vectors:
        if not texts or any(not text.strip() for text in texts):
            raise RetrievalError("Embedding inputs must be nonempty text")
        if any(self.token_count(text) > self.descriptor["max_sequence_tokens"] for text in texts):
            raise RetrievalError(
                "Embedding input exceeds the model limit; silent truncation is disabled"
            )
        try:
            result = self.model.encode(
                list(texts),
                batch_size=self.config.batch_size,
                device="cpu",
                prompt="",
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        except (ValueError, RuntimeError) as exc:
            raise RetrievalError(f"CPU embedding inference failed: {exc}") from exc
        return normalized(result, len(texts), self.descriptor["dimension"])
