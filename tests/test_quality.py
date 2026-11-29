"""Quality safeguards with deterministic retrieval and mocked local decisions."""

import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from test_agentic_rag import FakeClient, FakeRetriever, grade
from test_agentic_rag import service as rag_service
from test_travel_agent import RAG, Client, analysis, cost, draft, evidence, plan, task, verdict

from trip_pilot.agent.config import AgentConfig
from trip_pilot.agent.graph import TravelAgent
from trip_pilot.agent.grounding import partition_selection, selection_from_draft
from trip_pilot.agent.schemas import Analysis, GroundingCheck, InformationDraft, ResponseDraft
from trip_pilot.agent.tools import TravelKnowledgeTool
from trip_pilot.agentic_rag.config import AgenticRAGConfig
from trip_pilot.agentic_rag.llm import ModelOutputError, OllamaDecisionClient
from trip_pilot.assessment.functional import main as functional_main
from trip_pilot.rag.constraints import supports_free_admission
from trip_pilot.rag.lexical import LexicalIndex, fuse
from trip_pilot.rag.retrieval import Retriever


def test_computed_intent_fields_round_trip_through_real_adapter() -> None:
    parsed = Analysis.model_validate(analysis(intent="budget"))
    client = OllamaDecisionClient(AgenticRAGConfig(context_size=16384))
    client.chat = SimpleNamespace(
        with_structured_output=lambda *a, **k: SimpleNamespace(
            invoke=lambda *a, **k: {"parsed": parsed, "raw": None}
        )
    )
    completion = client.complete("Classify", {}, Analysis)
    assert "needs_knowledge" not in completion.value
    result = Analysis.model_validate(completion.value)
    assert result.needs_budget and not result.needs_knowledge and not result.itinerary


def test_single_intent_cannot_express_contradictory_tool_flags() -> None:
    result = Analysis.model_validate(analysis(intent="itinerary_budget"))
    assert result.itinerary and result.needs_budget and result.needs_knowledge
    with pytest.raises(ValueError):
        Analysis.model_validate({**analysis(), "needs_knowledge": False})


def test_structured_repair_is_bounded_and_counted_in_order() -> None:
    client = Client([{}, analysis(), plan(), draft(), verdict((True, True))])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke(
        {"question": "Which art museum?"}
    )
    assert result["status"] == "completed"
    assert result["llm_calls"] == 6  # Five main attempts including verification, one nested grade.
    assert "validation_error" in result["llm_events"][0]
    assert "decision" in result["llm_events"][1]
    assert len([event for event in result["llm_events"] if event["node"] == "analyze_request"]) == 2
    failed = TravelAgent(Client([{}, {}]), TravelKnowledgeTool(RAG())).invoke(
        {"question": "Which museum?"}
    )
    assert failed["status"] == "model_error" and failed["llm_calls"] == 2


def test_valid_synthesis_keeps_quote_provenance_and_verification_event() -> None:
    proposal = draft()
    proposal["claims"][0]["claim"] = "Discover Hungarian paintings at this museum."
    client = Client([analysis(), plan(), proposal, verdict((True, True))])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke(
        {"question": "Which museum has Hungarian paintings?"}
    )
    assert result["status"] == "completed" and result["llm_calls"] == 5
    assert "Discover Hungarian paintings" in result["final_answer"]
    citation = result["response"]["citations"][0]
    assert citation["quote"] in evidence()["text"] and citation["sources"] == evidence()["sources"]
    assert result["llm_events"][-1]["node"] == "generate_response_verify"


def test_rejected_synthesized_claim_is_never_rendered() -> None:
    proposal = draft()
    proposal["claims"][0]["claim"] = "A bath from ancient Rome is on display."
    client = Client([analysis(), plan(), proposal, verdict((False, False))])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke({"question": "Roman remains?"})
    assert "ancient Rome" not in result["final_answer"]
    assert result["response"]["citations"] == [] and result["status"] == "partial"
    assert result["evidence"]  # Accepted source pool survives response rejection.


def test_synthesis_without_verification_falls_back_to_exact_source() -> None:
    proposal = draft()
    proposal["claims"][0]["claim"] = "Discover Hungarian paintings at this museum."

    class CountedRAG(RAG):
        def invoke(self, request: Any) -> Any:
            from trip_pilot.agentic_rag.limits import claim_call

            claim_call("grade_evidence")
            return super().invoke(request)

    client = Client([analysis(), plan(), proposal])
    result = TravelAgent(
        client, TravelKnowledgeTool(CountedRAG()), AgentConfig(max_llm_calls=4)
    ).invoke({"question": "Paintings?"})
    assert "Discover" not in result["final_answer"]
    assert "A museum with Hungarian paintings." in result["final_answer"]
    assert result["status"] == "partial" and result["response"]["synthesis_fallback"]


def test_numeric_hallucination_fails_before_semantic_grading() -> None:
    proposal = draft()
    proposal["claims"][0]["claim"] = "Admission costs 99 EUR."
    context = [{"evidence_id": "e1", "text": evidence()["text"]}]
    selected = selection_from_draft(ResponseDraft.model_validate(proposal), context, {})
    with pytest.raises(ModelOutputError):
        partition_selection(
            selected,
            context,
            None,
        )


def test_unknown_activity_remains_arithmetic_only_and_not_zero() -> None:
    client = Client(
        [
            analysis(intent="budget"),
            plan(task("sum", "calculate_budget", cost_ids=["hotel", "unknown"])),
        ]
    )
    rag = RAG()
    result = TravelAgent(client, TravelKnowledgeTool(rag)).invoke(
        {
            "question": "Calculate these supplied assumptions; preserve the unknown excursion.",
            "days": 2,
            "currency": "EUR",
            "budget": "180",
            "costs": [
                cost(original_price="55 EUR"),
                cost(id="unknown", original_price="", unit="per_group_once", origin="unknown"),
            ],
        }
    )
    budget = result["response"]["budget"]
    assert not rag.calls and budget["known_subtotal_min"] == "110"
    assert budget["status"] == "partially_priced" and budget["itemized"][1]["total_min"] is None


def test_terminal_retrieval_failure_does_not_suppress_independent_arithmetic() -> None:
    client = Client(
        [
            analysis(intent="information_budget"),
            plan(task(), task("sum", "calculate_budget", cost_ids=["hotel"], depends_on=["facts"])),
        ]
    )
    result = TravelAgent(client, TravelKnowledgeTool(RAG(status="model_unavailable"))).invoke(
        {
            "question": "Recommend museums and calculate my hotel assumption.",
            "days": 2,
            "currency": "EUR",
            "costs": [cost()],
        }
    )
    assert [item["task"]["tool"] for item in result["tool_results"]] == [
        "travel_knowledge",
        "calculate_budget",
    ]
    assert result["response"]["budget"]["known_subtotal_min"] == "80"
    assert result["response"]["budget"]["status"] == "partially_priced"


def test_evidence_price_ids_cannot_collide_with_user_cost_ids() -> None:
    client = Client(
        [
            analysis(intent="information_budget"),
            plan(
                task(), task("sum", "calculate_budget", cost_ids=["source_1"], depends_on=["facts"])
            ),
            draft(),
            verdict((True, True)),
        ]
    )
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke(
        {
            "question": "Museums and hotel costs?",
            "days": 2,
            "currency": "EUR",
            "costs": [cost(id="source_1")],
        }
    )
    budget = result["response"]["budget"]
    assert budget["status"] == "partially_priced" and not budget["errors"]
    ids = [item["id"] for item in budget["itemized"]]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize(
    "price,expected",
    [
        ("Free to visit", True),
        ("Free entry.", True),
        ("Free to visit only on Mondays", False),
        ("Free for children", False),
        ("", False),
    ],
)
def test_explicit_free_price_forms_remain_conservative(price: str, expected: bool) -> None:
    item = evidence()
    item["sources"][0]["listing"]["fields"]["price"] = price
    assert supports_free_admission(item) is expected


def test_bm25_and_fusion_are_deterministic_and_handle_missing_terms() -> None:
    index = LexicalIndex(["A restaurant with goulash", "Roman mosaics in Aquincum", "Metro trains"])
    assert index.rank("Roman mosaic", {0, 1, 2}) == [1]
    assert index.rank("not-in-corpus", {0, 1, 2}) == []
    assert fuse([0, 1, 2], [2]) == [2, 0, 1]
    assert fuse([0, 1, 2], [2])[0] == 2


def test_hybrid_order_does_not_change_cosine_or_source_metadata() -> None:
    chunks = []
    for index, text in enumerate(["Modern restaurants", "Metro trains", "Roman mosaics Aquincum"]):
        value = {**evidence(), "chunk_id": str(index), "text": text}
        chunks.append(SimpleNamespace(text=text, to_dict=lambda value=value: value))
    embedder = SimpleNamespace(
        descriptor={"max_sequence_tokens": 256},
        token_count=lambda _: 3,
        encode=lambda _: np.array([[1, 0]], dtype=np.float32),
    )
    native = SimpleNamespace(
        d=2, search=lambda *a: (np.array([[0.9, 0.6, 0.3]]), np.array([[0, 1, 2]]))
    )
    result = Retriever(
        native, chunks, embedder, {"configuration": {"embedding": embedder.descriptor}}, hybrid=True
    ).search("Roman mosaics", 2)
    assert result["matches"][0]["chunk_id"] == "2"
    assert result["matches"][0]["score"] == 0.3
    assert result["matches"][0]["sources"] == evidence()["sources"]


def test_outside_corpus_grade_stops_rewriting() -> None:
    client = FakeClient([{**grade(sufficient=False), "retry_useful": False}])
    result = rag_service(client, FakeRetriever()).invoke({"question": "Confirm live availability."})
    assert result["status"] == "insufficient_evidence" and result["llm_calls"] == 1
    assert result["retry_count"] == 0


def test_supported_but_irrelevant_claim_is_rejected() -> None:
    check = GroundingCheck(
        checks=[
            {"index": 0, "supported": True, "relevant": False},
            {"index": 1, "supported": True, "relevant": True},
            {"index": 2, "supported": False, "relevant": True},
        ],
        missing_constraints=[],
    )
    assert check.accepted == [1]


def test_itinerary_day_label_is_not_a_source_numeric_fact() -> None:
    proposal = draft()
    proposal["claims"][0].update(claim="Visit this museum on day 2.", day=2)
    context = [{"evidence_id": "e1", "text": evidence()["text"]}]
    selected = selection_from_draft(ResponseDraft.model_validate(proposal), context, {})
    valid, rejected = partition_selection(selected, context, 2)
    assert valid.excerpts[0].day == 2 and not rejected
    proposal["claims"][0]["claim"] = "Visit this museum on day 1."
    selected = selection_from_draft(ResponseDraft.model_validate(proposal), context, {})
    with pytest.raises(ModelOutputError):
        partition_selection(selected, context, 2)


def test_missing_mock_verdict_cannot_implicitly_approve_synthesis() -> None:
    proposal = draft()
    proposal["claims"][0]["claim"] = "Discover Hungarian paintings at this museum."
    client = Client([analysis(), plan(), proposal])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke({"question": "Art museums?"})
    assert result["status"] == "partial"
    assert result["response"]["synthesis_fallback"]
    assert "Discover" not in result["final_answer"]
    assert [call["schema"] for call in client.calls][-2:] == ["GroundingCheck"] * 2


@pytest.mark.parametrize("supported,relevant", [(False, True), (True, False)])
def test_graph_omits_claim_when_either_verification_dimension_fails(
    supported: bool, relevant: bool
) -> None:
    client = Client([analysis(), plan(), draft(), verdict((supported, relevant))])
    result = TravelAgent(client, TravelKnowledgeTool(RAG())).invoke({"question": "Art museums?"})
    assert not result["response"]["citations"]
    assert result["response"]["rejected_selections"]


def test_information_answer_cannot_pad_six_claims() -> None:
    claim = {"evidence_id": "E1", "claim": "A supported museum recommendation.", "day": None}
    with pytest.raises(ValueError):
        InformationDraft(claims=[claim] * 4, unverified_constraints=[])


def test_separate_verification_client_uses_the_same_request_allowance() -> None:
    main = Client([analysis(), plan(), draft()])
    verifier = Client(
        [{"checks": [{"index": 0, "supported": True, "relevant": True}], "missing_constraints": []}]
    )
    result = TravelAgent(main, TravelKnowledgeTool(RAG()), verification_client=verifier).invoke(
        {"question": "Which museum has Hungarian paintings?"}
    )
    assert result["llm_calls"] == 5
    assert result["llm_events"][-1]["node"] == "generate_response_verify"
    assert result["response"]["citations"]


def test_functional_runner_refuses_overwrite_before_loading_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marker = tmp_path / "evidence.txt"
    marker.write_text("preserve original bytes", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["functional", "--output", str(tmp_path)])
    with pytest.raises(ValueError, match="immutable"):
        functional_main()
    assert marker.read_text() == "preserve original bytes"


def test_functional_runner_rejects_unknown_subset_without_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "new-run"
    monkeypatch.setattr(sys, "argv", ["functional", "--output", str(output), "--case", "absent"])
    with pytest.raises(ValueError, match="Unknown diagnostic"):
        functional_main()
    assert not output.exists()
