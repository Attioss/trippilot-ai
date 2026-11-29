"""Reusable local-only ChatOllama client with schema validation and no hidden traces."""

import json
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from langchain_ollama import ChatOllama
from langsmith import tracing_context
from ollama import ResponseError
from pydantic import BaseModel

from trip_pilot.agentic_rag.config import AgenticRAGConfig


class ModelUnavailable(RuntimeError):
    """The local Ollama server/model could not complete a request."""


class ModelOutputError(RuntimeError):
    """A response failed the public decision schema or context bound."""

    def __init__(self, message: str, *, metrics: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.metrics = metrics or {}


@dataclass(frozen=True)
class Completion:
    value: dict[str, Any]
    metrics: dict[str, Any]


class DecisionClient(Protocol):
    def complete(
        self, system: str, payload: dict[str, Any], schema: type[BaseModel]
    ) -> Completion: ...


class OllamaDecisionClient:
    def __init__(self, config: AgenticRAGConfig) -> None:
        self.config = config
        self.chat = ChatOllama(
            model=config.model,
            base_url=config.endpoint,
            temperature=config.temperature,
            num_ctx=config.context_size,
            num_predict=config.output_tokens,
            reasoning=config.thinking,
            seed=0,
            keep_alive="10m",
            validate_model_on_init=False,
            client_kwargs={"timeout": config.timeout_seconds, "trust_env": False},
        )

    def complete(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> Completion:
        content = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        schema_text = json.dumps(schema.model_json_schema(), separators=(",", ":"))
        # UTF-8 bytes provide a conservative token upper bound without another tokenizer download.
        if (
            len((system + content + schema_text).encode()) + self.config.output_tokens + 256
            > self.config.context_size
        ):
            raise ModelOutputError("Decision prompt exceeds the conservative local context budget")
        try:
            with tracing_context(enabled=False):
                result = self.chat.with_structured_output(
                    schema, method="json_schema", include_raw=True
                ).invoke(
                    [
                        ("system", system + "\nOutput schema: " + schema_text),
                        ("human", content),
                    ],
                    config={"callbacks": []},
                )
        except (httpx.HTTPError, ConnectionError, TimeoutError, ResponseError) as exc:
            raise ModelUnavailable(f"Local Ollama request failed: {type(exc).__name__}") from exc
        except (ValueError, TypeError, RuntimeError) as exc:
            raise ModelOutputError(f"Local model invocation failed: {type(exc).__name__}") from exc
        if not isinstance(result, dict):
            raise ModelOutputError("Local model did not return a structured result envelope")
        metadata = getattr(result.get("raw"), "response_metadata", {})
        metrics = {
            key: metadata[key]
            for key in (
                "model",
                "total_duration",
                "load_duration",
                "prompt_eval_count",
                "eval_count",
                "prompt_eval_duration",
                "eval_duration",
                "done_reason",
            )
            if key in metadata
        }
        if result.get("parsing_error") is not None or result.get("parsed") is None:
            raise ModelOutputError(
                "Local model returned malformed structured output", metrics=metrics
            )
        parsed = result["parsed"]
        try:
            value = (
                parsed.model_dump(exclude_computed_fields=True)
                if isinstance(parsed, BaseModel)
                else schema.model_validate(parsed).model_dump(exclude_computed_fields=True)
            )
        except ValueError as exc:
            raise ModelOutputError(
                "Local model output failed schema validation", metrics=metrics
            ) from exc
        return Completion(value, metrics)
