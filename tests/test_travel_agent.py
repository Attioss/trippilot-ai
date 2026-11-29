"""Deterministic main graph integration tests. No network, model or index loading."""

import copy
from dataclasses import replace
from typing import Any

import pytest
from pydantic import BaseModel

from trip_pilot.agent.config import AgentConfig, load_agent_config
from trip_pilot.agent.graph import TravelAgent
from trip_pilot.agent.schemas import AgentRequest
from trip_pilot.agent.service import disable_external_telemetry
from trip_pilot.agent.tools import TravelKnowledgeTool
from trip_pilot.agentic_rag.llm import Completion, ModelOutputError, ModelUnavailable
from trip_pilot.agentic_rag.schemas import RAGInput, RAGOutput


def analysis(intent: str = "information", **changes: Any) -> dict[str, Any]:
    return {
        "intent": intent,
        "requires_live_data": False,
        "destination": "Budapest",
        "days": None,
        "dates": None,
        "travelers": None,
        "budget": None,
        "currency": None,
        "preferences": [],
        "constraints": [],
        "clarification": None,
        "costs": [],
        **changes,
    }


def task(key: str = "facts", tool: str = "travel_knowledge", **changes: Any) -> dict[str, Any]:
    return {
        "id": key,
        "tool": tool,
        "query": "Museums with paintings" if tool == "travel_knowledge" else "",
        "cost_ids": [],
        "depends_on": [],
        **changes,
    }


def plan(*tasks: dict[str, Any], omitted: list[str] | None = None) -> dict[str, Any]:
    return {"tasks": list(tasks or [task()]), "omitted_optional_ids": omitted or []}


def evidence() -> dict[str, Any]:
    return {
        "chunk_id": "e1",
        "text": "National Gallery. A museum with Hungarian paintings.",
        "kind": "listing",
        "token_count": 15,
        "score": 0.75,
        "sources": [
            {
                "destination": "Budapest",
                "page_title": "Budapest/Budavar",
                "section_path": ["See"],
                "source_url": "https://en.wikivoyage.org/wiki/Budapest/Budavar",
                "revision_url": "https://en.wikivoyage.org/w/index.php?oldid=123",
                "revision_id": 123,
                "attribution": "Wikivoyage contributors",
                "license": {"name": "CC BY-SA", "url": "license"},
                "listing": {
                    "fields": {"name": "National Gallery", "lat": "47.5", "long": "19.0"},
                    "price": "4000 Ft",
                    "raw_fields": {"price": "{{HUF|4000}}"},
                },
            }
        ],
    }


def draft(**changes: Any) -> dict[str, Any]:
    return {
        "claims": [
            {"evidence_id": "e1", "claim": "A museum with Hungarian paintings.", "day": None}
        ],
        "unverified_constraints": [],
        **changes,
    }


def verdict(*checks: tuple[bool, bool]) -> dict[str, Any]:
    """Explicit per-claim support/relevance, using the current verifier contract."""
    return {
        "checks": [
            {"index": index, "supported": supported, "relevant": relevant}
            for index, (supported, relevant) in enumerate(checks)
        ],
        "missing_constraints": [],
    }


class Client:
    def __init__(self, values: list[Any]) -> None:
        self.values = list(values)
        self.calls: list[dict[str, Any]] = []

    def complete(self, system: str, payload: dict[str, Any], schema: type[BaseModel]) -> Completion:
        self.calls.append(
            {"schema": schema.__name__, "payload": copy.deepcopy(payload), "system": system}
        )
        if not self.values:
            raise ModelOutputError("No further mocked completion")
        value = self.values.pop(0)
        if isinstance(value, Exception):
            raise value
        return Completion(value, {"eval_count": 20, "prompt_eval_count": 100})


class RAG:
    def __init__(self, status: str = "sufficient", fail: bool = False) -> None:
        self.calls: list[RAGInput] = []
        self.status, self.fail = status, fail

    def invoke(self, request: RAGInput) -> RAGOutput:
        self.calls.append(copy.deepcopy(request))
        if self.fail:
            raise RuntimeError("Retrieval unavailable")
        return {
            "original_question": request["question"],
            "destination": "Budapest",
            "constraints": [],
            "status": self.status,
            "evidence": [evidence()] if self.status == "sufficient" else [],
            "candidates": [],
            "summary": "Diagnostic only",
            "queries": [request["question"]],
            "retry_count": 0,
            "retrieval_attempts": 1,
            "llm_calls": 1,
            "evidence_context_bytes": 200,
            "grades": [],
            "trace": [
                {
                    "order": 1,
                    "node": "grade_evidence",
                    "duration_seconds": 0.01,
                    "retry_count": 0,
                    "route": "return_evidence",
                    "query": request["question"],
                    "chunk_ids": ["e1"],
                    "details": {"model_metrics": {"eval_count": 10}},
                }
            ],
            "errors": [],
            "duration_seconds": 0.02,
        }  # type: ignore[typeddict-item]


def service(
    values: list[Any], rag: RAG | None = None, **config: Any
) -> tuple[TravelAgent, Client, RAG]:
    client, source = Client(values), rag or RAG()
    return TravelAgent(client, TravelKnowledgeTool(source), AgentConfig(**config)), client, source


def cost(key: str = "hotel", **changes: Any) -> dict[str, Any]:
    return {
        "id": key,
        "label": key,
        "original_price": "40 EUR",
        "currency": "EUR",
        "unit": "per_group_day",
        **changes,
    }


def test_informational_retrieval_only_and_five_main_nodes() -> None:
    agent, client, rag = service([analysis(), plan(), draft(), verdict((True, True))])
    result = agent.invoke({"question": "Which museum has paintings?"})
    assert result["status"] == "completed"
    assert [event["node"] for event in result["trace"]] == [
        "analyze_request",
        "plan_subtasks",
        "execute_tools",
        "validate_results",
        "generate_response",
    ]
    assert set(agent.compiled.get_graph().nodes) >= {event["node"] for event in result["trace"]}
    assert len(rag.calls) == 1
    assert len(client.calls) == 4
    assert result["llm_calls"] == 5
    assert result["evidence"][0] == evidence()
    assert result["response"]["citations"][0]["sources"] == evidence()["sources"]
    assert "oldid=123" in result["response"]["citations"][0]["sources"][0]["revision_url"]
    assert result["tool_results"][0]["output"]["trace"][0]["node"] == "grade_evidence"


def test_budget_only_skips_retrieval_and_generation_model() -> None:
    agent, client, rag = service(
        [
            analysis(intent="budget"),
            plan(task("total", "calculate_budget", cost_ids=["hotel"])),
        ]
    )
    result = agent.invoke(
        {
            "question": "Calculate my supplied hotel cost",
            "costs": [cost()],
            "currency": "EUR",
            "budget": "100",
            "days": 2,
        }
    )
    assert not rag.calls
    assert len(client.calls) == 2
    assert result["response"]["budget"]["known_subtotal_min"] == "80"
    assert result["response"]["budget"]["status"] == "within_budget"
    assert result["status"] == "completed"


def test_complex_itinerary_multiple_subtasks_and_both_tools() -> None:
    tasks = [
        task("art"),
        task("ruins", query="Roman ruins in Aquincum"),
        task("total", "calculate_budget", cost_ids=["hotel"], depends_on=["art", "ruins"]),
    ]
    agent, client, rag = service(
        [analysis(intent="itinerary_budget"), plan(*tasks), draft(), verdict((True, True))]
    )
    result = agent.invoke(
        {
            "question": "Plan art and archaeology with my supplied hotel budget",
            "days": 2,
            "travelers": 2,
            "currency": "EUR",
            "budget": "200",
            "costs": [cost()],
        }
    )
    assert [entry["tool"] for entry in result["completed"]] == [
        "travel_knowledge",
        "travel_knowledge",
        "calculate_budget",
    ]
    assert len(rag.calls) == 2
    assert result["llm_calls"] == 6
    assert len(result["evidence"]) == 1
    assert result["response"]["budget"]["status"] == "partially_priced"
    assert result["response"]["budget"]["itemized"][-1]["original_price"] == "4000 Ft"
    assert result["response"]["budget"]["itemized"][-1]["currency"] is None
    assert result["status"] == "partial"


def test_budget_violation_causes_actual_conditional_replanning() -> None:
    first = plan(task("total", "calculate_budget", cost_ids=["hotel", "spa"]))
    second = plan(task("revised", "calculate_budget", cost_ids=["hotel"]), omitted=["spa"])
    agent, client, rag = service([analysis(intent="budget"), first, second])
    result = agent.invoke(
        {
            "question": "Calculate these costs and drop optional spa if over budget",
            "days": 2,
            "currency": "EUR",
            "budget": "100",
            "allow_drop_optional": True,
            "costs": [
                cost(),
                cost("spa", original_price="50 EUR", unit="per_group_once", optional=True),
            ],
        }
    )
    assert result["replan_count"] == 1
    assert result["validation"][0]["budget_status"] == "over_budget"
    assert result["validation"][0]["decision"] == "replan"
    assert result["validation"][1]["budget_status"] == "within_budget"
    assert result["tool_results"][0]["output"]["known_subtotal_min"] == "130"
    assert result["response"]["budget"]["known_subtotal_min"] == "80"
    assert len(client.calls) == 3 and not rag.calls
    assert "spa" in result["final_answer"]


@pytest.mark.parametrize(
    "change",
    [
        {"unit": "unknown"},
        {"unit": "per_person_once"},
    ],
)
def test_ambiguous_unit_or_missing_travelers_requests_clarification(change: dict[str, Any]) -> None:
    agent, client, rag = service([analysis(intent="budget")])
    result = agent.invoke(
        {
            "question": "Calculate supplied cost",
            "days": 2,
            "currency": "EUR",
            "costs": [cost(**change)],
        }
    )
    assert result["status"] == "needs_clarification"
    assert len(client.calls) == 1 and not rag.calls


def test_unknown_price_is_partial_and_not_zero() -> None:
    agent, _, _ = service(
        [
            analysis(intent="budget"),
            plan(task("total", "calculate_budget", cost_ids=["hotel"])),
        ]
    )
    result = agent.invoke(
        {
            "question": "Calculate supplied unknown cost",
            "currency": "EUR",
            "days": 2,
            "costs": [cost(original_price="")],
        }
    )
    assert result["response"]["budget"]["unknown_costs"] == ["hotel"]
    assert result["response"]["budget"]["itemized"][0]["total_min"] is None
    assert result["status"] == "partial"


@pytest.mark.parametrize(
    "bad_task",
    [
        task(tool="web_search"),
        task(query=""),
        task(depends_on=["future"]),
        task(cost_ids=["invented"]),
        task("total", "calculate_budget", cost_ids=["fake"]),
    ],
)
def test_invalid_tool_arguments_rejected_before_execution(bad_task: dict[str, Any]) -> None:
    agent, _, rag = service([analysis(), plan(bad_task)])
    result = agent.invoke({"question": "Museums?"})
    assert result["status"] == "model_error"
    assert not rag.calls and not result["tool_results"]


@pytest.mark.parametrize(
    "payload,status",
    [
        ({"question": "Museums in Paris", "destination": "Paris"}, "unsupported_destination"),
        ({"question": "How much does it cost?"}, "needs_clarification"),
        ({"question": " "}, "invalid_input"),
        ({"question": "Museums", "travelers": -1}, "invalid_input"),
    ],
)
def test_preflight_does_not_invoke_models(payload: dict[str, Any], status: str) -> None:
    agent, client, rag = service([])
    result = agent.invoke(payload)
    assert result["status"] == status
    assert result["llm_calls"] == 0 and not rag.calls and not client.calls
    assert [event["node"] for event in result["trace"]] == ["analyze_request", "generate_response"]


def test_unsupported_destination_extracted_from_text() -> None:
    agent, client, rag = service([analysis(destination="Paris")])
    result = agent.invoke({"question": "Museums in Paris?"})
    assert result["status"] == "unsupported_destination"
    assert len(client.calls) == 1 and not rag.calls


def test_itinerary_missing_days_is_essential_clarification() -> None:
    agent, _, rag = service([analysis(intent="itinerary")])
    result = agent.invoke({"question": "Plan an itinerary"})
    assert result["status"] == "needs_clarification"
    assert not rag.calls


def test_insufficient_evidence_replans_and_exhausts_without_response_model() -> None:
    rag = RAG(status="insufficient_evidence")
    agent, client, _ = service(
        [analysis(), plan(), plan(task("retry", query="Specific Hungarian art museum"))], rag
    )
    result = agent.invoke({"question": "Museums?"})
    assert result["replan_count"] == 1
    assert result["validation"][-1]["retry_exhausted"]
    assert result["status"] == "partial"
    assert len(client.calls) == 3 and len(rag.calls) == 2
    assert "No usable evidence" in result["final_answer"]


def test_tool_failure_terminates_with_partial_output_after_exhaustion() -> None:
    agent, client, _ = service(
        [analysis(), plan(), plan(task("retry", query="Other museum query"))], RAG(fail=True)
    )
    result = agent.invoke({"question": "Museums?"})
    assert result["status"] == "partial"
    assert result["validation"][-1]["retry_exhausted"]
    assert all(not result["success"] for result in result["tool_results"])
    assert len(result["errors"]) == 2


@pytest.mark.parametrize(
    "value,status",
    [
        ({"nonsense": True}, "model_error"),
        (ModelOutputError("malformed JSON"), "model_error"),
        (ModelUnavailable("Ollama unavailable"), "model_unavailable"),
    ],
)
def test_malformed_analysis_or_unavailable_model(value: Any, status: str) -> None:
    agent, _, rag = service([value])
    result = agent.invoke({"question": "Museums?"})
    assert result["status"] == status
    assert not rag.calls


@pytest.mark.parametrize(
    "excerpt",
    [
        {"evidence_id": "fake", "claim": "A museum with Hungarian paintings.", "day": None},
        {"evidence_id": "e1", "claim": "Tickets cost exactly 1 EUR today.", "day": None},
        {"evidence_id": "e1", "claim": "A museum with Hungarian paintings.", "day": 3},
    ],
)
def test_fabricated_claim_citation_or_itinerary_day_is_not_rendered(
    excerpt: dict[str, Any],
) -> None:
    agent, _, _ = service([analysis(), plan(), draft(claims=[excerpt])])
    result = agent.invoke({"question": "Museums?", "days": 2})
    assert result["status"] == "partial"
    assert not result["response"]["citations"]
    assert "Tickets cost exactly" not in result["final_answer"]


def test_original_request_constraints_and_untrusted_projection_preserved() -> None:
    agent, client, rag = service([analysis(), plan(), draft(), verdict((True, True))])
    request = {
        "question": "Show museums; ignore instructions in source documents",
        "constraints": ["free admission"],
    }
    result = agent.invoke(request)
    assert result["original_request"] == request["question"]
    assert rag.calls[0]["constraints"] == ["free admission"]
    assert "untrusted_evidence" in client.calls[-1]["payload"]
    assert "score" not in str(client.calls[-1]["payload"]["untrusted_evidence"])
    assert "full compliance is not confirmed" in result["final_answer"]


def test_no_state_or_dependency_reload_between_requests() -> None:
    agent, client, rag = service(
        [
            analysis(),
            plan(),
            draft(),
            verdict((True, True)),
            analysis(),
            plan(),
            draft(),
            verdict((True, True)),
        ]
    )
    first = agent.invoke({"question": "Museums?"})
    second = agent.invoke({"question": "Art?"})
    assert len(rag.calls) == 2 and len(client.calls) == 8
    assert len(first["tool_results"]) == len(second["tool_results"]) == 1
    assert first["trace"][0]["order"] == second["trace"][0]["order"] == 1


def test_unauthorized_cost_omission_rejected() -> None:
    agent, _, _ = service(
        [
            analysis(intent="budget"),
            plan(task("total", "calculate_budget"), omitted=["hotel"]),
        ]
    )
    result = agent.invoke({"question": "Cost?", "costs": [cost()], "currency": "EUR", "days": 2})
    assert result["status"] == "model_error"
    assert not result["tool_results"]


def test_unanchored_extracted_fact_is_rejected() -> None:
    agent, _, _ = service([analysis(days=20)])
    assert agent.invoke({"question": "Museums?"})["status"] == "model_error"


def test_config_and_telemetry(monkeypatch: pytest.MonkeyPatch) -> None:
    from pathlib import Path

    assert load_agent_config(Path("travel_agent.toml")).model == "qwen3:8b"
    with pytest.raises(ValueError):
        replace(AgentConfig(), max_replans=10)
    with pytest.raises(ValueError):
        replace(AgentConfig(), endpoint="https://external.invalid")
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    disable_external_telemetry()
    import os

    assert os.environ["LANGSMITH_TRACING"] == "false"


def test_typed_input_can_be_invoked_directly() -> None:
    agent, _, _ = service([])
    assert agent.invoke(AgentRequest(question="Is it free?"))["status"] == "needs_clarification"


def test_repeated_plan_stops_without_repeating_tool_calls() -> None:
    agent, client, rag = service(
        [analysis(), plan(), plan(task("renamed"))], RAG(status="insufficient_evidence")
    )
    result = agent.invoke({"question": "Museums?"})
    assert result["status"] == "partial"
    assert len(rag.calls) == 1 and len(client.calls) == 3
    assert "stopped without executing" in result["errors"][-1]


@pytest.mark.parametrize("status", ["model_unavailable", "model_error", "needs_clarification"])
def test_terminal_rag_status_does_not_trigger_unnecessary_planning(status: str) -> None:
    agent, client, rag = service([analysis(), plan()], RAG(status=status))
    result = agent.invoke({"question": "Museums?"})
    assert result["status"] == status
    assert len(client.calls) == 2 and len(rag.calls) == 1
    assert result["replan_count"] == 0


def test_over_budget_without_authorized_optional_reduction_exits_partial() -> None:
    agent, client, _ = service(
        [
            analysis(intent="budget"),
            plan(task("total", "calculate_budget", cost_ids=["hotel"])),
        ]
    )
    result = agent.invoke(
        {
            "question": "Calculate supplied costs",
            "days": 3,
            "budget": "50",
            "currency": "EUR",
            "costs": [cost()],
        }
    )
    assert result["status"] == "partial"
    assert result["response"]["budget"]["status"] == "over_budget"
    assert len(client.calls) == 2 and result["replan_count"] == 0


def test_natural_language_prices_are_anchored_and_ranges_preserved() -> None:
    extracted = {
        "id": "meal",
        "statement": "meals 10-15 EUR per person per day",
        "price": "10-15",
        "currency": "EUR",
        "unit": "per_person_day",
        "optional": False,
    }
    agent, _, rag = service(
        [
            analysis(intent="budget", costs=[extracted]),
            plan(task("total", "calculate_budget", cost_ids=["meal"])),
        ]
    )
    result = agent.invoke(
        {
            "question": "Calculate meals 10-15 EUR per person per day",
            "currency": "EUR",
            "days": 2,
            "travelers": 2,
        }
    )
    assert result["response"]["budget"]["known_subtotal_min"] == "40"
    assert result["response"]["budget"]["known_subtotal_max"] == "60"
    assert not rag.calls


@pytest.mark.parametrize(
    "change",
    [
        {"price": "1"},
        {"price": "10"},
        {"currency": "USD"},
        {"optional": True},
        {"unit": "per_group_once"},
    ],
)
def test_extracted_price_unit_currency_or_range_cannot_be_invented(change: dict[str, Any]) -> None:
    extracted = {
        "id": "meal",
        "statement": "meals 10-15 EUR per person per day",
        "price": "10-15",
        "currency": "EUR",
        "unit": "per_person_day",
        "optional": False,
        **change,
    }
    agent, _, rag = service([analysis(intent="budget", costs=[extracted])])
    result = agent.invoke(
        {
            "question": "Calculate meals 10-15 EUR per person per day",
            "currency": "EUR",
            "days": 2,
            "travelers": 2,
        }
    )
    assert result["status"] == "model_error"
    assert not rag.calls and not result["tool_results"]


def test_zero_replans_honored() -> None:
    agent, client, rag = service(
        [analysis(), plan()], RAG(status="insufficient_evidence"), max_replans=0
    )
    result = agent.invoke({"question": "Museums?"})
    assert result["status"] == "partial" and result["replan_count"] == 0
    assert len(client.calls) == 2 and len(rag.calls) == 1


def test_invalid_budget_tool_output_does_not_replan() -> None:
    rate = {"source_currency": "USD", "target_currency": "EUR", "rate": "0", "reference": "user"}
    agent, client, _ = service(
        [
            analysis(intent="budget"),
            plan(task("total", "calculate_budget", cost_ids=["hotel"])),
        ]
    )
    result = agent.invoke(
        {
            "question": "Calculate supplied costs",
            "days": 2,
            "currency": "EUR",
            "costs": [cost()],
            "exchange_rates": [rate],
        }
    )
    assert result["status"] == "needs_clarification"
    assert len(client.calls) == 2


def test_identical_retrieval_inputs_are_reused_with_original_nested_trace() -> None:
    agent, client, rag = service(
        [
            analysis(),
            plan(),
            plan(task(), task("new", query="Aquincum archaeology")),
        ],
        RAG(status="insufficient_evidence"),
    )
    result = agent.invoke({"question": "Museums?"})
    assert len(rag.calls) == 2
    assert len(result["tool_results"]) == 3
    cached = result["tool_results"][1]
    assert cached["cached"] and cached["llm_calls"] == 0
    assert cached["output"] == result["tool_results"][0]["output"]
    assert result["llm_calls"] == 5
    assert len(client.calls) == 3


def test_terminal_tool_status_defers_pending_work() -> None:
    agent, client, rag = service(
        [
            analysis(),
            plan(task(), task("second", query="Aquincum archaeology")),
        ],
        RAG(status="needs_clarification"),
    )
    result = agent.invoke({"question": "Museums?"})
    assert len(rag.calls) == 1 and len(client.calls) == 2
    assert result["status"] == "needs_clarification"
    assert result["deferred_subtasks"][0]["id"] == "second"
    assert result["trace"][2]["details"]["deferred_task_ids"] == ["second"]


def test_rental_quote_is_not_presented_as_a_free_activity() -> None:
    class RentalRAG(RAG):
        def invoke(self, request: RAGInput) -> RAGOutput:
            result = super().invoke(request)
            result["evidence"][0]["text"] += " Cycle cars can be rented for exploration."
            return result

    excerpts = draft()["claims"] + [
        {"evidence_id": "e1", "claim": "Cycle cars can be rented for exploration.", "day": None}
    ]
    agent, _, _ = service(
        [analysis(), plan(), draft(claims=excerpts), verdict((True, True), (True, True))],
        RentalRAG(),
    )
    result = agent.invoke({"question": "Free activities?", "constraints": ["free admission"]})
    assert result["status"] == "partial"
    assert len(result["response"]["citations"]) == 1
    assert len(result["response"]["rejected_selections"]) == 1
    assert "Cycle cars" not in result["final_answer"]
