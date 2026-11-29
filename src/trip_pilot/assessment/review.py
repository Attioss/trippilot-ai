"""Attach explicit coding-assistant evidence reviews to immutable functional records."""

import argparse
from collections import Counter
from pathlib import Path
from typing import Any

from trip_pilot.assessment.audit import read_records
from trip_pilot.storage import digest, read_json, write_json


def reviewed_results(root: Path, notes_path: Path) -> dict[str, Any]:
    notes = read_json(notes_path)
    profiles = {}
    for name, decisions in notes["profiles"].items():
        if notes["functional_sha256"][name] != digest(
            (root / name / "functional.jsonl").read_bytes()
        ):
            raise ValueError("Review notes belong to a different response artifact")
        records = read_records(root / name / "functional.jsonl")
        if set(decisions) != {row["case_id"] for row in records} or len(records) != 15:
            raise ValueError("Every original functional case needs an explicit review")
        rows = []
        for record in records:
            decision = decisions[record["case_id"]]
            if (
                decision["outcome"] not in {"pass", "partial", "fail"}
                or not decision["explanation"]
            ):
                raise ValueError("A review needs an outcome and explanation")
            if decision["outcome"] == "pass" and record["deterministic_review"]["failed_checks"]:
                raise ValueError("A pass cannot ignore predefined deterministic criteria")
            output = record["output"]
            rows.append(
                {
                    "case_id": record["case_id"],
                    "question": record["request"]["question"],
                    **decision,
                    "workflow_status": output["status"],
                    "latency_seconds": record["wall_seconds"],
                    "llm_calls": output["llm_calls"],
                    "deterministic_review": record["deterministic_review"],
                    "citations": output["response"].get("citations", []),
                    "budget": output["response"].get("budget"),
                    "tools": [item["task"]["tool"] for item in output["tool_results"]],
                    "replans": output["replan_count"],
                    "certified_acceptance": False,
                }
            )
        profiles[name] = {
            "counts": dict(Counter(row["outcome"] for row in rows)),
            "cases": rows,
            "raw_functional_sha256": digest((root / name / "functional.jsonl").read_bytes()),
        }
    return {
        "reviewer": notes["reviewer"],
        "independent_human_review": notes["independent_human_review"],
        "current_factual_truth": notes["current_factual_truth"],
        "profiles": profiles,
        "method": "Explicit source-and-rubric inspection by coding assistant; not independent labeled ground truth, not Qwen self-evaluation, not an accuracy estimate.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data/evaluation"))
    parser.add_argument("--notes", type=Path, default=Path("data/evaluation/review_notes.json"))
    parser.add_argument(
        "--output", type=Path, default=Path("data/evaluation/functional_reviews.json")
    )
    args = parser.parse_args()
    write_json(args.output, reviewed_results(args.root, args.notes))
