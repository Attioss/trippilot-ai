"""Pure UI projections and isolated submission lifecycle; no live backend or network."""

from copy import deepcopy
from typing import Any

import pytest

from trip_pilot.ui.presentation import (
    amount,
    budget_view,
    plain_markdown,
    public_data,
    safe_url,
    usage,
)
from trip_pilot.ui.resources import SharedAgent, get_agent_resource
from trip_pilot.ui.state import (
    HISTORY,
    PENDING,
    clear_conversation,
    finish_request,
    friendly_error,
    initialize,
    queue_request,
    take_request,
)


def budget(**changes: Any) -> dict[str, Any]:
    return {
        "status": "partially_priced",
        "currency": "EUR",
        "budget": "100",
        "known_subtotal_min": "80",
        "known_subtotal_max": "90",
        "unknown_costs": ["admission"],
        "itemized": [
            {
                "id": "hotel",
                "label": "Hotel",
                "original_price": "40-45 EUR",
                "unit": "per_group_day",
                "total_min": "80",
                "total_max": "90",
                "origin": "user",
            },
            {
                "id": "admission",
                "label": "Museum admission",
                "original_price": "",
                "unit": "unknown",
                "total_min": None,
                "total_max": None,
                "origin": "unknown",
            },
        ],
        **changes,
    }


def test_unknown_costs_never_display_as_zero() -> None:
    view = budget_view(budget())
    assert view["minimum"] == "80 EUR" and view["maximum"] == "90 EUR"
    assert view["rows"][1]["Known minimum"] == "Unknown"
    assert view["rows"][1]["Known maximum"] == "Unknown"
    assert view["unknown"] == ["Museum admission"]
    assert view["incomplete"]


def test_all_unknown_budget_hides_zero_known_subtotal() -> None:
    data = budget()
    data.update(
        {"itemized": data["itemized"][1:], "known_subtotal_min": "0", "known_subtotal_max": "0"}
    )
    assert budget_view(data)["minimum"] == "Not priced"
    assert budget_view(data)["maximum"] == "Not priced"


def test_explicitly_free_known_item_keeps_zero() -> None:
    data = budget(
        itemized=[
            {
                "id": "free",
                "label": "Free admission",
                "original_price": "Free",
                "total_min": "0",
                "total_max": "0",
                "origin": "user",
            }
        ],
        status="within_budget",
        known_subtotal_min="0",
        known_subtotal_max="0",
        unknown_costs=[],
    )
    assert budget_view(data)["minimum"] == "0 EUR"
    assert budget_view(data)["status"] == "within_budget"


def test_inconsistent_within_budget_status_is_not_presented_as_confirmed() -> None:
    assert budget_view(budget(status="within_budget"))["status"] == "partially_priced"
    historical = budget(
        status="within_budget",
        unknown_costs=[],
        itemized=[{"total_min": "10", "total_max": "10", "origin": "historical_source"}],
    )
    assert budget_view(historical)["status"] == "historical_estimate"


@pytest.mark.parametrize("value", [None, "NaN", "Infinity", "not a price"])
def test_unknown_amount_formatting(value: Any) -> None:
    assert amount(value, "EUR") == "Unknown"


def test_money_is_not_rounded_or_converted_for_display() -> None:
    assert amount("1234.123456", "HUF") == "1,234.123456 HUF"


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "data:text/html,<script>",
        "file:///etc/passwd",
        "//bad.example",
        "https://user:password@example.com",
        "https://example.com/?api_key=secret",
        "https://example.com/?token=secret",
        "https://bad example.com",
        None,
    ],
)
def test_unsafe_or_credential_links_are_not_clickable(url: Any) -> None:
    assert safe_url(url) is None


def test_revision_and_license_urls_are_allowed() -> None:
    for url in [
        "https://en.wikivoyage.org/w/index.php?oldid=123",
        "https://creativecommons.org/licenses/by-sa/4.0/",
    ]:
        assert safe_url(url) == url


def test_dynamic_html_images_and_markdown_are_literal() -> None:
    result = plain_markdown(
        "<script>alert(1)</script> ![tracker](https://bad.example/x) [click](javascript:alert(1))"
    )
    assert "<script>" not in result
    assert "&lt;script&gt;" in result
    assert r"\!\[tracker\]" in result
    assert r"\[click\]\(javascript" in result


def test_public_events_filter_hidden_reasoning_credentials_and_internal_details() -> None:
    projected = public_data(
        {
            "reasoning": "hidden",
            "password": "secret",
            "endpoint": "internal",
            "raw_path": "internal/path",
            "trace": [
                {
                    "node": "grade_evidence",
                    "api_key": "secret",
                    "details": {"model_metrics": {"eval_count": 2}},
                }
            ],
            "listing": {"raw_fields": {"price": "Free"}},
        }
    )
    assert projected == {
        "trace": [{"node": "grade_evidence", "details": {"model_metrics": {"eval_count": 2}}}],
        "listing": {"raw_fields": {"price": "Free"}},
    }


def test_usage_excludes_reused_trace_and_preserves_missing_metrics() -> None:
    rag = {
        "retry_count": 1,
        "trace": [{"details": {"model_metrics": {"prompt_eval_count": 50, "eval_count": 5}}}],
    }
    result = {
        "llm_events": [{"metrics": {"prompt_eval_count": 20, "eval_count": 3}}],
        "tool_results": [
            {"task": {"tool": "travel_knowledge"}, "output": rag},
            {"task": {"tool": "travel_knowledge"}, "output": rag, "cached": True},
        ],
    }
    assert usage(result) == {"prompt": 70, "output": 8, "retries": 1}
    assert usage({}) == {"prompt": None, "output": None, "retries": 0}


class Service:
    def __init__(self, fail: bool = False) -> None:
        self.calls: list[dict[str, Any]] = []
        self.result: dict[str, Any] = {
            "status": "completed",
            "final_answer": "Result",
            "response": {},
        }
        self.fail = fail

    def invoke(self, request: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(deepcopy(request))
        if self.fail:
            raise RuntimeError("password=should-never-appear-in-UI")
        return self.result


def test_session_consumes_submission_once_and_copies_results() -> None:
    state: dict[str, Any] = {}
    initialize(state)
    source = Service()
    request = {"question": "Museum?"}
    queue_request(state, request)
    request["question"] = "Changed outside state"
    turn = take_request(state)
    assert turn is not None and turn["request"]["question"] == "Museum?"
    finish_request(state, turn, source)
    assert take_request(state) is None and len(source.calls) == 1
    source.result["final_answer"] = "Changed outside state"
    assert state[HISTORY][0]["result"]["final_answer"] == "Result"
    assert state[PENDING] is None


def test_failed_execution_is_saved_without_replay_or_exception_detail() -> None:
    state: dict[str, Any] = {}
    queue_request(state, {"question": "Museum?"})
    turn = take_request(state)
    assert turn is not None
    finish_request(state, turn, Service(fail=True))
    assert state[HISTORY][0]["state"] == "error"
    assert "password=" not in state[HISTORY][0]["error"]
    assert take_request(state) is None


def test_sessions_and_clear_are_independent() -> None:
    left: dict[str, Any] = {}
    right: dict[str, Any] = {}
    queue_request(left, {"question": "Left"})
    queue_request(right, {"question": "Right"})
    assert take_request(left)["request"]["question"] == "Left"  # type: ignore[index]
    assert take_request(right)["request"]["question"] == "Right"  # type: ignore[index]
    clear_conversation(left)
    assert left[HISTORY] == [] and len(right[HISTORY]) == 1


def test_duplicate_submission_id_and_pending_click_are_not_executed_twice() -> None:
    state: dict[str, Any] = {}
    queue_request(state, {"question": "First"})
    queue_request(state, {"question": "Second"})
    pending = deepcopy(state[PENDING])
    assert take_request(state)["request"]["question"] == "First"  # type: ignore[index]
    state[PENDING] = pending
    assert take_request(state) is None


def test_shared_resource_copies_inputs_outputs_and_caches_initialization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from trip_pilot.ui import resources

    service = Service()
    loads = []

    def load() -> Service:
        loads.append(True)
        return service

    monkeypatch.setattr(resources, "_load_backend", load)
    get_agent_resource.clear()
    try:
        left = get_agent_resource()
        right = get_agent_resource()
        assert left is right and len(loads) == 1
        result = left.invoke({"question": "Test"})
        result["final_answer"] = "Changed"
        assert service.result["final_answer"] == "Result"
        assert isinstance(left, SharedAgent)
    finally:
        get_agent_resource.clear()


@pytest.mark.parametrize(
    "exc,fragment",
    [
        (ModuleNotFoundError("secret/path"), "dependency"),
        (FileNotFoundError("secret/path"), "index"),
        (ConnectionError("secret/password"), "model"),
        (RuntimeError("secret/password"), "could not complete"),
    ],
)
def test_friendly_failure_hides_internal_values(exc: Exception, fragment: str) -> None:
    message = friendly_error(exc)
    assert fragment in message and "secret/" not in message
