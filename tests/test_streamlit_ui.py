"""Actual Streamlit AppTest rendering with mocked backend dependencies, fully offline."""

import copy
from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from trip_pilot.ui import app
from trip_pilot.ui.state import CLARIFICATION, HISTORY

ENTRY = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def result(status: str = "completed") -> dict[str, Any]:
    source = {
        "page_title": "Budapest/Aquincum",
        "destination": "Budapest",
        "revision_id": 12,
        "source_url": "https://en.wikivoyage.org/wiki/Budapest/Aquincum",
        "revision_url": "https://en.wikivoyage.org/w/index.php?oldid=12",
        "section_path": ["See"],
        "attribution": "Wikivoyage contributors",
        "license": {"name": "CC BY-SA", "url": "https://creativecommons.org/licenses/by-sa/4.0/"},
        "listing": {"fields": {"name": "Aquincum", "lat": "47.5"}, "raw_fields": {"price": "Free"}},
    }
    evidence = {
        "chunk_id": "chunk123",
        "kind": "listing",
        "text": "Roman ruins and archaeological exhibits.",
        "score": 0.75,
        "token_count": 12,
        "sources": [source],
    }
    trace = [
        {
            "order": i + 1,
            "node": node,
            "route": "end" if i == 4 else "next_node",
            "duration_seconds": 0.01,
            "replan_count": 0,
            "details": {},
        }
        for i, node in enumerate(
            [
                "analyze_request",
                "plan_subtasks",
                "execute_tools",
                "validate_results",
                "generate_response",
            ]
        )
    ]
    return {
        "status": status,
        "original_request": "Museums?",
        "final_answer": "A source-grounded result about Roman archaeology.",
        "destination": "Budapest",
        "details": {"days": 2},
        "constraints": ["Roman archaeology"],
        "assumptions": ["Prices are historical."],
        "trace": trace,
        "duration_seconds": 0.2,
        "llm_calls": 2,
        "replan_count": 0,
        "plans": [
            {
                "tasks": [
                    {
                        "id": "facts",
                        "tool": "travel_knowledge",
                        "query": "Roman ruins",
                        "cost_ids": [],
                        "depends_on": [],
                    }
                ],
                "omitted_optional_ids": [],
            }
        ],
        "completed": [{"task_id": "facts", "tool": "travel_knowledge", "success": True}],
        "pending": [],
        "validation": [],
        "evidence": [evidence],
        "analysis": {"needs_knowledge": True},
        "llm_events": [
            {"node": "analyze_request", "metrics": {"prompt_eval_count": 10, "eval_count": 3}}
        ],
        "tool_results": [
            {
                "task": {"id": "facts", "tool": "travel_knowledge"},
                "input": {"question": "Roman ruins"},
                "duration_seconds": 0.1,
                "success": True,
                "output": {
                    "status": "sufficient",
                    "evidence": [evidence],
                    "retry_count": 0,
                    "retrieval_attempts": 1,
                    "queries": ["Roman ruins"],
                    "trace": [
                        {
                            "order": 1,
                            "node": "grade_evidence",
                            "route": "return_evidence",
                            "duration_seconds": 0.01,
                            "chunk_ids": ["chunk123"],
                            "details": {"model_metrics": {"eval_count": 5}},
                        }
                    ],
                },
            }
        ],
        "response": {
            "citations": [
                {
                    "evidence_id": "chunk123",
                    "quote": evidence["text"],
                    "day": 1,
                    "sources": [source],
                }
            ],
            "budget": None,
        },
    }


class FakeAgent:
    def __init__(self, response: dict[str, Any] | None = None, fail: bool = False) -> None:
        self.response = response or result()
        self.calls: list[dict[str, Any]] = []
        self.fail = fail

    def invoke(self, request: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(copy.deepcopy(request))
        if self.fail:
            raise RuntimeError("Credentials and internal paths must not appear")
        return copy.deepcopy(self.response)


def ui(monkeypatch: pytest.MonkeyPatch, fake: FakeAgent | None = None) -> tuple[AppTest, FakeAgent]:
    fake = fake or FakeAgent()
    monkeypatch.setattr(app, "get_agent_resource", lambda: fake)
    tested = AppTest.from_file(ENTRY, default_timeout=10).run()
    assert not tested.exception
    return tested, fake


def test_initial_page_has_examples_disclosure_and_does_not_load_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []

    def forbidden() -> None:
        calls.append(True)
        raise AssertionError("Backend must be lazy")

    monkeypatch.setattr(app, "get_agent_resource", forbidden)
    tested = AppTest.from_file(ENTRY).run()
    assert not tested.exception and not calls
    assert len(tested.button) == 7
    captions = " ".join(item.value for item in tested.caption)
    assert "Requests are independent except while a clarification is pending" in captions
    assert "Reply naturally" in captions
    assert len(tested.chat_message) == 0


def test_submit_render_and_unrelated_reruns_do_not_repeat_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tested, fake = ui(monkeypatch)
    tested.chat_input[0].set_value("Roman archaeology?").run()
    assert not tested.exception and len(fake.calls) == 1
    assert len(tested.chat_message) == 2
    assert len(tested.get("graphviz_chart")) == 1
    assert "STATIC ARCHITECTURE" in " ".join(item.value for item in tested.caption)
    assert any("ACTUAL EXECUTED" in item.value for item in tested.caption)
    tested.run()
    tested.sidebar.text_input(key="destination").set_value("Budapest").run()
    tested.sidebar.selectbox(key="currency").set_value("EUR").run()
    assert not tested.exception and len(fake.calls) == 1
    assert len(tested.session_state[HISTORY]) == 1


def test_example_button_uses_real_submission_path_and_no_replay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tested, fake = ui(monkeypatch)
    tested.button(key="example_museum").click().run()
    assert len(fake.calls) == 1
    assert "Hungarian paintings" in fake.calls[0]["question"]
    tested.run()
    assert len(fake.calls) == 1 and not tested.exception


def test_followup_is_independent_and_clear_removes_history(monkeypatch: pytest.MonkeyPatch) -> None:
    tested, fake = ui(monkeypatch)
    tested.chat_input[0].set_value("First request").run()
    tested.chat_input[0].set_value("Second request").run()
    assert len(fake.calls) == 2 and len(tested.chat_message) == 4
    assert fake.calls[1] == {"question": "Second request"}
    assert len(tested.session_state[HISTORY]) == 2
    tested.button(key="clear_conversation").click().run()
    assert len(tested.chat_message) == 0 and tested.session_state[HISTORY] == []
    assert len(fake.calls) == 2 and not tested.exception


def test_pending_price_reply_continues_once_and_then_clears(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = result("needs_clarification")
    response["final_answer"] = "Is the hotel price per person or group?"
    response["response"]["clarification_context"] = {
        "question": response["final_answer"],
        "field": "price_basis",
        "cost_statement": "Hotel 30000 HUF for two nights.",
    }
    tested, fake = ui(monkeypatch, FakeAgent(response))
    original = "Plan Budapest museums. Hotel 30000 HUF for two nights."
    tested.chat_input[0].set_value(original).run()
    assert tested.session_state[CLARIFICATION] is not None
    tested.run()
    assert len(fake.calls) == 1
    fake.response = result("partial")
    tested.chat_input[0].set_value("for 2 person/night").run()
    assert not tested.exception and len(fake.calls) == 2
    assert fake.calls[1]["question"] == original
    assert fake.calls[1]["clarifications"][0]["answer"] == "for 2 person/night"
    assert tested.session_state[CLARIFICATION] is None
    tested.run()
    assert len(fake.calls) == 2


def test_cancel_pending_allows_unrelated_request(monkeypatch: pytest.MonkeyPatch) -> None:
    tested, fake = ui(monkeypatch, FakeAgent(result("needs_clarification")))
    tested.chat_input[0].set_value("An incomplete hotel price").run()
    tested.button(key="cancel_clarification").click().run()
    assert tested.session_state[CLARIFICATION] is None and len(fake.calls) == 1
    fake.response = result()
    tested.chat_input[0].set_value("What is the Chain Bridge?").run()
    assert fake.calls[1] == {"question": "What is the Chain Bridge?"}


@pytest.mark.parametrize(
    "status,kind",
    [
        ("completed", "success"),
        ("partial", "warning"),
        ("needs_clarification", "info"),
        ("unsupported_destination", "warning"),
        ("model_error", "error"),
        ("model_unavailable", "error"),
        ("invalid_input", "error"),
        ("retrieval_error", "error"),
    ],
)
def test_response_statuses_render_without_errors(
    monkeypatch: pytest.MonkeyPatch, status: str, kind: str
) -> None:
    response = result(status)
    if kind == "error":
        response["final_answer"] = "secret endpoint/password must not be shown"
    tested, fake = ui(monkeypatch, FakeAgent(response))
    tested.chat_input[0].set_value("A request").run()
    assert not tested.exception and len(fake.calls) == 1
    assert len(getattr(tested, kind)) >= 1
    assert "secret endpoint" not in " ".join(item.value for item in tested.markdown)


def test_partial_budget_and_itinerary_are_rendered_without_zero_unknowns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = result("partial")
    response["response"]["budget"] = {
        "status": "partially_priced",
        "currency": "EUR",
        "budget": "100",
        "known_subtotal_min": "80",
        "known_subtotal_max": "80",
        "unknown_costs": ["admission"],
        "coverage": "Known items only.",
        "itemized": [
            {
                "id": "hotel",
                "label": "Hotel",
                "total_min": "80",
                "total_max": "80",
                "original_price": "40 EUR",
                "unit": "per_group_day",
            },
            {
                "id": "admission",
                "label": "Admission",
                "total_min": None,
                "total_max": None,
                "unit": "unknown",
            },
        ],
    }
    tested, _ = ui(monkeypatch, FakeAgent(response))
    tested.chat_input[0].set_value("Plan a trip").run()
    assert not tested.exception
    assert any(item.label == "Known minimum" and item.value == "80 EUR" for item in tested.metric)
    assert any(item.value == "Day 1" for item in tested.subheader)
    assert any("Complete affordability is not confirmed" in item.value for item in tested.warning)
    frame = next(
        frame.value for frame in tested.dataframe if "Known minimum" in frame.value.columns
    )
    assert frame.iloc[1]["Known minimum"] == "Unknown"


@pytest.mark.parametrize(
    "exception", [ModuleNotFoundError("secret path"), FileNotFoundError("secret path")]
)
def test_initialization_failure_is_friendly_persisted_and_not_retried_on_rerun(
    monkeypatch: pytest.MonkeyPatch, exception: Exception
) -> None:
    loads = []

    def fail() -> None:
        loads.append(True)
        raise exception

    monkeypatch.setattr(app, "get_agent_resource", fail)
    tested = AppTest.from_file(ENTRY).run()
    tested.chat_input[0].set_value("Museums?").run()
    assert not tested.exception and len(loads) == 1
    assert len(tested.error) == 1
    assert "secret path" not in tested.error[0].value
    tested.run()
    assert len(loads) == 1


def test_backend_failure_is_friendly_and_not_replayed(monkeypatch: pytest.MonkeyPatch) -> None:
    tested, fake = ui(monkeypatch, FakeAgent(fail=True))
    tested.chat_input[0].set_value("Museums?").run()
    assert not tested.exception and len(fake.calls) == 1
    assert "Credentials" not in tested.error[0].value
    tested.run()
    assert len(fake.calls) == 1


def test_optional_fields_only_send_user_supplied_values(monkeypatch: pytest.MonkeyPatch) -> None:
    tested, fake = ui(monkeypatch)
    tested.sidebar.number_input(key="days").set_value(2).run()
    tested.sidebar.text_area(key="constraints").set_value("free admission").run()
    assert not fake.calls
    tested.chat_input[0].set_value("A trip").run()
    assert fake.calls[0] == {"question": "A trip", "days": 2, "constraints": ["free admission"]}


def test_two_streamlit_sessions_keep_transcripts_isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    first, fake = ui(monkeypatch)
    second = AppTest.from_file(ENTRY, default_timeout=10).run()
    first.chat_input[0].set_value("Only first session").run()
    second.run()
    assert len(fake.calls) == 1
    assert len(first.session_state[HISTORY]) == 1 and second.session_state[HISTORY] == []
    assert len(second.chat_message) == 0


def test_untrusted_answer_and_source_text_use_native_literal_rendering(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = result()
    hostile = (
        "<script>alert(1)</script> ![tracker](https://bad.example/x) [unsafe](javascript:alert(1))"
    )
    response["final_answer"] = hostile + " https://en.wikivoyage.org/w/index.php?oldid=12"
    response["response"]["citations"][0]["quote"] = hostile
    response["response"]["citations"][0]["sources"][0]["section_path"] = [hostile]
    tested, _ = ui(monkeypatch, FakeAgent(response))
    tested.chat_input[0].set_value("A request").run()
    assert not tested.exception
    assert any(hostile in element.value for element in tested.text)
    assert all("bad.example" not in element.value for element in tested.markdown)
    assert all("<script>" not in element.value for element in tested.markdown)
