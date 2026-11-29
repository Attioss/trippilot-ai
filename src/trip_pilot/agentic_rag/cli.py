"""Run one evidence request or an explicit local validation suite."""

import json
import logging
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Any

from trip_pilot.agentic_rag.config import load_agentic_config
from trip_pilot.agentic_rag.schemas import RAGInput
from trip_pilot.agentic_rag.service import load_rag_subgraph
from trip_pilot.rag.config import RetrievalError
from trip_pilot.storage import read_json, utc_now, write_json


def run_agentic(
    config_path: Path,
    retrieval_config_path: Path,
    *,
    question: str | None = None,
    destination: str = "Budapest",
    constraints: list[str] | None = None,
    requests_path: Path | None = None,
    output_path: Path | None = None,
) -> int:
    try:
        config = load_agentic_config(config_path)
        started = perf_counter()
        service = load_rag_subgraph(config, retrieval_config_path)
        load_seconds = perf_counter() - started
        response: dict[str, Any]
        if requests_path:
            requests = read_json(requests_path)["requests"]
            if not isinstance(requests, list) or not requests:
                raise ValueError("requests must be a nonempty array")
            results = []
            for request in requests:
                result = service.invoke(request)
                results.append(result)
                logging.info(
                    "RAG %s: %s, attempts=%s, llm_calls=%s, seconds=%.3f",
                    request.get("question"),
                    result["status"],
                    result["retrieval_attempts"],
                    result["llm_calls"],
                    result["duration_seconds"],
                )
            response = {
                "created_at": utc_now(),
                "config": asdict(config),
                "dependency_load_seconds": load_seconds,
                "versions": {
                    name: version(name)
                    for name in (
                        "langgraph",
                        "langchain-ollama",
                        "langchain-core",
                        "ollama",
                        "pydantic",
                    )
                },
                "results": results,
            }
        else:
            request_input: RAGInput = {
                "question": question or "",
                "destination": destination,
                "constraints": constraints or [],
            }
            response = dict(service.invoke(request_input))
            response["dependency_load_seconds"] = load_seconds
        if output_path:
            write_json(output_path, response)
        display = response
        if requests_path and output_path:
            display = {
                **{key: value for key, value in response.items() if key != "results"},
                "output_path": str(output_path),
                "results": [
                    {
                        key: item[key]
                        for key in (
                            "original_question",
                            "status",
                            "summary",
                            "retry_count",
                            "retrieval_attempts",
                            "llm_calls",
                            "duration_seconds",
                        )
                    }
                    for item in response["results"]
                ],
            }
        print(json.dumps(display, ensure_ascii=False, indent=2))
        if requests_path:
            return (
                1
                if any(
                    item["status"] in {"model_error", "model_unavailable", "retrieval_error"}
                    for item in response["results"]
                )
                else 0
            )
        return (
            1
            if response["status"]
            in {
                "invalid_input",
                "unsupported_destination",
                "model_error",
                "model_unavailable",
                "retrieval_error",
            }
            else 0
        )
    except (RetrievalError, OSError, ValueError, TypeError, KeyError) as exc:
        logging.error("RAG initialization failed: %s", exc)
        return 1
