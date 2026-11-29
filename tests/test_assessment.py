"""Offline assertions for fixed workloads, audits and benchmark math; no live inference."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from trip_pilot.assessment.checks import check_result
from trip_pilot.assessment.metrics import distribution, request_metrics, summarize
from trip_pilot.assessment.runner import execute, load_suite


def test_fixed_suite_is_predefined_valid_and_mostly_new() -> None:
    suite = load_suite(Path("data/evaluation/cases.json"))
    assert len(suite["cases"]) == 15 and len(suite["workload"]) == 50
    assert sum(case.get("regression", False) for case in suite["cases"]) == 2
    assert {case["category"] for case in suite["cases"]} == {
        "simple",
        "complex",
        "budget",
        "difficult",
    }


@pytest.mark.parametrize("mutation", ["duplicate", "count", "reference", "rubric", "request"])
def test_invalid_suites_fail_before_service_execution(tmp_path: Path, mutation: str) -> None:
    suite = load_suite(Path("data/evaluation/cases.json"))
    if mutation == "duplicate":
        suite["cases"][1]["id"] = suite["cases"][0]["id"]
    elif mutation == "count":
        suite["workload"].pop()
    elif mutation == "reference":
        suite["workload"][0] = "absent"
    elif mutation == "rubric":
        suite["rubric_defined_before_execution"] = False
    else:
        suite["cases"][0]["request"]["question"] = ""
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(suite))
    with pytest.raises(ValueError):
        load_suite(path)


def test_nearest_rank_percentile_and_rates() -> None:
    assert distribution([float(i) for i in range(1, 51)]) == {
        "count": 50,
        "mean": 25.5,
        "median": 25.5,
        "p95": 48.0,
        "max": 50.0,
        "total": 1275.0,
    }
    rows = [
        {"wall_seconds": value, "output": {"status": status, "llm_calls": 2}}
        for value, status in [(1, "completed"), (2, "partial"), (3, "model_error")]
    ]
    result = summarize(rows, 10)
    assert result["throughput_requests_per_second"] == 0.3
    assert result["error_rate"] == result["partial_rate"] == result["completion_rate"] == 1 / 3
    assert result["llm_calls"]["total"] == 6
    assert distribution([])["p95"] is None


@pytest.mark.parametrize("values", [[-1.0], [float("nan")], [float("inf")]])
def test_invalid_measurements_rejected(values: list[float]) -> None:
    with pytest.raises(ValueError):
        distribution(values)


def test_cached_nested_metrics_are_not_double_counted() -> None:
    rag = {
        "retry_count": 1,
        "trace": [
            {
                "node": "grade_evidence",
                "duration_seconds": 0.5,
                "details": {"model_metrics": {"eval_count": 20, "prompt_eval_count": 100}},
            }
        ],
    }
    output = {
        "llm_calls": 2,
        "replan_count": 1,
        "llm_events": [
            {"metrics": {"eval_count": 10, "prompt_eval_count": 50}},
            {"skipped": True, "metrics": {"eval_count": 999}},
        ],
        "tool_results": [
            {"task": {"tool": "travel_knowledge"}, "output": rag},
            {"task": {"tool": "travel_knowledge"}, "output": rag, "cached": True},
        ],
    }
    metrics = request_metrics(output)
    assert metrics["input_tokens"] == 150 and metrics["output_tokens"] == 30
    assert metrics["retries"] == 1 and metrics["calls_with_token_metrics"] == 2
    assert len(metrics["rag_nodes"]) == 1


def test_runner_calls_once_per_row_and_records_exceptions_without_retry(tmp_path: Path) -> None:
    class FailingService:
        def __init__(self) -> None:
            self.calls = 0

        def invoke(self, request: Any) -> Any:
            self.calls += 1
            raise RuntimeError("Offline injected failure")

    service = FailingService()
    path = tmp_path / "raw.jsonl"
    cases = load_suite(Path("data/evaluation/cases.json"))["cases"][:2]
    records, elapsed = execute(service, cases, path, {})
    assert service.calls == 2 and elapsed > 0
    assert len(records) == len(path.read_text().splitlines()) == 2
    assert all(row["exception"]["type"] == "RuntimeError" for row in records)
    with pytest.raises(FileExistsError):
        execute(service, cases, path, {})
    assert service.calls == 2


def test_status_alone_does_not_pass_grounding_or_requested_tools() -> None:
    case = load_suite(Path("data/evaluation/cases.json"))["cases"][0]
    output = {"status": "completed", "original_request": case["request"]["question"]}
    review = check_result(case, output, {})
    assert "citation_count" in review["failed_checks"]
    assert "tool_selection" in review["failed_checks"]
    assert review["semantic_review_required"]


def test_altered_citation_or_source_fails_integrity() -> None:
    from test_travel_agent import evidence

    item = evidence()
    case = load_suite(Path("data/evaluation/cases.json"))["cases"][0]
    output = {
        "evidence": [copy.deepcopy(item)],
        "response": {
            "citations": [
                {
                    "evidence_id": item["chunk_id"],
                    "quote": "Fabricated historical claim",
                    "sources": item["sources"],
                }
            ]
        },
    }
    output["evidence"][0]["sources"][0]["revision_id"] = 99
    checks = check_result(case, output, {item["chunk_id"]: item})["checks"]
    assert not checks["citation_integrity"] and not checks["source_integrity"]


def test_comparison_reports_absolute_percentage_changes_and_zero_baseline() -> None:
    from trip_pilot.assessment.comparison import change

    assert change(100, 80) == {"before": 100, "after": 80, "absolute": -20, "percentage": -20}
    assert change(0, 2)["percentage"] is None


def test_bottleneck_totals_exclude_cached_traces_and_blocked_calls() -> None:
    from trip_pilot.assessment.comparison import execution_observations

    tool = {
        "task": {"tool": "travel_knowledge"},
        "output": {
            "trace": [
                {
                    "node": "grade_evidence",
                    "duration_seconds": 2,
                    "details": {"model_metrics": {"eval_duration": 1_000_000_000}},
                }
            ]
        },
    }
    result = execution_observations(
        [
            {
                "output": {
                    "llm_events": [
                        {"duration_seconds": 3, "metrics": {"eval_duration": 2_000_000_000}},
                        {"skipped": True, "duration_seconds": 9},
                    ],
                    "tool_results": [tool, {**tool, "cached": True}],
                    "execution_limits": {"blocked_decisions": ["rewrite_query"]},
                }
            }
        ]
    )
    assert result["main_decision_seconds"] == 3 and result["rag_decision_node_seconds"] == 2
    assert result["ollama_decode_seconds"] == 3
    assert result["retrieval_cache_hits"] == result["requests_with_blocked_decisions"] == 1


def test_recorded_run_audit_detects_tampering_without_requiring_correct_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from trip_pilot.assessment.audit import audit
    from trip_pilot.storage import digest, write_json

    class OfflineService:
        def invoke(self, request: Any) -> Any:
            return {
                "original_request": request["question"],
                "status": "needs_clarification",
                "tool_results": [],
                "llm_events": [],
                "trace": [],
                "evidence": [],
                "response": {"citations": []},
                "llm_calls": 0,
                "replan_count": 0,
            }

    suite_path = Path("data/evaluation/cases.json")
    suite = load_suite(suite_path)
    lookup = {case["id"]: case for case in suite["cases"]}
    service = OfflineService()
    execute(service, suite["cases"][:1], tmp_path / "warmup.jsonl", {})
    functional, ftime = execute(service, suite["cases"], tmp_path / "functional.jsonl", {})
    benchmark, btime = execute(
        service, [lookup[key] for key in suite["workload"]], tmp_path / "benchmark.jsonl", {}
    )
    write_json(
        tmp_path / "run.json",
        {
            "suite": suite,
            "suite_sha256": digest(suite_path.read_bytes()),
            "completed_at": "recorded",
            "environment": {"ollama_tags": {"models": [{"digest": "offline"}]}},
        },
    )
    write_json(
        tmp_path / "summary.json",
        {"functional": summarize(functional, ftime), "benchmark": summarize(benchmark, btime)},
    )
    monkeypatch.setattr("trip_pilot.assessment.audit.load_chunks", lambda: {})
    assert audit(tmp_path)["checks"][-1]["records"] == 50
    raw = tmp_path / "benchmark.jsonl"
    records = [json.loads(line) for line in raw.read_text().splitlines()]
    records[0]["output"]["llm_calls"] = 1
    raw.write_text("\n".join(json.dumps(row) for row in records) + "\n")
    with pytest.raises(ValueError, match="metrics do not reproduce"):
        audit(tmp_path)


def test_semantic_review_stays_provisional_and_cannot_override_failed_criteria(
    tmp_path: Path,
) -> None:
    from trip_pilot.assessment.review import reviewed_results
    from trip_pilot.storage import digest, write_json

    cases = load_suite(Path("data/evaluation/cases.json"))["cases"]
    directory = tmp_path / "offline"
    directory.mkdir()
    records = [
        {
            "case_id": case["id"],
            "request": case["request"],
            "wall_seconds": 1,
            "output": {
                "status": "completed",
                "llm_calls": 0,
                "tool_results": [],
                "replan_count": 0,
                "response": {},
            },
            "deterministic_review": {"failed_checks": ["tool_selection"]},
        }
        for case in cases
    ]
    (directory / "functional.jsonl").write_text("\n".join(json.dumps(row) for row in records))
    notes = {
        "functional_sha256": {"offline": digest((directory / "functional.jsonl").read_bytes())},
        "reviewer": "Offline reviewer fixture",
        "independent_human_review": "not performed",
        "current_factual_truth": "not checked",
        "profiles": {
            "offline": {
                case["id"]: {"outcome": "fail", "explanation": "No tool/evidence"} for case in cases
            }
        },
    }
    notes_path = tmp_path / "notes.json"
    write_json(notes_path, notes)
    result = reviewed_results(tmp_path, notes_path)
    assert result["profiles"]["offline"]["counts"] == {"fail": 15}
    assert not result["profiles"]["offline"]["cases"][0]["certified_acceptance"]
    notes["profiles"]["offline"]["f01"]["outcome"] = "pass"
    write_json(notes_path, notes)
    with pytest.raises(ValueError, match="cannot ignore"):
        reviewed_results(tmp_path, notes_path)
