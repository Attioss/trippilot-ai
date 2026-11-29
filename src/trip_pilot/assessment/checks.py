"""Deterministic checks are integrity checks, not independent semantic ground truth."""

from decimal import Decimal
from typing import Any

from trip_pilot.agent.budget import BudgetInput, calculate_budget


def check_result(
    case: dict[str, Any], output: dict[str, Any], chunks: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    expected = case["expected"]
    tools = output.get("tool_results", [])
    checks["tool_selection"] = {item["task"]["tool"] for item in tools} == set(expected["tools"])
    checks["original_request"] = output.get("original_request") == case["request"]["question"]
    citations = output.get("response", {}).get("citations", [])
    checks["citation_count"] = len(citations) >= expected.get("min_citations", 0)
    checks["source_integrity"] = all(
        item["chunk_id"] in chunks
        and all(
            item.get(key) == chunks[item["chunk_id"]].get(key)
            for key in ("text", "sources", "token_count", "kind")
        )
        for item in output.get("evidence", [])
    )
    checks["citation_integrity"] = all(
        item["evidence_id"] in chunks
        and item["quote"] in chunks[item["evidence_id"]]["text"]
        and item["sources"] == chunks[item["evidence_id"]]["sources"]
        for item in citations
    )
    checks["trace_order"] = [item["order"] for item in output.get("trace", [])] == list(
        range(1, len(output.get("trace", [])) + 1)
    )
    checks["arithmetic_reproduction"] = all(
        calculate_budget(BudgetInput.model_validate(item["input"])).model_dump() == item["output"]
        for item in tools
        if item["task"]["tool"] == "calculate_budget" and item.get("output")
    )
    budget = output.get("response", {}).get("budget") or {}
    for key in ("budget_min", "budget_max"):
        if key in expected:
            actual = budget.get("known_subtotal_" + ("min" if key.endswith("min") else "max"))
            checks[key] = actual is not None and Decimal(actual) == Decimal(expected[key])
    if "budget_status" in expected:
        checks["budget_status"] = budget.get("status") == expected["budget_status"]
    if expected.get("unknown_prices"):
        checks["unknown_preserved"] = bool(budget.get("unknown_costs")) and all(
            item.get("total_min") is None and item.get("total_max") is None
            for item in budget.get("itemized", [])
            if item.get("unknown_reason")
        )
    if "budget_history" in expected:
        checks["budget_history"] = [
            item["output"].get("known_subtotal_min")
            for item in tools
            if item["task"]["tool"] == "calculate_budget"
        ] == expected["budget_history"]
    if "status" in expected:
        checks["expected_status"] = output.get("status") == expected["status"]
    if "max_calls" in expected:
        checks["call_bound"] = output.get("llm_calls", 0) <= expected["max_calls"]
    if "min_replans" in expected:
        checks["replanning"] = output.get("replan_count", 0) >= expected["min_replans"]
    if "days" in expected:
        checks["day_coverage"] = set(expected["days"]) <= {item.get("day") for item in citations}
    return {
        "checks": checks,
        "failed_checks": [key for key, passed in checks.items() if not passed],
        "semantic_review_required": True,
        "rubric": case["review"],
        "workflow_status_is_correctness": False,
    }
