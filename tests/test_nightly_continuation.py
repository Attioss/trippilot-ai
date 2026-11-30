"""Regression evidence for nightly arithmetic and bounded pending-request continuation."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from test_budget import calc, item
from test_travel_agent import RAG, Client, draft, verdict

from trip_pilot.agent.budget import parse_price
from trip_pilot.agent.graph import TravelAgent
from trip_pilot.agent.price_basis import clarified_basis
from trip_pilot.agent.schemas import AgentRequest
from trip_pilot.agent.tools import TravelKnowledgeTool
from trip_pilot.ui.state import (
    CLARIFICATION,
    HISTORY,
    PENDING,
    cancel_clarification,
    clear_conversation,
    finish_request,
    initialize,
    queue_request,
    take_request,
)


@pytest.mark.parametrize("unit,total", [("per_group_night", "30"), ("per_person_night", "60")])
def test_nights_are_independent_from_days(unit: str, total: str) -> None:
    result = calc([item(unit=unit, nights=3)], days=5)
    assert result.known_subtotal_min == total
    assert result.itemized[0]["nights"] == 3


def test_missing_nights_never_inherit_days() -> None:
    result = calc([item(unit="per_group_night")], days=2)
    assert result.itemized[0]["total_min"] is None
    assert result.itemized[0]["unknown_reason"] == "Number of accommodation nights is required"


def test_comma_grouped_prices_preserve_ambiguity_guards() -> None:
    assert parse_price("30,000 HUF", "HUF") == (30000, 30000)
    assert parse_price("1,000.50 EUR", "EUR") == (1000.50, 1000.50)
    assert parse_price("1,00 EUR", "EUR") is None
    assert parse_price("1.000,50 EUR", "EUR") is None


def test_exact_request_and_actual_old_extraction_reach_both_tools() -> None:
    evidence = json.loads(
        Path("data/quality/nightly_continuation/before/nightly_exact.json").read_text()
    )
    extracted = evidence["analyzer_attempts"][0]["parsed"]
    client = Client([extracted, draft(), verdict((True, True))])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke(evidence["case"]["request"])
    assert {entry["tool"] for entry in result["completed"]} == {
        "travel_knowledge",
        "calculate_budget",
    }
    budget = result["response"]["budget"]
    assert budget["known_subtotal_min"] == budget["known_subtotal_max"] == "153000"
    assert budget["remaining_min"] == budget["remaining_max"] == "27000"
    assert budget["budget"] == "180000" and not budget["unknown_costs"]
    assert [entry["total_min"] for entry in budget["itemized"]] == [
        "60000",
        "48000",
        "10000",
        "15000",
        "20000",
    ]
    assert budget["itemized"][0]["unit"] == "per_group_night"
    assert budget["itemized"][0]["nights"] == 2
    assert result["details"]["days"] == result["details"]["travelers"] == 2


def test_natural_price_reply_is_scoped_to_the_asked_cost() -> None:
    statement = "Hotel: 30,000 HUF for two nights."
    request = AgentRequest(
        question=statement,
        clarifications=[
            {
                "question": "Is the hotel per person or group?",
                "field": "price_basis",
                "cost_statement": statement,
                "answer": "for 2 person/night",
            }
        ],
    )
    assert clarified_basis(statement, request) == ("per_group_night", 2)
    assert clarified_basis("Food: 12,000 HUF per person per day.", request) == (
        "per_person_day",
        None,
    )


def test_conflicting_basis_requires_explicit_correction_without_inference() -> None:
    statement = "Hotel: 30,000 HUF per group per night, for two nights."
    request = {
        "question": statement,
        "clarifications": [
            {
                "question": "Confirm the basis",
                "cost_statement": statement,
                "field": "price_basis",
                "answer": "per person per night",
            }
        ],
    }
    client = Client([])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke(request)
    assert result["status"] == "needs_clarification" and not client.calls
    assert "contradicts" in result["final_answer"] and not result["tool_results"]
    request["clarifications"].append(
        {
            "question": result["final_answer"],
            "cost_statement": statement,
            "field": "price_basis",
            "answer": "Correction: per person per night, for two nights",
        }
    )
    assert clarified_basis(statement, AgentRequest.model_validate(request)) == (
        "per_person_night",
        2,
    )


class Service:
    def __init__(self, output: dict[str, Any]) -> None:
        self.output = output
        self.calls: list[dict[str, Any]] = []

    def invoke(self, request: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(copy.deepcopy(request))
        return copy.deepcopy(self.output)


def test_pending_request_preserves_context_and_is_consumed_once_per_session() -> None:
    first: dict[str, Any] = {}
    second: dict[str, Any] = {}
    initialize(first)
    initialize(second)
    original = {
        "question": "Hotel 30000 HUF for two nights. Plan sights.",
        "constraints": ["free admission"],
        "days": 2,
        "costs": [item().model_dump()],
    }
    queue_request(first, original)
    turn = take_request(first)
    assert turn is not None
    service = Service(
        {
            "status": "needs_clarification",
            "final_answer": "Is the hotel per person or group?",
            "analysis": {"intent": "itinerary_budget"},
            "details": {"days": 2},
        }
    )
    finish_request(first, turn, service)
    assert first[CLARIFICATION]["context"]["details"] == {"days": 2}
    assert second[CLARIFICATION] is None
    queue_request(first, {"question": "for 2 person/night"})
    continued = take_request(first)
    assert continued is not None and take_request(first) is None
    assert continued["request"]["question"] == original["question"]
    assert continued["request"]["constraints"] == original["constraints"]
    assert continued["request"]["costs"] == original["costs"]
    assert continued["request"]["clarifications"][0]["answer"] == "for 2 person/night"
    service.output = {
        "status": "partial",
        "final_answer": "Useful sourced answer, unknown prices remain.",
    }
    finish_request(first, continued, service)
    assert first[CLARIFICATION] is None and len(service.calls) == 2
    assert len(first[HISTORY]) == 2 and first[PENDING] is None


def test_cancel_and_new_request_clear_only_the_current_session() -> None:
    state: dict[str, Any] = {CLARIFICATION: {"request": {"question": "Old"}}}
    initialize(state)
    cancel_clarification(state)
    queue_request(state, {"question": "What is the Chain Bridge?"})
    turn = take_request(state)
    assert turn is not None and turn["request"] == {"question": "What is the Chain Bridge?"}
    clear_conversation(state)
    assert state[CLARIFICATION] is None and state[HISTORY] == []


@pytest.mark.parametrize(
    "answer", ["40,000 HUF per group per night", "per person or per group per night"]
)
def test_changed_amount_or_alternative_basis_does_not_trigger_inference(answer: str) -> None:
    statement = "Hotel: 30,000 HUF per group per night, for two nights."
    client = Client([])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke(
        {
            "question": statement,
            "clarifications": [
                {
                    "question": "Confirm the hotel basis",
                    "field": "price_basis",
                    "cost_statement": statement,
                    "answer": answer,
                }
            ],
        }
    )
    assert result["status"] == "needs_clarification" and not client.calls
    assert not result["tool_results"]


def test_bare_duration_reply_keeps_original_interests() -> None:
    from test_travel_agent import analysis

    client = Client(
        [
            analysis(intent="itinerary", days=2, preferences=["Roman archaeology"]),
            draft(),
            verdict((True, True)),
        ]
    )
    rag = RAG()
    result = TravelAgent(client, TravelKnowledgeTool(rag)).invoke(
        {
            "question": "Plan Budapest Roman archaeology; I have not decided the duration.",
            "clarifications": [
                {
                    "question": "How many days should the itinerary cover?",
                    "field": "duration",
                    "answer": "two",
                }
            ],
        }
    )
    assert result["details"]["days"] == 2
    assert result["details"]["preferences"] == ["Roman archaeology"]
    assert rag.calls
