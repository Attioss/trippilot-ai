"""Compare recorded sequential workloads without asserting causality or answer accuracy."""

import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any

from trip_pilot.assessment.audit import audit, read_records
from trip_pilot.storage import read_json, write_json


def change(before: float, after: float) -> dict[str, float | None]:
    return {
        "before": before,
        "after": after,
        "absolute": after - before,
        "percentage": 100 * (after - before) / before if before else None,
    }


def execution_observations(records: list[dict[str, Any]]) -> dict[str, Any]:
    main_seconds = 0.0
    nested_seconds = 0.0
    metadata: list[dict[str, Any]] = []
    main_stops = rag_stops = cache_hits = blocked = 0
    for record in records:
        output = record.get("output", {})
        blocked += bool(output.get("execution_limits", {}).get("blocked_decisions"))
        main_stops += sum(
            bool(event.get("details", {}).get("early_termination"))
            for event in output.get("trace", [])
        )
        for event in output.get("llm_events", []):
            if not event.get("skipped"):
                main_seconds += event["duration_seconds"]
                metadata.append(event.get("metrics", {}))
        for tool in output.get("tool_results", []):
            if tool.get("cached"):
                cache_hits += 1
                continue
            if tool["task"]["tool"] != "travel_knowledge":
                continue
            for event in tool.get("output", {}).get("trace", []):
                rag_stops += bool(event.get("details", {}).get("early_termination"))
                if event["node"] in {"grade_evidence", "rewrite_query"}:
                    nested_seconds += event["duration_seconds"]
                    metadata.append(event.get("details", {}).get("model_metrics", {}))
    return {
        "main_decision_seconds": main_seconds,
        "rag_decision_node_seconds": nested_seconds,
        "ollama_decode_seconds": sum(item.get("eval_duration", 0) for item in metadata) / 1e9,
        "ollama_prompt_eval_seconds": sum(item.get("prompt_eval_duration", 0) for item in metadata)
        / 1e9,
        "ollama_load_seconds": sum(item.get("load_duration", 0) for item in metadata) / 1e9,
        "main_early_stop_events": main_stops,
        "rag_same_context_stop_events": rag_stops,
        "requests_with_blocked_decisions": blocked,
        "retrieval_cache_hits": cache_hits,
    }


def resource_summary(path: Path) -> dict[str, Any]:
    samples = read_json(path / "resources.json")["samples"]
    if not samples:
        return {"samples": 0}
    elapsed = (
        datetime.fromisoformat(samples[-1]["at"]) - datetime.fromisoformat(samples[0]["at"])
    ).total_seconds()
    cpu = samples[-1]["process_cpu_seconds"] - samples[0]["process_cpu_seconds"]
    residents = [
        model.get("size_vram", 0)
        for sample in samples
        for model in sample.get("ollama_ps", {}).get("models", [])
    ]
    return {
        "samples": len(samples),
        "interval_seconds": elapsed,
        "process_cpu_seconds_delta": cpu,
        "process_cpu_percent_one_core": 100 * cpu / elapsed if elapsed > 0 else None,
        "process_peak_rss_kib": max(sample["process_peak_rss_kib"] for sample in samples),
        "cgroup_memory_peak_bytes": max(
            int(sample["cgroup_memory.current"])
            for sample in samples
            if "cgroup_memory.current" in sample
        ),
        "ollama_max_resident_vram_bytes": max(residents) if residents else None,
        "scope": "Warmup + functional + benchmark; app process CPU excludes separate Ollama process. Cgroup RAM includes other app processes/cache.",
    }


def compare(before: Path, after: Path) -> dict[str, Any]:
    old_run, new_run = read_json(before / "run.json"), read_json(after / "run.json")
    if old_run["suite_sha256"] != new_run["suite_sha256"]:
        raise ValueError("Cannot compare changed workloads or criteria")
    old, new = (
        read_json(before / "summary.json")["benchmark"],
        read_json(after / "summary.json")["benchmark"],
    )
    comparable = {
        key: old_run["environment"][key] == new_run["environment"][key]
        for key in (
            "cpu_model",
            "cpu_count",
            "versions",
            "index_fingerprint",
            "verified_artifact_hashes",
            "ollama_version",
        )
    }
    comparable["model_digest"] = (
        old_run["environment"]["ollama_tags"]["models"][0]["digest"]
        == new_run["environment"]["ollama_tags"]["models"][0]["digest"]
    )
    if not all(comparable.values()):
        raise ValueError("Runtime/model/corpus conditions differ; inspect before comparing")
    metrics = {
        "latency_" + key + "_seconds": change(
            old["latency_seconds"][key], new["latency_seconds"][key]
        )
        for key in ("mean", "median", "p95", "max", "total")
    }
    for key in (
        "elapsed_seconds",
        "throughput_requests_per_second",
        "input_tokens",
        "output_tokens",
        "error_rate",
        "partial_rate",
        "completion_rate",
        "retrieval_retries",
        "main_replans",
    ):
        metrics[key] = change(old[key], new[key])
    metrics["llm_calls_total"] = change(old["llm_calls"]["total"], new["llm_calls"]["total"])
    old_rows, new_rows = (
        read_records(before / "benchmark.jsonl"),
        read_records(after / "benchmark.jsonl"),
    )
    by_case = {}
    for key in dict.fromkeys(row["case_id"] for row in old_rows):
        left, right = (
            [row for row in old_rows if row["case_id"] == key],
            [row for row in new_rows if row["case_id"] == key],
        )
        by_case[key] = {
            "requests": len(left),
            "mean_seconds": change(
                mean(row["wall_seconds"] for row in left),
                mean(row["wall_seconds"] for row in right),
            ),
            "llm_calls": change(
                sum(row["metrics"]["llm_calls"] for row in left),
                sum(row["metrics"]["llm_calls"] for row in right),
            ),
            "statuses_before": dict(Counter(row["output"]["status"] for row in left)),
            "statuses_after": dict(Counter(row["output"]["status"] for row in right)),
        }
    return {
        "comparable_conditions": comparable,
        "metrics": metrics,
        "per_case": by_case,
        "resources_before": resource_summary(before),
        "resources_after": resource_summary(after),
        "execution_before": execution_observations(old_rows),
        "execution_after": execution_observations(new_rows),
        "before_integrity": audit(before),
        "after_integrity": audit(after),
        "causality": "Combined behavioral fixes and independently configurable performance controls; no isolated live ablation. One run per profile, sequential only; no significance or concurrency claim.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = compare(args.before, args.after)
    write_json(args.output, result)
    print(json.dumps(result["metrics"], indent=2))
