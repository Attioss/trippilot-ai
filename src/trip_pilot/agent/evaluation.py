"""Audit recorded live responses against immutable index metadata; no model calls."""

import json
from collections import defaultdict
from pathlib import Path
from statistics import median
from typing import Any

from trip_pilot.agent.budget import BudgetInput, calculate_budget
from trip_pilot.storage import digest, read_json, write_json


def _timings(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"count": 0, "median_ms": None, "min_ms": None, "max_ms": None}
    return {
        "count": len(values),
        "median_ms": median(values) * 1000,
        "min_ms": min(values) * 1000,
        "max_ms": max(values) * 1000,
    }


def audit_run(path: Path, index_dir: Path = Path("data/index")) -> dict[str, Any]:
    run = read_json(path)
    manifest = read_json(index_dir / "manifest.json")
    # The active generation is selected by the existing index manifest, never by directory scanning.
    artifacts = manifest["artifacts"]
    chunks_path = index_dir / artifacts["chunks"]["path"]
    vectors_path = index_dir / artifacts["vectors"]["path"]
    assert digest(chunks_path.read_bytes()) == artifacts["chunks"]["sha256"]
    assert digest(vectors_path.read_bytes()) == artifacts["vectors"]["sha256"]
    chunks = {
        item["chunk_id"]: item
        for item in (
            json.loads(line) for line in chunks_path.read_text(encoding="utf-8").splitlines()
        )
    }
    timing: dict[str, list[float]] = defaultdict(list)
    nested: dict[str, list[float]] = defaultdict(list)
    tools: dict[str, list[float]] = defaultdict(list)
    decisions: dict[str, list[float]] = defaultdict(list)
    uncached_tools: dict[str, list[float]] = defaultdict(list)
    tokens: dict[str, int] = defaultdict(int)
    records = []
    for result in run["results"]:
        main_calls = len(result["llm_events"])
        nested_calls = 0
        for event in result["trace"]:
            timing[event["node"]].append(event["duration_seconds"])
        assert [event["order"] for event in result["trace"]] == list(
            range(1, len(result["trace"]) + 1)
        )
        for event in result["llm_events"]:
            decisions[event["node"]].append(event["duration_seconds"])
            for key in ("prompt_eval_count", "eval_count"):
                tokens[key] += event.get("metrics", {}).get(key, 0)
        for tool in result["tool_results"]:
            name = tool["task"]["tool"]
            tools[name].append(tool["duration_seconds"])
            uncached_tools[name + ("_cached" if tool.get("cached") else "")].append(
                tool["duration_seconds"]
            )
            if name == "calculate_budget" and tool["output"]:
                recomputed = calculate_budget(
                    BudgetInput.model_validate(tool["input"])
                ).model_dump()
                assert recomputed == tool["output"], "Recorded arithmetic does not reproduce"
            if name == "travel_knowledge" and tool["output"]:
                rag = tool["output"]
                nested_calls += tool.get("llm_calls", rag["llm_calls"])
                if tool.get("cached"):
                    original = result["tool_results"][tool["cache_origin_result"]]
                    assert original["output"] == rag
                    continue
                for event in rag["trace"]:
                    nested[event["node"]].append(event["duration_seconds"])
                    for key in ("prompt_eval_count", "eval_count"):
                        tokens[key] += event.get("details", {}).get("model_metrics", {}).get(key, 0)
        assert main_calls + nested_calls == result["llm_calls"]
        for item in result["evidence"]:
            original = chunks[item["chunk_id"]]
            for key in ("text", "kind", "sources", "token_count"):
                assert item[key] == original[key], f"Modified evidence: {key}"
        for citation in result["response"]["citations"]:
            original = chunks[citation["evidence_id"]]
            assert citation["quote"] in original["text"]
            assert citation["sources"] == original["sources"]
        records.append(
            {
                "question": result["original_request"],
                "status": result["status"],
                "seconds": result["duration_seconds"],
                "llm_calls": result["llm_calls"],
                "main_llm_calls": main_calls,
                "nested_llm_calls": nested_calls,
                "replans": result["replan_count"],
                "tools": [item["task"]["tool"] for item in result["tool_results"]],
                "citations": len(result["response"]["citations"]),
                "cache_hits": sum(bool(item.get("cached")) for item in result["tool_results"]),
                "budget_status": (result["response"].get("budget") or {}).get("status"),
                "node_order": [item["node"] for item in result["trace"]],
            }
        )
    return {
        "index_fingerprint": manifest["fingerprint"],
        "chunks_sha256": digest(chunks_path.read_bytes()),
        "vectors_sha256": digest(vectors_path.read_bytes()),
        "requests": records,
        "main_nodes": {key: _timings(value) for key, value in timing.items()},
        "rag_nodes": {key: _timings(value) for key, value in nested.items()},
        "tools": {key: _timings(value) for key, value in tools.items()},
        "tool_executions": {key: _timings(value) for key, value in uncached_tools.items()},
        "main_llm_decisions": {key: _timings(value) for key, value in decisions.items()},
        "llm_tokens": dict(tokens),
        "llm_calls": sum(item["llm_calls"] for item in records),
        "model_backed_latency": _timings(
            [item["seconds"] for item in records if item["llm_calls"]]
        ),
        "audit": "Evidence, citations, arithmetic, call counts and trace order validated",
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    summary = audit_run(arguments.input)
    write_json(arguments.output, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
