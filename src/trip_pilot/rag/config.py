"""Configuration and explicit errors for local retrieval."""

import re
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path


class RetrievalError(RuntimeError):
    """A missing input, incompatible configuration or damaged retrieval artifact."""


@dataclass(frozen=True)
class RetrievalConfig:
    destinations: tuple[str, ...] = ("Budapest",)
    data_dir: Path = Path("data")
    index_dir: Path = Path("data/index")
    model_cache_dir: Path = Path("data/models")
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    model_revision: str = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    max_chunk_tokens: int = 224
    batch_size: int = 32
    cpu_threads: int = 4
    search_mode: str = "semantic"

    def __post_init__(self) -> None:
        if self.search_mode not in {"semantic", "hybrid"}:
            raise ValueError("search_mode must be semantic or hybrid")
        if not self.destinations or any(
            not isinstance(x, str) or not x.strip() for x in self.destinations
        ):
            raise ValueError("destinations must be a nonempty list of names")
        if not self.model_name or not re.fullmatch(r"[a-f0-9]{40}", self.model_revision):
            raise ValueError("model_name and an immutable 40-character model_revision are required")
        for key in ("max_chunk_tokens", "batch_size", "cpu_threads"):
            if type(getattr(self, key)) is not int or getattr(self, key) < 1:
                raise ValueError(f"{key} must be a positive integer")


def load_retrieval_config(path: Path) -> RetrievalConfig:
    with path.open("rb") as handle:
        values = tomllib.load(handle)
    unknown = set(values) - {field.name for field in fields(RetrievalConfig)}
    if unknown:
        raise ValueError(f"Unknown retrieval configuration keys: {sorted(unknown)}")
    if "destinations" in values:
        if not isinstance(values["destinations"], list):
            raise ValueError("destinations must be an array")
        values["destinations"] = tuple(values["destinations"])
    for key, default in (
        ("data_dir", "data"),
        ("index_dir", "data/index"),
        ("model_cache_dir", "data/models"),
    ):
        values[key] = (path.resolve().parent / values.get(key, default)).resolve()
    return RetrievalConfig(**values)
