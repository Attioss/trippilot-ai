"""Bounded graph execution and local Ollama configuration."""

import math
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


@dataclass(frozen=True)
class AgenticRAGConfig:
    model: str = "qwen3:8b"
    endpoint: str = "http://ollama:11434"
    temperature: float = 0.0
    context_size: int = 8192
    output_tokens: int = 384
    timeout_seconds: float = 60.0
    thinking: bool = False
    top_k: int = 6
    max_retries: int = 1
    evidence_context_bytes: int = 4800
    max_evidence_chunks: int = 6
    early_termination: bool = False

    def __post_init__(self) -> None:
        endpoint = urlparse(self.endpoint)
        if (
            endpoint.scheme not in {"http", "https"}
            or endpoint.hostname
            not in {"ollama", "localhost", "127.0.0.1", "::1", "host.docker.internal"}
            or endpoint.username
            or endpoint.password
            or endpoint.query
            or endpoint.fragment
            or endpoint.path not in {"", "/"}
        ):
            raise ValueError("endpoint must be a local Ollama server URL")
        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("model must be nonempty")
        for key in (
            "context_size",
            "output_tokens",
            "top_k",
            "evidence_context_bytes",
            "max_evidence_chunks",
        ):
            if type(getattr(self, key)) is not int or getattr(self, key) < 1:
                raise ValueError(f"{key} must be a positive integer")
        if type(self.max_retries) is not int or not 0 <= self.max_retries <= 3:
            raise ValueError("max_retries must be between zero and three")
        if not math.isfinite(self.temperature) or not 0 <= self.temperature <= 2:
            raise ValueError("temperature must be between zero and two")
        if not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive and finite")
        if type(self.early_termination) is not bool:
            raise ValueError("early_termination must be a boolean")
        if type(self.thinking) is not bool:
            raise ValueError("thinking must be a boolean")
        if self.evidence_context_bytes + self.output_tokens + 1024 >= self.context_size:
            raise ValueError("context_size must reserve room for prompts, schema and output")


def load_agentic_config(path: Path) -> AgenticRAGConfig:
    with path.open("rb") as handle:
        return AgenticRAGConfig(**tomllib.load(handle))
