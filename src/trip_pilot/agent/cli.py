"""Single request or explicit sequential validation, reusing one loaded agent."""

import json
import logging
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from typing import Any

from trip_pilot.agent.config import load_agent_config
from trip_pilot.agent.service import load_travel_agent
from trip_pilot.rag.config import RetrievalError
from trip_pilot.storage import read_json, utc_now, write_json


def run_agent(
    config_path: Path,
    retrieval_path: Path,
    rag_path: Path,
    *,
    question: str | None,
    destination: str | None,
    constraints: list[str],
    requests_path: Path | None,
    output_path: Path | None,
) -> int:
    try:
        config = load_agent_config(config_path)
        started = perf_counter()
        agent = load_travel_agent(config, retrieval_path, rag_path)
        load_seconds = perf_counter() - started
        requests = (
            read_json(requests_path)["requests"]
            if requests_path
            else [
                {
                    "question": question or "",
                    "destination": destination,
                    "constraints": constraints,
                }
            ]
        )
        if not isinstance(requests, list) or not 1 <= len(requests) <= 20:
            raise ValueError("Provide 1..20 explicit requests; this command is not a load test")
        results = []
        for request in requests:
            result = agent.invoke(request)
            results.append(result)
            logging.info(
                "Agent %s: %s, replans=%s, llm_calls=%s, seconds=%.3f",
                result["original_request"],
                result["status"],
                result["replan_count"],
                result["llm_calls"],
                result["duration_seconds"],
            )
        response: dict[str, Any] = {
            "created_at": utc_now(),
            "config": asdict(config),
            "dependency_load_seconds": load_seconds,
            "results": results,
        }
        if output_path:
            write_json(output_path, response)
        if requests_path and output_path:
            print(
                json.dumps(
                    {
                        "output": str(output_path),
                        "dependency_load_seconds": load_seconds,
                        "results": [
                            {
                                key: result[key]
                                for key in (
                                    "original_request",
                                    "status",
                                    "replan_count",
                                    "llm_calls",
                                    "duration_seconds",
                                )
                            }
                            for result in results
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            print(json.dumps(response, ensure_ascii=False, indent=2))
        return int(
            any(
                result["status"] in {"invalid_input", "model_error", "model_unavailable"}
                for result in results
            )
        )
    except (OSError, ValueError, TypeError, KeyError, RetrievalError) as exc:
        logging.error("Agent initialization/validation failed: %s", exc)
        return 1
