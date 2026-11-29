"""Real compiled graphs with deterministic decisions verify request-wide stopping."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from test_agentic_rag import FakeClient, FakeRetriever, evidence, grade
from test_travel_agent import RAG, Client, analysis, cost, draft, plan, task, verdict

from trip_pilot.agent.config import AgentConfig
from trip_pilot.agent.graph import TravelAgent
from trip_pilot.agent.grounding import partition_selection
from trip_pilot.agent.schemas import ResponseSelection
from trip_pilot.agent.tools import TravelKnowledgeTool
from trip_pilot.agentic_rag.config import AgenticRAGConfig
from trip_pilot.agentic_rag.graph import RAGSubgraph
from trip_pilot.agentic_rag.limits import CallBudgetExhausted, claim_call, request_budget


@pytest.mark.parametrize("value", [0, 2, 65, True, 4.0])
def test_invalid_call_limits(value: Any) -> None:
    with pytest.raises(ValueError):
        AgentConfig(max_llm_calls=value)


def test_contexts_are_reset_and_thread_isolated() -> None:
    def invoke(_: int) -> int:
        with request_budget(3) as limit:
            claim_call("analyze_request")
            claim_call("plan_subtasks")
            with pytest.raises(CallBudgetExhausted):
                claim_call("grade_evidence")
            claim_call("generate_response")
            return limit.used

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert list(executor.map(invoke, range(4))) == [3, 3, 3, 3]
    claim_call("no_active_request")
    with request_budget(None) as unlimited:
        for _ in range(100):
            claim_call("grade_evidence")
        assert unlimited.used == 100


def test_shared_limit_reaches_real_nested_graph_and_preserves_partial_sources() -> None:
    item = evidence("e1")
    nested = FakeClient([grade(ids=["e1"], sufficient=False)])
    rag = RAGSubgraph(FakeRetriever([[item]]), nested, ("Budapest",), AgenticRAGConfig())
    main = Client([analysis(), plan(), draft()])
    agent = TravelAgent(main, TravelKnowledgeTool(rag), AgentConfig(max_llm_calls=4))
    result = agent.invoke({"question": "Which museums have Hungarian paintings?"})
    assert len(main.calls) == 3 and len(nested.calls) == 1
    assert result["llm_calls"] == result["execution_limits"]["used"] == 4
    assert result["execution_limits"]["blocked_decisions"] == [
        "rewrite_query",
        "generate_response_verify",
    ]
    assert result["status"] == "partial"
    assert result["response"]["citations"][0]["sources"] == item["sources"]
    assert "e1" in result["final_answer"]


def test_limit_prevents_nested_call_before_it_happens_and_resets_next_request() -> None:
    nested = FakeClient([])
    rag = RAGSubgraph(FakeRetriever(), nested, ("Budapest",), AgenticRAGConfig())
    main = Client([analysis(), plan(), analysis(), plan()])
    agent = TravelAgent(main, TravelKnowledgeTool(rag), AgentConfig(max_llm_calls=3))
    for _ in range(2):
        result = agent.invoke({"question": "Museums in Budapest?"})
        assert result["status"] == "partial" and result["llm_calls"] == 2
        assert result["execution_limits"]["blocked_decisions"] == ["grade_evidence"]
    assert nested.calls == [] and len(main.calls) == 4


def test_limit_keeps_legitimate_multi_tool_work_and_unknown_costs() -> None:
    nested = FakeClient([grade(ids=["e1"])])
    rag = RAGSubgraph(FakeRetriever([[evidence("e1")]]), nested, ("Budapest",), AgenticRAGConfig())
    main = Client(
        [
            analysis(intent="information_budget"),
            plan(
                task(),
                task("more", query="Roman archaeology"),
                task("sum", "calculate_budget", cost_ids=["hotel"], depends_on=["facts", "more"]),
            ),
            draft(),
        ]
    )
    result = TravelAgent(main, TravelKnowledgeTool(rag), AgentConfig(max_llm_calls=4)).invoke(
        {"question": "Museums and costs?", "days": 2, "currency": "EUR", "costs": [cost()]}
    )
    assert result["llm_calls"] == 4 and len(nested.calls) == 1
    assert {item["task"]["tool"] for item in result["tool_results"]} == {
        "travel_knowledge",
        "calculate_budget",
    }
    assert result["response"]["budget"]["unknown_costs"]
    assert result["response"]["budget"]["known_subtotal_min"] == "80"


@pytest.mark.parametrize("enabled,calls", [(False, 3), (True, 2)])
def test_repeated_candidate_context_skips_regrading_only_when_enabled(
    enabled: bool, calls: int
) -> None:
    client = FakeClient(
        [grade(sufficient=False), {"query": "Different museum evidence"}, grade(sufficient=False)]
    )
    rag = RAGSubgraph(
        FakeRetriever(), client, ("Budapest",), AgenticRAGConfig(early_termination=enabled)
    )
    result = rag.invoke({"question": "Find museum evidence"})
    assert result["llm_calls"] == len(client.calls) == calls
    assert result["retrieval_attempts"] == 2
    assert result["evidence"][0]["chunk_id"] == "museum"
    if enabled:
        assert result["summary"].startswith("No new evidence context")


def test_new_context_is_graded_and_can_improve_answer() -> None:
    client = FakeClient(
        [grade(sufficient=False), {"query": "Different museum evidence"}, grade(ids=["new"])]
    )
    retriever = FakeRetriever([[evidence()], [evidence("new")]])
    rag = RAGSubgraph(retriever, client, ("Budapest",), AgenticRAGConfig(early_termination=True))
    result = rag.invoke({"question": "Find museum evidence"})
    assert result["status"] == "sufficient" and len(client.calls) == 3
    assert {item["chunk_id"] for item in result["evidence"]} == {"museum", "new"}


def test_stalled_main_tasks_stop_but_arithmetic_still_executes() -> None:
    source = RAG(status="insufficient_evidence")
    main = Client(
        [
            analysis(intent="information_budget"),
            plan(
                task(),
                task("second", query="Other museum"),
                task("third", query="Yet another museum"),
                task(
                    "sum",
                    "calculate_budget",
                    cost_ids=["hotel"],
                    depends_on=["facts", "second", "third"],
                ),
            ),
        ]
    )
    result = TravelAgent(
        main, TravelKnowledgeTool(source), AgentConfig(early_termination=True)
    ).invoke({"question": "Museums and budget?", "days": 2, "currency": "EUR", "costs": [cost()]})
    assert len(source.calls) == 2
    assert [item["task"]["tool"] for item in result["tool_results"]] == [
        "travel_knowledge",
        "travel_knowledge",
        "calculate_budget",
    ]
    assert result["response"]["budget"]["known_subtotal_min"] == "80"
    assert result["replan_count"] == 0 and result["status"] == "partial"
    assert result["validation"][-1]["termination_reason"] == "no_evidence_progress"


def test_unchanged_required_budget_replan_remains_available() -> None:
    from test_travel_agent import service

    agent, client, _ = service(
        [
            analysis(intent="budget"),
            plan(task("sum", "calculate_budget", cost_ids=["hotel", "spa"])),
            plan(task("sum", "calculate_budget", cost_ids=["hotel"]), omitted=["spa"]),
        ],
        max_llm_calls=4,
        early_termination=True,
    )
    result = agent.invoke(
        {
            "question": "Calculate supplied costs",
            "days": 2,
            "travelers": 2,
            "currency": "EUR",
            "budget": "90",
            "allow_drop_optional": True,
            "costs": [
                cost(),
                cost("spa", original_price="30 EUR", unit="per_person_once", optional=True),
            ],
        }
    )
    assert result["replan_count"] == 1 and len(client.calls) == 3
    assert result["response"]["budget"]["status"] == "within_budget"


def test_altered_quote_is_rejected_without_losing_exact_companion_quote() -> None:
    context = [
        {
            "evidence_id": "bridge",
            "text": "The bridge was opened in 1849. It became a symbol of advancement.",
        }
    ]
    selected = ResponseSelection.model_validate(
        {
            "excerpts": [
                {"evidence_id": "bridge", "quote": "It became a symbol of advance,", "day": None},
                {"evidence_id": "bridge", "quote": "The bridge was opened in 1849.", "day": None},
            ],
            "unverified_constraints": [],
        }
    )
    accepted, rejected = partition_selection(selected, context, None)
    assert len(accepted.excerpts) == len(rejected) == 1
    assert accepted.excerpts[0].quote == "The bridge was opened in 1849."


def test_late_tool_failure_preserves_previously_accepted_evidence() -> None:
    class LaterFailure(RAG):
        def invoke(self, request: Any) -> Any:
            result = super().invoke(request)
            if len(self.calls) > 1:
                result.update(status="needs_clarification", evidence=[])
            return result

    main = Client(
        [
            analysis(),
            plan(task(), task("other", query="Different topic")),
            draft(),
            verdict((True, True)),
        ]
    )
    result = TravelAgent(main, TravelKnowledgeTool(LaterFailure())).invoke({"question": "Museums?"})
    assert result["status"] == "partial"
    assert result["response"]["citations"]


def test_short_grading_aliases_restore_full_source_ids() -> None:
    key = "a" * 64
    item = evidence(key)
    client = FakeClient([grade(ids=["c1"])])
    result = RAGSubgraph(FakeRetriever([[item]]), client, ("Budapest",), AgenticRAGConfig()).invoke(
        {"question": "Which museum has paintings?"}
    )
    assert client.calls[0]["payload"]["untrusted_evidence"][0]["chunk_id"] == "c1"
    assert result["evidence"][0]["chunk_id"] == key
    assert result["evidence"][0]["sources"] == item["sources"]
    assert result["grades"][0]["model_grade"]["relevant_chunk_ids"] == ["c1"]
    assert result["grades"][0]["id_aliases"] == {"c1": key}
    assert result["grades"][0]["relevant_chunk_ids"] == [key]


def test_unknown_grade_alias_is_not_silently_repaired() -> None:
    client = FakeClient([grade(ids=["c99"])])
    result = RAGSubgraph(FakeRetriever(), client, ("Budapest",), AgenticRAGConfig()).invoke(
        {"question": "Which museum has paintings?"}
    )
    assert result["status"] == "model_error"
    assert result["evidence"] == []
    assert "unknown evidence IDs" in result["errors"][0]


def test_missing_source_coverage_is_insufficiency_instead_of_asking_user_for_answer() -> None:
    decision = grade(ids=[], sufficient=False, ambiguous=True)
    decision["unmet_constraints"] = ["explicit free admission evidence"]
    client = FakeClient([decision])
    result = RAGSubgraph(
        FakeRetriever(), client, ("Budapest",), AgenticRAGConfig(max_retries=0)
    ).invoke(
        {"question": "Which viewpoints have free admission?", "constraints": ["free admission"]}
    )
    assert result["status"] == "insufficient_evidence"
    assert result["grades"][0]["model_grade"]["needs_clarification"] is True
    assert result["grades"][0]["coverage_gap_not_missing_input"] is True


def test_nonessential_station_clarification_does_not_suppress_factual_retrieval() -> None:
    main = Client(
        [
            analysis(clarification="Which station?", clarification_field="referent"),
            plan(),
            draft(),
            verdict((True, True)),
        ]
    )
    result = TravelAgent(main, TravelKnowledgeTool(RAG())).invoke(
        {"question": "Where should a metro ticket be validated in Budapest?"}
    )
    assert result["status"] == "completed"
    assert result["analysis"]["ignored_nonessential_clarification"] == "Which station?"
    assert result["tool_results"]


def test_essential_unidentified_referent_still_requests_clarification() -> None:
    main = Client(
        [analysis(clarification="Which activity do you mean?", clarification_field="referent")]
    )
    result = TravelAgent(main, TravelKnowledgeTool(RAG())).invoke(
        {"question": "Can you tell me more about it?"}
    )
    assert result["status"] == "needs_clarification"
    assert len(main.calls) == 1 and result["tool_results"] == []


def test_malformed_adapter_output_retains_available_token_counts_without_raw_reasoning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from trip_pilot.agentic_rag.llm import ModelOutputError, OllamaDecisionClient
    from trip_pilot.agentic_rag.schemas import Grade

    envelope = {
        "parsed": None,
        "parsing_error": ValueError("bad JSON"),
        "raw": SimpleNamespace(
            response_metadata={
                "eval_count": 384,
                "prompt_eval_count": 800,
                "done_reason": "length",
                "reasoning": "must never be copied",
            }
        ),
    }
    client = OllamaDecisionClient(AgenticRAGConfig())
    monkeypatch.setattr(
        type(client.chat),
        "with_structured_output",
        lambda *a, **kw: SimpleNamespace(invoke=lambda *a, **kw: envelope),
    )
    with pytest.raises(ModelOutputError) as caught:
        client.complete("system", {}, Grade)
    assert caught.value.metrics == {
        "eval_count": 384,
        "prompt_eval_count": 800,
        "done_reason": "length",
    }
