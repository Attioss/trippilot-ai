"""Reproducible opt-in real-service runs, kept separate from offline unit tests."""

import argparse
import json
import threading
from collections import Counter
from dataclasses import asdict, replace
from pathlib import Path
from time import perf_counter
from typing import Any, Protocol

from trip_pilot.agent.config import load_agent_config
from trip_pilot.agent.schemas import AgentRequest
from trip_pilot.agent.service import disable_external_telemetry, load_travel_agent
from trip_pilot.assessment.checks import check_result
from trip_pilot.assessment.metrics import request_metrics, summarize
from trip_pilot.assessment.runtime import environment, load_chunks, observation
from trip_pilot.storage import digest, read_json, utc_now, write_json


class Service(Protocol):
    def invoke(self, request: Any) -> Any: ...


def load_suite(path: Path) -> dict[str, Any]:
    suite = read_json(path)
    cases = suite["cases"]
    if len(cases) != 15 or len({case["id"] for case in cases}) != 15:
        raise ValueError("Assessment requires exactly 15 distinct cases")
    for case in cases:
        AgentRequest.model_validate(case["request"])
        if not case.get("review") or not isinstance(case.get("expected", {}).get("tools"), list):
            raise ValueError("Define acceptance criteria before execution")
    if len(suite["workload"]) != 50 or not set(suite["workload"]) <= {case["id"] for case in cases}:
        raise ValueError("Define exactly 50 workload case references")
    if suite.get("rubric_defined_before_execution") is not True:
        raise ValueError("Acceptance rubric must precede execution")
    return suite


def execute(
    service: Service, cases: list[dict[str, Any]], path: Path, chunks: dict[str, dict[str, Any]]
) -> tuple[list[dict[str, Any]], float]:
    """One call per row, no retries or result substitution by the runner."""
    if path.exists():
        raise FileExistsError("Refusing to overwrite raw assessment results")
    path.parent.mkdir(parents=True, exist_ok=True)
    records = []
    started = perf_counter()
    with path.open("x", encoding="utf-8") as stream:
        for order, case in enumerate(cases, 1):
            begin = perf_counter()
            record: dict[str, Any] = {
                "order": order,
                "case_id": case["id"],
                "request": case["request"],
                "started_at": utc_now(),
            }
            try:
                record["output"] = service.invoke(case["request"])
            except Exception as exc:
                # Persist the failure, continue the fixed sequence, never retry it invisibly.
                record["exception"] = {"type": type(exc).__name__, "message": str(exc)}
            record["wall_seconds"] = perf_counter() - begin
            if "output" in record:
                record["metrics"] = request_metrics(record["output"])
                record["deterministic_review"] = check_result(case, record["output"], chunks)
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            stream.flush()
            records.append(record)
            print(
                json.dumps(
                    {
                        "file": path.name,
                        "order": order,
                        "case": case["id"],
                        "status": record.get("output", {}).get("status", "exception"),
                        "seconds": round(record["wall_seconds"], 3),
                        "calls": record.get("metrics", {}).get("llm_calls", 0),
                    }
                ),
                flush=True,
            )
    return records, perf_counter() - started


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("baseline", "optimized"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--suite", type=Path, default=Path("data/evaluation/cases.json"))
    arguments = parser.parse_args()
    suite = load_suite(arguments.suite)
    if arguments.output.exists():
        raise ValueError("Use a new output directory; raw runs are immutable")
    arguments.output.mkdir(parents=True)
    disable_external_telemetry()
    config = load_agent_config(Path("travel_agent.toml"))
    if arguments.profile == "baseline":
        config = replace(config, max_llm_calls=None, early_termination=False)
    before = environment()
    started = perf_counter()
    service = load_travel_agent(config)
    initialization = perf_counter() - started
    chunks = load_chunks()
    stop = threading.Event()
    samples: list[dict[str, Any]] = []

    def sample() -> None:
        while not stop.is_set():
            samples.append(observation())
            stop.wait(2)

    monitor = threading.Thread(target=sample, daemon=True)
    monitor.start()
    run = {
        "created_at": utc_now(),
        "profile": arguments.profile,
        "config": asdict(config),
        "suite": suite,
        "suite_sha256": digest(arguments.suite.read_bytes()),
        "environment": before,
        "initialization_seconds": initialization,
        "mode": "sequential, one reused service, no concurrent-user simulation",
        "p95_method": "nearest rank: sorted[ceil(0.95*n)-1]",
        "warmup": "one f01 call, then 15 functional cases, then fixed 50-request benchmark",
        "category_counts": dict(
            Counter(
                next(case["category"] for case in suite["cases"] if case["id"] == key)
                for key in suite["workload"]
            )
        ),
    }
    write_json(arguments.output / "run.json", run)
    try:
        warmup, _ = execute(service, [suite["cases"][0]], arguments.output / "warmup.jsonl", chunks)
        functional, ftime = execute(
            service, suite["cases"], arguments.output / "functional.jsonl", chunks
        )
        by_id = {case["id"]: case for case in suite["cases"]}
        benchmark, btime = execute(
            service,
            [by_id[key] for key in suite["workload"]],
            arguments.output / "benchmark.jsonl",
            chunks,
        )
        write_json(
            arguments.output / "summary.json",
            {
                "functional": summarize(functional, ftime),
                "benchmark": summarize(benchmark, btime),
                "warmup_seconds": warmup[0]["wall_seconds"],
                "initialization_seconds": initialization,
            },
        )
        run["completed_at"] = utc_now()
    finally:
        stop.set()
        monitor.join(timeout=12)
        write_json(
            arguments.output / "resources.json", {"sample_interval_seconds": 2, "samples": samples}
        )
        run["final_observation"] = observation()
        write_json(arguments.output / "run.json", run)


if __name__ == "__main__":
    main()
