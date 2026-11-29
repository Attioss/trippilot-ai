"""Pure sequential benchmark aggregation; cached traces are never counted twice."""

import math
from collections import Counter, defaultdict
from statistics import mean, median
from typing import Any


def distribution(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"count": 0, "mean": None, "median": None, "p95": None, "max": None, "total": 0}
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("Timings must be nonnegative and finite")
    ordered = sorted(values)
    return {
        "count": len(values),
        "mean": mean(values),
        "median": median(values),
        "p95": ordered[math.ceil(0.95 * len(values)) - 1],
        "max": max(values),
        "total": sum(values),
    }


def request_metrics(output: dict[str, Any]) -> dict[str, Any]:
    metrics = [
        event.get("metrics", {})
        for event in output.get("llm_events", [])
        if not event.get("skipped")
    ]
    rag_nodes: list[dict[str, Any]] = []
    retries = 0
    for tool in output.get("tool_results", []):
        if tool["task"]["tool"] != "travel_knowledge" or tool.get("cached"):
            continue
        rag = tool.get("output", {})
        retries += rag.get("retry_count", 0)
        rag_nodes.extend(rag.get("trace", []))
        metrics.extend(
            event.get("details", {}).get("model_metrics", {}) for event in rag.get("trace", [])
        )
    return {
        "llm_calls": output.get("llm_calls", 0),
        "input_tokens": sum(item.get("prompt_eval_count", 0) for item in metrics),
        "output_tokens": sum(item.get("eval_count", 0) for item in metrics),
        "calls_with_token_metrics": sum("eval_count" in item for item in metrics),
        "retries": retries,
        "replans": output.get("replan_count", 0),
        "rag_nodes": rag_nodes,
    }


def summarize(records: list[dict[str, Any]], elapsed: float) -> dict[str, Any]:
    if not records or elapsed <= 0 or not math.isfinite(elapsed):
        raise ValueError("Nonempty records and positive elapsed time are required")
    main: dict[str, list[float]] = defaultdict(list)
    nested: dict[str, list[float]] = defaultdict(list)
    tools: dict[str, list[float]] = defaultdict(list)
    values = []
    for record in records:
        output = record.get("output", {})
        values.append(request_metrics(output))
        for event in output.get("trace", []):
            main[event["node"]].append(event["duration_seconds"])
        for event in values[-1]["rag_nodes"]:
            nested[event["node"]].append(event["duration_seconds"])
        for tool in output.get("tool_results", []):
            tools[tool["task"]["tool"] + ("_cached" if tool.get("cached") else "")].append(
                tool["duration_seconds"]
            )
    statuses = Counter(record.get("output", {}).get("status", "exception") for record in records)
    errors = sum(
        count
        for status, count in statuses.items()
        if status
        in {"exception", "model_error", "model_unavailable", "invalid_input", "retrieval_error"}
    )
    return {
        "requests": len(records),
        "elapsed_seconds": elapsed,
        "throughput_requests_per_second": len(records) / elapsed,
        "latency_seconds": distribution([record["wall_seconds"] for record in records]),
        "status_counts": dict(statuses),
        "error_rate": errors / len(records),
        "partial_rate": statuses["partial"] / len(records),
        "completion_rate": statuses["completed"] / len(records),
        "llm_calls": distribution([float(item["llm_calls"]) for item in values]),
        "input_tokens": sum(item["input_tokens"] for item in values),
        "output_tokens": sum(item["output_tokens"] for item in values),
        "calls_with_token_metrics": sum(item["calls_with_token_metrics"] for item in values),
        "retrieval_retries": sum(item["retries"] for item in values),
        "main_replans": sum(item["replans"] for item in values),
        "main_nodes_seconds": {key: distribution(value) for key, value in main.items()},
        "rag_nodes_seconds": {key: distribution(value) for key, value in nested.items()},
        "tools_seconds": {key: distribution(value) for key, value in tools.items()},
    }
