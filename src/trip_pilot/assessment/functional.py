"""Explicit functional-only quality iteration, without rerunning the 50-request workload."""

import argparse
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from trip_pilot.agent.config import load_agent_config
from trip_pilot.agent.schemas import AgentRequest
from trip_pilot.agent.service import load_travel_agent
from trip_pilot.assessment.metrics import summarize
from trip_pilot.assessment.runner import execute, load_suite
from trip_pilot.assessment.runtime import environment, load_chunks
from trip_pilot.storage import digest, read_json, utc_now, write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--holdout", type=Path)
    parser.add_argument(
        "--case",
        action="append",
        help="Explicit diagnostic subset; original criteria are unchanged",
    )
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a new output directory; previous results are immutable")
    suite_path = args.holdout or Path("data/evaluation/cases.json")
    suite = read_json(suite_path) if args.holdout else load_suite(suite_path)
    if args.case:
        if not set(args.case) <= {case["id"] for case in suite["cases"]}:
            raise ValueError("Unknown diagnostic case ID")
        suite = {**suite, "cases": [case for case in suite["cases"] if case["id"] in args.case]}
    for case in suite["cases"]:
        AgentRequest.model_validate(case["request"])
        if not case.get("review") or "tools" not in case.get("expected", {}):
            raise ValueError("Define criteria before executing a case")
    args.output.mkdir(parents=True)
    config = load_agent_config(Path("travel_agent.toml"))
    run = {
        "created_at": utc_now(),
        "config": asdict(config),
        "environment": environment(),
        "suite_sha256": digest(suite_path.read_bytes()),
        "suite": suite,
        "mode": "sequential functional-only; no benchmark or independent semantic judge",
    }
    write_json(args.output / "run.json", run)
    start = perf_counter()
    agent = load_travel_agent(config)
    initialization = perf_counter() - start
    records, elapsed = execute(
        agent, suite["cases"], args.output / "functional.jsonl", load_chunks()
    )
    write_json(
        args.output / "summary.json",
        {"functional": summarize(records, elapsed), "initialization_seconds": initialization},
    )


if __name__ == "__main__":
    main()
