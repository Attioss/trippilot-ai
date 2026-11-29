"""Bounded main-workflow configuration; reuse the existing local LLM adapter."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from trip_pilot.agentic_rag.config import AgenticRAGConfig


@dataclass(frozen=True)
class AgentConfig:
    max_replans: int = 1
    max_tasks: int = 4
    response_context_bytes: int = 6500
    model: str = "qwen3:8b"
    endpoint: str = "http://ollama:11434"
    context_size: int = 16384
    output_tokens: int = 1200
    timeout_seconds: float = 90.0
    temperature: float = 0.0
    thinking: bool = False
    verification_thinking: bool = False
    max_llm_calls: int | None = None
    early_termination: bool = False

    def __post_init__(self) -> None:
        if self.max_llm_calls is not None and (
            type(self.max_llm_calls) is not int or not 3 <= self.max_llm_calls <= 64
        ):
            raise ValueError("max_llm_calls must be null or an integer from 3 to 64")
        if any(
            type(value) is not bool
            for value in (self.early_termination, self.verification_thinking)
        ):
            raise ValueError("early_termination and verification_thinking must be booleans")
        if (
            type(self.max_replans) is not int
            or type(self.max_tasks) is not int
            or not 0 <= self.max_replans <= 2
            or not 1 <= self.max_tasks <= 6
        ):
            raise ValueError("Expected 0..2 replans and 1..6 tasks")
        if (
            type(self.response_context_bytes) is not int
            or not 1000 <= self.response_context_bytes <= 10000
        ):
            raise ValueError("Response evidence budget must be 1000..10000 bytes")
        self.llm_config()

    def llm_config(self) -> AgenticRAGConfig:
        return AgenticRAGConfig(
            model=self.model,
            endpoint=self.endpoint,
            context_size=self.context_size,
            output_tokens=self.output_tokens,
            timeout_seconds=self.timeout_seconds,
            temperature=self.temperature,
            thinking=self.thinking,
        )


def load_agent_config(path: Path) -> AgentConfig:
    with path.open("rb") as stream:
        return AgentConfig(**tomllib.load(stream))
