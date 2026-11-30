"""Real failure shapes replayed with deterministic local-decision/retrieval doubles."""

from typing import Any

import pytest
from test_travel_agent import RAG, Client, analysis, draft, verdict

from trip_pilot.agent.graph import TravelAgent
from trip_pilot.agent.schemas import Analysis
from trip_pilot.agent.tools import TravelKnowledgeTool
from trip_pilot.agentic_rag.llm import ModelUnavailable

WEEKEND = (
    "I want to travel to budapest for a weekend. I want to see the main attractions which "
    "are worth, i want to taste goulash, i will go with public transportation and taxi. "
    "calculate a budget for me for the whole weekend."
)
HOTEL = (
    "Calculate only an assumed hotel cost of 40 EUR per group per day for 2 days, "
    "against a 100 EUR budget. No sightseeing recommendations."
)


def invoke(values: list[Any], question: str, **details: Any) -> tuple[Any, Client, RAG]:
    client, rag = Client(values), RAG()
    result = TravelAgent(client, TravelKnowledgeTool(rag)).invoke({"question": question, **details})
    return result, client, rag


@pytest.mark.parametrize(
    "question", [WEEKEND, "Plan a Budapest weekend: sights, goulash and taxis; estimate costs."]
)
@pytest.mark.parametrize("days", [2, None])
def test_weekend_has_disclosed_duration_and_local_currency_without_blocking_research(
    question: str, days: int | None
) -> None:
    result, client, rag = invoke([analysis(intent="itinerary_budget", days=days)], question)
    assert result["status"] == "partial"
    assert "currency" in result["final_answer"].lower()
    assert "two" in " ".join(result["assumptions"]).lower()
    assert result["details"]["days"] == 2
    assert result["details"]["travelers"] is None
    assert result["details"]["dates"] is None and result["details"]["budget"] is None
    assert result["details"]["currency"] == "HUF" and rag.calls


def test_previous_hotel_failure_preserves_original_quote_and_calculates() -> None:
    extracted = {
        "id": "hotel_cost",
        "statement": "Assumed hotel cost of 40 EUR per group per day for 2 days",
        "price": "40",
        "currency": "EUR",
        "unit": "per_group_day",
        "optional": False,
    }
    result, _, rag = invoke(
        [analysis(intent="budget", days=2, budget="100", currency="EUR", costs=[extracted])],
        HOTEL,
    )
    assert result["status"] == "completed" and not rag.calls
    budget = result["response"]["budget"]
    assert budget["known_subtotal_min"] == "80" and budget["status"] == "within_budget"
    assert budget["itemized"][0]["label"] in HOTEL
    assert result["details"]["travelers"] is None


def test_semantic_failure_is_repaired_with_original_request_and_metrics() -> None:
    result, client, _ = invoke(
        [analysis(destination="Vienna"), analysis(), draft(), verdict((True, True))],
        "Which Budapest museum has paintings?",
    )
    assert result["status"] == "completed"
    attempts = [event for event in result["llm_events"] if event["node"] == "analyze_request"]
    assert (
        len(attempts) == 2 and "Unanchored extracted destination" in attempts[0]["validation_error"]
    )
    assert attempts[0]["metrics"]["eval_count"] == 20
    assert attempts[0]["validation_stage"] == "semantic"
    assert client.calls[1]["payload"]["question"] == client.calls[0]["payload"]["question"]
    assert "Unanchored extracted destination" in client.calls[1]["payload"]["validation_error"]


def test_semantic_repair_is_bounded_and_model_unavailability_is_not_repaired() -> None:
    failed, client, _ = invoke(
        [analysis(destination="Vienna"), analysis(destination="Vienna")], "Museums?"
    )
    assert failed["status"] == "model_error" and len(client.calls) == 2
    unavailable, client, _ = invoke([ModelUnavailable("offline")], "Museums?")
    assert unavailable["status"] == "model_unavailable" and len(client.calls) == 1


def test_failed_semantic_attempt_does_not_leak_costs_or_preferences() -> None:
    result, _, _ = invoke(
        [
            analysis(destination="Vienna", preferences=["Museums"]),
            analysis(),
            draft(),
            verdict((True, True)),
        ],
        "Museums?",
    )
    assert result["status"] == "completed" and result["details"]["preferences"] == []
    assert result["details"]["days"] is None


def test_unknown_trip_prices_do_not_become_a_zero_trip_budget() -> None:
    result, _, rag = invoke(
        [
            analysis(intent="itinerary_budget"),
            draft(
                claims=[
                    {"evidence_id": "e1", "claim": "A museum with Hungarian paintings.", "day": 1}
                ]
            ),
            verdict((True, True)),
        ],
        "Plan a Budapest weekend with museums, goulash, transit and taxis; estimate in EUR.",
        currency="EUR",
    )
    assert rag.calls and result["response"]["citations"]
    budget = result["response"]["budget"]
    assert budget["status"] == "partially_priced"
    assert all(item["total_min"] is None for item in budget["itemized"])
    assert {"accommodation", "meals", "admission", "taxi"} <= {
        item["id"] for item in budget["itemized"]
    }
    assert "no priced subtotal" in result["final_answer"].lower()


@pytest.mark.parametrize("field,value", [("budget", None), ("dates", None), ("travelers", None)])
def test_group_arithmetic_does_not_require_optional_details(field: str, value: Any) -> None:
    details = {
        "currency": "EUR",
        "days": 2,
        field: value,
        "costs": [
            {
                "id": "hotel",
                "label": "Hotel",
                "original_price": "40 EUR",
                "currency": "EUR",
                "unit": "per_group_day",
            }
        ],
    }
    result, _, _ = invoke(
        [analysis(intent="budget")],
        "Calculate my assumed hotel cost.",
        **details,
    )
    assert result["status"] == "completed"
    assert result["response"]["budget"]["known_subtotal_min"] == "80"


def test_invented_price_is_repaired_without_weakening_provenance() -> None:
    original = {
        "id": "hotel",
        "statement": "hotel 40 EUR per group per day",
        "price": "99",
        "currency": "EUR",
        "unit": "per_group_day",
        "optional": False,
    }
    corrected = {**original, "price": "40"}
    result, client, _ = invoke(
        [analysis(intent="budget", costs=[original]), analysis(intent="budget", costs=[corrected])],
        "Calculate hotel 40 EUR per group per day for two days.",
        currency="EUR",
        days=2,
    )
    assert result["response"]["budget"]["known_subtotal_min"] == "80"
    assert (
        len([call for call in client.calls if call["schema"] in {"Analysis", "CombinedAnalysis"}])
        == 2
    )


def test_long_weekend_still_needs_explicit_duration() -> None:
    result, _, _ = invoke([analysis(intent="itinerary")], "Plan a long weekend in Budapest.")
    assert result["status"] == "needs_clarification"
    assert "days" in result["final_answer"].lower()


def test_model_schema_names_ceiling_without_changing_request_contract() -> None:
    assert "budget_ceiling" in Analysis.model_json_schema()["properties"]
    assert Analysis.model_validate(analysis(budget="100")).budget == "100"
    raw = analysis()
    raw.pop("budget")
    assert Analysis.model_validate({**raw, "budget_ceiling": "100"}).budget == "100"


def test_omitted_literal_currency_and_duration_are_recovered() -> None:
    question = "Please total hotel 40 EUR per group per day for two days against 100 EUR."
    item = {
        "id": "hotel",
        "statement": "hotel 40 EUR per group per day",
        "price": "40",
        "currency": "EUR",
        "unit": "per_group_day",
        "optional": False,
    }
    result, _, _ = invoke(
        [analysis(intent="budget", budget="100", costs=[item])],
        question,
    )
    assert result["status"] == "completed"
    assert result["details"]["currency"] == "EUR" and result["details"]["days"] == 2
    assert result["response"]["budget"]["known_subtotal_min"] == "80"


@pytest.mark.parametrize(
    "question,unit,price",
    [
        ("Calculate meals 15 EUR per person per day for two days.", "per_person_day", "15"),
        ("Calculate hotel 40 EUR for two days.", "per_person_day", "40"),
    ],
)
def test_failed_repair_asks_about_actual_missing_input_without_accepting_guesses(
    question: str, unit: str, price: str
) -> None:
    item = {
        "id": "cost",
        "statement": question,
        "price": price,
        "currency": "EUR",
        "unit": unit,
        "optional": False,
    }
    rejected = analysis(
        intent="budget", days=2, travelers=1, budget="80", currency="EUR", costs=[item]
    )
    result, client, rag = invoke([rejected, rejected], question)
    assert result["status"] == "needs_clarification" and not rag.calls
    assert result["response"]["budget"] is None
    assert result["details"].get("travelers") is None
    assert result["details"].get("budget") is None
    if "per person per day" not in question:
        assert result["response"]["analysis_validation_fallback"] and len(client.calls) == 2
    else:
        assert (
            len(client.calls) == 1
        )  # Discard guessed optional fields, then clarify the actual missing count.
    assert (
        "travelers" in result["final_answer"].lower()
        or "per person or per group" in result["final_answer"].lower()
    )


def test_fallback_never_quotes_an_invented_cost_statement() -> None:
    item = {
        "id": "cost",
        "statement": "Meals are 999 EUR",
        "price": "999",
        "currency": "EUR",
        "unit": "per_person_day",
        "optional": False,
    }
    result, _, _ = invoke(
        [analysis(intent="budget", costs=[item])] * 2,
        "Calculate my food costs in EUR.",
    )
    assert result["status"] == "model_error"
    assert "999" not in result["final_answer"]
    assert not result["response"].get("analysis_validation_fallback")


def test_explicit_cost_request_cannot_be_silently_dropped_from_mixed_intent() -> None:
    question = "Suggest Budapest museums and estimate our costs in EUR for two days."
    result, client, _ = invoke(
        [
            analysis(),
            analysis(intent="information_budget", days=2, currency="EUR"),
            draft(),
            verdict((True, True)),
        ],
        question,
    )
    assert result["response"]["budget"]["status"] == "partially_priced"
    assert (
        len([call for call in client.calls if call["schema"] in {"Analysis", "CombinedAnalysis"}])
        == 2
    )
    assert not any(call["schema"].endswith("Plan") for call in client.calls)


def test_bad_extracted_quote_can_only_trigger_a_question_from_literal_user_prices() -> None:
    item = {
        "id": "hotel",
        "statement": "hotel",
        "price": "40",
        "currency": "EUR",
        "unit": "per_person_day",
        "optional": False,
    }
    rejected = analysis(intent="budget", travelers=1, budget="40", currency="EUR", costs=[item])
    result, _, rag = invoke([rejected, rejected], "Calculate hotel 40 EUR for two days.")
    assert result["status"] == "needs_clarification" and not rag.calls
    assert "per person or per group" in result["final_answer"]
    assert result["response"]["budget"] is None


def test_distinct_itinerary_interests_are_not_collapsed_into_one_query() -> None:
    result, client, rag = invoke(
        [
            analysis(
                intent="itinerary_budget",
                days=2,
                currency="EUR",
                preferences=["museums", "architecture"],
            ),
            draft(
                claims=[
                    {"evidence_id": "e1", "claim": "A museum with Hungarian paintings.", "day": 1}
                ]
            ),
            verdict((True, True)),
        ],
        "Suggest museums and architecture for two days in Budapest and estimate costs in EUR.",
    )
    assert len(rag.calls) == 2 and result["response"]["budget"]["status"] == "partially_priced"
    assert len(result["plans"]) == 1
    assert result["plan"]["tasks"][-1]["depends_on"] == ["research_1", "research_2"]
    assert not any(call["schema"].endswith("Plan") for call in client.calls)


def test_all_unknown_rendering_preserves_invalid_calculator_status() -> None:
    result, _, _ = invoke(
        [analysis(intent="budget")],
        "Calculate my unpriced hotel assumption.",
        currency="EUR",
        days=2,
        costs=[
            {
                "id": "hotel",
                "label": "Hotel",
                "original_price": "",
                "currency": "EUR",
                "unit": "per_group_day",
            }
        ],
        exchange_rates=[
            {
                "source_currency": "USD",
                "target_currency": "EUR",
                "rate": "0",
                "reference": "User assumption",
            }
        ],
    )
    assert result["response"]["budget"]["status"] == "invalid"
    assert "Budget status: invalid" in result["final_answer"]


def test_mixed_recommendations_cannot_be_silently_reduced_to_arithmetic() -> None:
    result, client, rag = invoke(
        [
            analysis(intent="budget", currency="EUR"),
            analysis(intent="information_budget", currency="EUR"),
            draft(),
            verdict((True, True)),
        ],
        "Suggest Budapest museums and estimate costs in EUR.",
    )
    assert rag.calls and result["response"]["citations"]
    assert result["response"]["budget"]["status"] == "partially_priced"
    assert (
        len([call for call in client.calls if call["schema"] in {"Analysis", "CombinedAnalysis"}])
        == 2
    )
