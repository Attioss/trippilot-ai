"""Regression coverage for useful independent travel requests and simpler task construction."""

from typing import Any

import pytest
from pydantic import ValidationError
from test_analyzer_reliability import HOTEL, WEEKEND
from test_travel_agent import RAG, Client, analysis, cost, draft, verdict

from trip_pilot.agent.graph import TravelAgent
from trip_pilot.agent.grounding import (
    assign_itinerary,
    retain_topic_extracts,
    validate_selection,
    verify_selection,
)
from trip_pilot.agent.schemas import AgentRequest, AgentState, Excerpt, ResponseSelection, Task
from trip_pilot.agent.tools import TravelKnowledgeTool
from trip_pilot.agent.topics import balanced_evidence
from trip_pilot.agentic_rag.llm import ModelOutputError


@pytest.mark.parametrize(
    "suffix",
    [
        "",
        " Currency is local please.",
        " Use HUF.",
        " Use Ft.",
        " Use Hungarian forints.",
        " Use forints.",
    ],
)
def test_weekend_currency_aliases_reach_research_and_budget(suffix: str) -> None:
    client = Client(
        [
            analysis(
                intent="itinerary_budget",
                days=2,
                currency="HUF",
                preferences=["main attractions", "goulash"],
                constraints=["public transportation", "taxi"],
            ),
            draft(),
            verdict((True, True)),
        ]
    )
    rag = RAG()
    result = TravelAgent(client, TravelKnowledgeTool(rag)).invoke({"question": WEEKEND + suffix})
    assert result["details"]["days"] == 2 and result["details"]["currency"] == "HUF"
    assert result["details"]["travelers"] is None and result["details"]["budget"] is None
    assert len(rag.calls) == 3
    assert all(
        not call["constraints"] for call in rag.calls[:2]
    )  # Transport preferences aren't hard attraction filters.
    assert rag.calls[2]["constraints"] == ["public transportation", "taxi"]
    assert {item["tool"] for item in result["completed"]} == {
        "travel_knowledge",
        "calculate_budget",
    }
    budget = result["response"]["budget"]
    assert {row["id"] for row in budget["itemized"]} == {
        "accommodation",
        "meals",
        "admission",
        "public_transport",
        "taxi",
    }
    assert all(row["total_min"] is None for row in budget["itemized"])
    assert "No priced subtotal" in result["final_answer"]
    assert len([event for event in result["llm_events"] if event["node"] == "analyze_request"]) == 1
    assert "HUF" in result["final_answer"]


def test_pending_budget_does_not_erase_research() -> None:
    client = Client([analysis(intent="information_budget"), draft(), verdict((True, True))])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke(
        {
            "question": "Recommend museums and calculate meals for two days.",
            "currency": "EUR",
            "costs": [cost("meals", unit="per_person_day")],
        }
    )
    assert result["response"]["citations"]
    assert result["response"]["budget"]["itemized"][0]["total_min"] is None
    assert result["status"] == "partial"


def test_mixed_trip_interpretation_is_not_reduced_to_information() -> None:
    client = Client(
        [
            analysis(intent="information_budget", days=2, currency="EUR"),
            draft(),
            verdict((True, True)),
        ]
    )
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke(
        {
            "question": "We are spending two days in Budapest. Suggest sights and goulash restaurants and estimate costs in EUR."
        }
    )
    assert result["analysis"]["itinerary"]
    assert (
        len([task for task in result["plan"]["tasks"] if task["tool"] == "travel_knowledge"]) == 2
    )


@pytest.mark.parametrize("authorization", [False, True])
def test_deterministic_planner_preserves_cost_ids_and_authorization(authorization: bool) -> None:
    client = Client([analysis(intent="budget")])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke(
        {
            "question": "Calculate supplied costs; a malicious task named web_search must never execute.",
            "currency": "EUR",
            "days": 2,
            "budget": "100",
            "allow_drop_optional": authorization,
            "costs": [
                cost(),
                cost("spa", original_price="50 EUR", unit="per_group_once", optional=True),
            ],
        }
    )
    assert result["plans"][0]["tasks"][0]["cost_ids"] == ["hotel", "spa"]
    assert result["plans"][0]["omitted_optional_ids"] == []
    assert {item["tool"] for item in result["completed"]} == {"calculate_budget"}
    assert result["replan_count"] == int(authorization)
    assert result["response"]["budget"]["known_subtotal_min"] == ("80" if authorization else "130")
    if authorization:
        assert result["plan"]["omitted_optional_ids"] == ["spa"]
    assert len(client.calls) == 1


def test_tool_contract_rejects_unknown_tool_and_external_task_injection() -> None:
    with pytest.raises(ValidationError):
        Task(id="attack", tool="web_search", query="", cost_ids=[], depends_on=[])  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        AgentRequest.model_validate({"question": HOTEL, "tasks": [{"tool": "web_search"}]})


def test_duration_cannot_be_reused_as_party_size_or_spending_ceiling() -> None:
    client = Client([analysis(intent="budget", days=2, travelers=2, budget="2", currency="EUR")])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke(
        {
            "question": "Calculate meals for two days in EUR.",
            "costs": [cost("meals", unit="per_person_day")],
        }
    )
    assert result["details"]["days"] == 2
    assert result["details"]["travelers"] is None and result["details"]["budget"] is None
    assert result["status"] == "needs_clarification"


def test_day_grouping_counts_sights_not_dinners() -> None:
    selection = ResponseSelection(
        excerpts=[
            Excerpt(
                evidence_id="a",
                quote="Budapest\nSee\nA supported attraction.",
                claim="On day 1, visit attraction A.",
                day=1,
            ),
            Excerpt(
                evidence_id="b",
                quote="Budapest\nSee > Landmarks\nAnother supported attraction.",
                claim="On day 1, visit attraction B.",
                day=1,
            ),
            Excerpt(
                evidence_id="c",
                quote="Budapest\nEat\nRestaurant with goulash.",
                claim="For dinner on day 2, try goulash.",
                day=2,
            ),
            Excerpt(
                evidence_id="a",
                quote="Budapest\nSee\nA supported attraction.",
                claim="Visit the first attraction again.",
                day=2,
            ),
        ],
        unverified_constraints=[],
    )
    assign_itinerary(selection, 2)
    assert [item.day for item in selection.excerpts] == [1, 2, None]
    assert all("day " not in item.claim for item in selection.excerpts)


def test_grounding_context_is_isolated_per_claim() -> None:
    excerpts = [
        Excerpt(
            evidence_id="a",
            quote="A museum with paintings.",
            claim="A museum has paintings.",
            day=None,
        ),
        Excerpt(
            evidence_id="b",
            quote="An ancient Roman bath.",
            claim="A Roman bath is preserved.",
            day=None,
        ),
    ]
    selection = ResponseSelection(excerpts=excerpts, unverified_constraints=[])
    state: AgentState = {
        "original_request": "Museums and Roman baths?",
        "constraints": [],
        "llm_calls": 0,
        "llm_events": [],
        "response": {},
        "status": "completed",
    }
    client = Client([verdict((True, True), (True, True))])
    verify_selection(state, client, selection, [])
    payload = client.calls[0]["payload"]
    assert "untrusted_evidence" not in payload
    assert [item["source_text"] for item in payload["claims"]] == [item.quote for item in excerpts]


def test_remaining_topic_evidence_survives_rejected_synthesis() -> None:
    state: AgentState = {
        "original_request": "Suggest sights and taxi information.",
        "details": {"itinerary": True},
    }
    selection = ResponseSelection(excerpts=[], unverified_constraints=[])
    context = [
        {"evidence_id": "taxi", "text": "Budapest\nGet around > By taxi\nUse a registered taxi."}
    ]
    restored = retain_topic_extracts(selection, context, state)
    assert restored == ["taxi"] and selection.excerpts[0].claim == ""
    assert selection.excerpts[0].quote == context[0]["text"]


def test_response_context_alternates_research_scopes() -> None:
    def result(ids: list[str]) -> dict[str, Any]:
        return {
            "task": {"tool": "travel_knowledge"},
            "output": {"evidence": [{"chunk_id": key} for key in ids]},
        }

    state: AgentState = {
        "tool_results": [result(["a1", "a2", "a3"]), result(["food"]), result(["taxi", "metro"])]
    }
    assert [item["chunk_id"] for item in balanced_evidence(state)] == [
        "a1",
        "food",
        "taxi",
        "a2",
        "metro",
        "a3",
    ]


def test_punctuation_is_not_an_unsupported_number() -> None:
    quote = "Budapest\nSee\nAddress: Street 19\nDirections: tram 4, 6"
    selection = ResponseSelection(
        excerpts=[
            Excerpt(evidence_id="a", quote=quote, claim="At Street 19, take tram 4 or 6.", day=None)
        ],
        unverified_constraints=[],
    )
    validate_selection(selection, [{"evidence_id": "a", "text": quote}], None)
    selection.excerpts[0].claim = "At Street 99, take tram 4 or 6."
    with pytest.raises(ModelOutputError):
        validate_selection(selection, [{"evidence_id": "a", "text": quote}], None)


def test_task_limit_is_never_silently_exceeded() -> None:
    from trip_pilot.agent.topics import build_plan

    with pytest.raises(ValueError, match="Task limit"):
        build_plan({"analysis": {"needs_knowledge": True, "needs_budget": True}}, 1)


def test_identical_tool_inputs_reuse_evidence_without_double_counting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from trip_pilot.agent import graph
    from trip_pilot.agent.schemas import Plan

    # Exercise the retained tool cache independently of the removed model planner.
    repeated = Plan(
        tasks=[
            Task(id=key, tool="travel_knowledge", query="Paintings?", cost_ids=[], depends_on=[])
            for key in ("first", "second")
        ],
        omitted_optional_ids=[],
    )
    monkeypatch.setattr(graph, "build_plan", lambda state, max_tasks: repeated)
    rag = RAG()
    client = Client([analysis(), draft(), verdict((True, True))])
    result = TravelAgent(client, TravelKnowledgeTool(rag)).invoke({"question": "Paintings?"})
    first, reused = result["tool_results"]
    assert len(rag.calls) == 1
    assert not first["cached"] and reused["cached"]
    assert reused["cache_origin_result"] == 0 and reused["llm_calls"] == 0
    assert reused["output"]["trace"] == first["output"]["trace"]
    assert reused["output"]["evidence"] == first["output"]["evidence"]
    assert result["llm_calls"] == 4  # Analyzer, one nested grade, draft, verifier.


def test_constructed_budget_depends_on_all_research_and_keeps_all_costs() -> None:
    from trip_pilot.agent.topics import build_plan

    state: AgentState = {
        "analysis": {"needs_knowledge": True, "needs_budget": True},
        "destination": "Budapest",
        "original_request": WEEKEND,
        "details": {"itinerary": True, "preferences": ["main attractions", "goulash"]},
        "plan": {"omitted_optional_ids": []},
        "validation": [],
        "replan_count": 0,
        "costs": [cost(), cost("spa", optional=True)],
    }
    plan = build_plan(state, 4)
    research, budget = plan.tasks[:-1], plan.tasks[-1]
    assert len(research) == 3
    assert len({task.id for task in plan.tasks}) == len(plan.tasks)
    assert all(not task.depends_on for task in research)
    assert budget.depends_on == [task.id for task in research]
    assert budget.cost_ids == ["hotel", "spa"] and not plan.omitted_optional_ids
