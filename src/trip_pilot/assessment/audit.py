"""Verify immutable recorded runs without inference; retain hashes outside raw directories."""

import argparse
import json
import math
from pathlib import Path
from typing import Any

from trip_pilot.assessment.checks import check_result
from trip_pilot.assessment.metrics import request_metrics, summarize
from trip_pilot.assessment.runner import load_suite
from trip_pilot.assessment.runtime import load_chunks
from trip_pilot.storage import digest, read_json, write_json


def read_records(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def audit(path: Path, suite_path: Path = Path("data/evaluation/cases.json")) -> dict[str, Any]:
    run = read_json(path / "run.json")
    suite = load_suite(suite_path)
    if run["suite"] != suite or run["suite_sha256"] != digest(suite_path.read_bytes()):
        raise ValueError("The predefined acceptance suite changed")
    if not run.get("completed_at"):
        raise ValueError("Run is incomplete")
    chunks = load_chunks()
    cases = {case["id"]: case for case in suite["cases"]}
    summary = read_json(path / "summary.json")
    checks = []
    for split, ids in (
        ("warmup", [suite["cases"][0]["id"]]),
        ("functional", list(cases)),
        ("benchmark", suite["workload"]),
    ):
        records = read_records(path / f"{split}.jsonl")
        if len(records) != len(ids):
            raise ValueError(f"Wrong {split} record count")
        for order, (row, key) in enumerate(zip(records, ids, strict=True), 1):
            if (
                row["order"] != order
                or row["case_id"] != key
                or row["request"] != cases[key]["request"]
            ):
                raise ValueError("Record order/input does not match fixed workload")
            if not math.isfinite(row["wall_seconds"]) or row["wall_seconds"] < 0:
                raise ValueError("Invalid wall time")
            if "output" not in row:
                if "exception" not in row:
                    raise ValueError("Missing output and failure record")
                continue
            output = row["output"]
            review = check_result(cases[key], output, chunks)
            if review != row["deterministic_review"] or request_metrics(output) != row["metrics"]:
                raise ValueError("Recorded review/metrics do not reproduce")
            integrity = {
                key: value
                for key, value in review["checks"].items()
                if key
                in {
                    "original_request",
                    "source_integrity",
                    "citation_integrity",
                    "trace_order",
                    "arithmetic_reproduction",
                }
            }
            if not all(integrity.values()):
                raise ValueError(f"Integrity check failed: {integrity}")
            main_calls = sum(not event.get("skipped", False) for event in output["llm_events"])
            nested_calls = sum(
                tool.get("llm_calls", tool.get("output", {}).get("llm_calls", 0))
                for tool in output["tool_results"]
                if tool["task"]["tool"] == "travel_knowledge" and not tool.get("cached")
            )
            if output["llm_calls"] != main_calls + nested_calls:
                raise ValueError("Main/nested call counts disagree")
            limits = output.get("execution_limits")
            if limits is not None and (
                limits["used"] != output["llm_calls"]
                or limits["max_llm_calls"] is not None
                and output["llm_calls"] > limits["max_llm_calls"]
            ):
                raise ValueError("Request-wide call allowance/accounting mismatch")
            for tool in output["tool_results"]:
                if tool["task"]["tool"] != "travel_knowledge" or not tool.get("output"):
                    continue
                nested = tool["output"]["trace"]
                if [event["order"] for event in nested] != list(range(1, len(nested) + 1)):
                    raise ValueError("Nested trace order mismatch")
                if (
                    tool.get("cached")
                    and tool["output"]
                    != output["tool_results"][tool["cache_origin_result"]]["output"]
                ):
                    raise ValueError("Reused retrieval output changed")
        if split != "warmup":
            recomputed = summarize(records, summary[split]["elapsed_seconds"])
            if recomputed != summary[split]:
                raise ValueError("Saved summary does not reproduce from raw records")
        checks.append({"split": split, "records": len(records), "integrity": "passed"})
    return {
        "run": str(path),
        "suite_sha256": run["suite_sha256"],
        "checks": checks,
        "raw_sha256": {
            item.name: digest(item.read_bytes())
            for item in sorted(path.iterdir())
            if item.is_file()
        },
        "model_digest": run["environment"]["ollama_tags"]["models"][0]["digest"],
        "note": "Integrity and arithmetic audit only; no semantic correctness claim.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = audit(args.input)
    write_json(args.output, result)
    print(json.dumps(result, indent=2))
