"""Five explicit LangGraph nodes: independently executable evidence retrieval."""

import re
from collections.abc import Callable
from time import perf_counter
from typing import Any, Protocol, cast

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import ValidationError

from trip_pilot.agentic_rag.config import AgenticRAGConfig
from trip_pilot.agentic_rag.evidence import context_record, context_size, select_context
from trip_pilot.agentic_rag.limits import CallBudgetExhausted, claim_call
from trip_pilot.agentic_rag.llm import DecisionClient, ModelOutputError, ModelUnavailable
from trip_pilot.agentic_rag.prompts import GRADE_SYSTEM, PROMPT_VERSION, REWRITE_SYSTEM
from trip_pilot.agentic_rag.schemas import (
    Evidence,
    Grade,
    NodeEvent,
    RAGInput,
    RAGOutput,
    RAGState,
    Request,
    Rewrite,
)
from trip_pilot.rag.config import RetrievalError
from trip_pilot.rag.constraints import requests_free_admission, supports_free_admission


class EvidenceRetriever(Protocol):
    def search(self, query: str, top_k: int = 5) -> dict[str, Any]: ...


def _event(
    state: RAGState,
    name: str,
    started: float,
    route: str,
    *,
    ids: list[str] | None = None,
    details: dict[str, Any] | None = None,
) -> list[NodeEvent]:
    trace = list(state.get("trace", []))
    trace.append(
        {
            "order": len(trace) + 1,
            "node": name,
            "duration_seconds": perf_counter() - started,
            "retry_count": state.get("retry_count", 0),
            "route": route,
            "query": state.get("query", ""),
            "chunk_ids": ids or [],
            "details": details or {},
        }
    )
    return trace


def _grade_route(state: RAGState, config: AgenticRAGConfig) -> str:
    if state["status"] == "pending" and state["retry_count"] < config.max_retries:
        return "rewrite_query"
    return "return_evidence"


def build_rag_subgraph(
    retriever: EvidenceRetriever,
    client: DecisionClient,
    destinations: tuple[str, ...],
    config: AgenticRAGConfig,
    *,
    query_token_count: Callable[[str], int] | None = None,
    query_token_limit: int = 256,
) -> Any:
    """Compile with already-loaded dependencies; nodes never load an index or model."""

    def prepare_query(state: RAGState) -> RAGState:
        started = perf_counter()
        prepared: RAGState = {
            "original_question": str(state.get("question", "")),
            "destination": str(state.get("destination", "Budapest")),
            "constraints": [],
            "query": "",
            "queries": [],
            "status": "pending",
            "retry_count": 0,
            "retrieval_attempts": 0,
            "llm_calls": 0,
            "pool": [],
            "candidates": [],
            "relevant_ids": [],
            "grades": [],
            "trace": [],
            "errors": [],
            "summary": "",
            "started": started,
            "evidence_context_bytes": 2,
        }
        try:
            request = Request.model_validate(
                {
                    key: state[key]
                    for key in ("question", "destination", "constraints")
                    if key in state
                }
            )
            question = request.question.strip()
            if not question or any(
                not item.strip() or len(item) > 120 for item in request.constraints
            ):
                raise ValueError(
                    "Question and constraints must be nonempty; constraints may contain at most 120 characters"
                )
            canonical = next(
                (
                    name
                    for name in destinations
                    if name.casefold() == request.destination.strip().casefold()
                ),
                None,
            )
            prepared["original_question"] = request.question
            prepared["destination"] = canonical or request.destination.strip()
            prepared["constraints"] = list(
                dict.fromkeys(item.strip() for item in request.constraints)
            )
            if requests_free_admission(question + " " + " ".join(prepared["constraints"])):
                prepared["constraints"] = list(
                    dict.fromkeys([*prepared["constraints"], "free admission"])
                )
            prepared["query"] = question
            if request.constraints:
                prepared["query"] += "\nRequired constraints: " + "; ".join(prepared["constraints"])
            prepared["queries"] = [prepared["query"]]
            if canonical is None:
                prepared.update(
                    {
                        "status": "unsupported_destination",
                        "summary": f"Destination is not indexed. Available: {', '.join(destinations)}.",
                    }
                )
            elif re.fullmatch(
                r"(how much does it cost|is it free|where is it|what about it)[?.! ]*",
                question,
                re.IGNORECASE,
            ):
                prepared.update(
                    {
                        "status": "needs_clarification",
                        "summary": "Specify the activity, attraction or place referred to in the question.",
                    }
                )
            elif query_token_count and query_token_count(prepared["query"]) > query_token_limit:
                prepared.update(
                    {
                        "status": "invalid_input",
                        "summary": "Question exceeds the retrieval model token limit; shorten it.",
                    }
                )
        except (ValidationError, ValueError, TypeError) as exc:
            prepared.update(
                {
                    "status": "invalid_input",
                    "summary": "Provide a nonempty question, destination and valid constraints.",
                }
            )
            prepared["errors"] = [f"Invalid input: {type(exc).__name__}"]
        route = "retrieve_evidence" if prepared["status"] == "pending" else "return_evidence"
        prepared["trace"] = _event(prepared, "prepare_query", started, route)
        return prepared

    def retrieve_evidence(state: RAGState) -> RAGState:
        started = perf_counter()
        updated: RAGState = {**state, "retrieval_attempts": state["retrieval_attempts"] + 1}
        ids: list[str] = []
        details: dict[str, Any] = {}
        try:
            response = retriever.search(state["query"], config.top_k)
            pool = {item["chunk_id"]: item for item in state["pool"]}
            for raw in response["matches"]:
                item = Evidence.model_validate(raw).model_dump()
                if not any(
                    source.get("destination") == state["destination"] for source in item["sources"]
                ):
                    continue
                ids.append(item["chunk_id"])
                if item["chunk_id"] not in pool or item["score"] > pool[item["chunk_id"]]["score"]:
                    pool[item["chunk_id"]] = item
            updated["pool"] = list(pool.values())
            updated["candidates"] = select_context(
                updated["pool"], ids, state["relevant_ids"], config
            )
            updated["evidence_context_bytes"] = context_size(updated["candidates"])
            unchanged_context = (
                config.early_termination
                and state["retry_count"] > 0
                and {item["chunk_id"] for item in updated["candidates"]}
                == {item["chunk_id"] for item in state["candidates"]}
            )
            if unchanged_context:
                updated["status"] = "insufficient_evidence"
                updated["summary"] = (
                    "No new evidence context after rewriting; repeated grading skipped."
                )
            details = {
                "retrieval_timings": response.get("timings", {}),
                "unique_pool_chunks": len(pool),
                "context_chunk_ids": [item["chunk_id"] for item in updated["candidates"]],
                "context_bytes": updated["evidence_context_bytes"],
                "early_termination": unchanged_context,
            }
        except (RetrievalError, ValueError, TypeError, KeyError, OSError) as exc:
            updated.update(
                {
                    "status": "retrieval_error",
                    "summary": "Retrieval failed; check the local index and query.",
                    "errors": [*state["errors"], f"Retrieval failed: {type(exc).__name__}"],
                }
            )
        updated["trace"] = _event(
            updated, "retrieve_evidence", started, "grade_evidence", ids=ids, details=details
        )
        return updated

    def grade_evidence(state: RAGState) -> RAGState:
        started = perf_counter()
        updated: RAGState = {**state}
        metrics: dict[str, Any] = {}
        if state["status"] == "pending":
            if not state["candidates"]:
                updated["summary"] = "No evidence fits the destination and evidence context budget."
            else:
                try:
                    claim_call("grade_evidence")
                    updated["llm_calls"] = state["llm_calls"] + 1
                    aliases = {
                        f"c{index}": item["chunk_id"]
                        for index, item in enumerate(state["candidates"], 1)
                    }
                    records = [
                        {**context_record(item), "chunk_id": alias}
                        for alias, item in zip(aliases, state["candidates"], strict=True)
                    ]
                    result = client.complete(
                        GRADE_SYSTEM,
                        {
                            "original_question": state["original_question"],
                            "destination": state["destination"],
                            "constraints": state["constraints"],
                            "requires_free_admission": "free admission" in state["constraints"],
                            "untrusted_evidence": records,
                        },
                        Grade,
                    )
                    metrics = result.metrics
                    grade = Grade.model_validate(result.value)
                    model_grade = grade.model_dump()
                    grade.relevant_chunk_ids = [
                        aliases.get(key, key) for key in grade.relevant_chunk_ids
                    ]
                    rejected_ids: list[str] = []
                    allowed = {item["chunk_id"] for item in state["candidates"]}
                    if not set(grade.relevant_chunk_ids) <= allowed or (
                        grade.sufficient
                        and (
                            not grade.relevant_chunk_ids
                            or grade.unmet_constraints
                            or grade.needs_clarification
                        )
                    ):
                        raise ModelOutputError(
                            "Grade has unknown evidence IDs or contradictory sufficiency fields"
                        )
                    if "free admission" in state["constraints"]:
                        supported = {
                            item["chunk_id"]
                            for item in state["candidates"]
                            if supports_free_admission(item)
                        }
                        if set(grade.relevant_chunk_ids) - supported:
                            rejected_ids = sorted(set(grade.relevant_chunk_ids) - supported)
                            grade.relevant_chunk_ids = [
                                key for key in grade.relevant_chunk_ids if key in supported
                            ]
                            grade.sufficient = False
                            grade.unmet_constraints = [
                                *grade.unmet_constraints,
                                "Explicit free admission evidence is missing for selected evidence.",
                            ]
                            grade.summary = "Selected evidence did not establish free admission; further evidence is needed."
                    coverage_gap = grade.needs_clarification and bool(grade.unmet_constraints)
                    if coverage_gap:
                        grade.needs_clarification = False
                    updated["relevant_ids"] = list(
                        dict.fromkeys([*state["relevant_ids"], *grade.relevant_chunk_ids])
                    )
                    updated["grades"] = [
                        *state["grades"],
                        {
                            **grade.model_dump(),
                            "model_grade": model_grade,
                            "id_aliases": aliases,
                            "coverage_gap_not_missing_input": coverage_gap,
                            "guard_rejected_ids": rejected_ids,
                        },
                    ]
                    updated["summary"] = grade.summary
                    if grade.needs_clarification:
                        updated["status"] = "needs_clarification"
                    elif grade.sufficient:
                        updated["status"] = "sufficient"
                    elif not grade.retry_useful:
                        updated["status"] = "insufficient_evidence"
                except CallBudgetExhausted:
                    updated["status"] = "insufficient_evidence"
                    updated["summary"] = (
                        "Request-wide LLM-call budget reached; accepted evidence retained."
                    )
                except ModelUnavailable as exc:
                    updated.update(
                        {
                            "status": "model_unavailable",
                            "summary": "Local Ollama is unavailable; evidence has not been accepted.",
                            "errors": [*state["errors"], str(exc)],
                        }
                    )
                except (ModelOutputError, ValueError, TypeError, KeyError) as exc:
                    if isinstance(exc, ModelOutputError) and exc.metrics:
                        metrics = exc.metrics
                    updated.update(
                        {
                            "status": "model_error",
                            "summary": "The model returned an invalid evidence grade; evidence has not been accepted.",
                            "errors": [
                                *state["errors"],
                                f"Invalid grade: {type(exc).__name__}: {exc}",
                            ],
                        }
                    )
        route = _grade_route(updated, config)
        if updated["status"] == "pending" and route == "return_evidence":
            updated["status"] = "insufficient_evidence"
            updated["summary"] = "Retrieval retry limit exhausted. " + updated["summary"]
        updated["trace"] = _event(
            updated,
            "grade_evidence",
            started,
            route,
            ids=updated["relevant_ids"],
            details={
                "model_metrics": metrics,
                "status": updated["status"],
                "prompt_version": PROMPT_VERSION,
            },
        )
        return updated

    def rewrite_query(state: RAGState) -> RAGState:
        started = perf_counter()
        updated: RAGState = {**state}
        metrics: dict[str, Any] = {}
        try:
            claim_call("rewrite_query")
            updated["llm_calls"] = state["llm_calls"] + 1
            result = client.complete(
                REWRITE_SYSTEM,
                {
                    "original_question": state["original_question"],
                    "destination": state["destination"],
                    "constraints": state["constraints"],
                    "previous_queries": state["queries"],
                    "grading_summary": state["summary"],
                },
                Rewrite,
            )
            metrics = result.metrics
            query = Rewrite.model_validate(result.value).query.strip()
            if not query:
                raise ModelOutputError("Rewrite was empty")
            if query.casefold() in {item.casefold() for item in state["queries"]}:
                updated.update(
                    {
                        "status": "insufficient_evidence",
                        "summary": "The rewrite repeated an attempted query; no additional retrieval was run.",
                    }
                )
            else:
                # Make explicit structured constraints present even if the model omits them.
                query += f"\nDestination: {state['destination']}"
                if state["constraints"]:
                    query += "\nRequired constraints: " + "; ".join(state["constraints"])
                if query_token_count and query_token_count(query) > query_token_limit:
                    raise ModelOutputError("Rewritten query exceeds the retrieval token limit")
                if query.casefold() in {item.casefold() for item in state["queries"]}:
                    updated.update(
                        {
                            "status": "insufficient_evidence",
                            "summary": "The constrained rewrite repeated an attempted query; no additional retrieval was run.",
                        }
                    )
                else:
                    updated.update(
                        {
                            "query": query,
                            "queries": [*state["queries"], query],
                            "retry_count": state["retry_count"] + 1,
                        }
                    )
        except CallBudgetExhausted:
            updated["status"] = "insufficient_evidence"
            updated["summary"] = "Request-wide LLM-call budget reached; accepted evidence retained."
        except ModelUnavailable as exc:
            updated.update(
                {
                    "status": "model_unavailable",
                    "summary": "Local Ollama was unavailable during query rewriting.",
                    "errors": [*state["errors"], str(exc)],
                }
            )
        except (ModelOutputError, ValueError, TypeError, KeyError) as exc:
            updated.update(
                {
                    "status": "model_error",
                    "summary": "The rewritten query was invalid; no additional retrieval was run.",
                    "errors": [*state["errors"], f"Invalid rewrite: {type(exc).__name__}"],
                }
            )
        route = "retrieve_evidence" if updated["status"] == "pending" else "return_evidence"
        updated["trace"] = _event(
            updated,
            "rewrite_query",
            started,
            route,
            details={"model_metrics": metrics, "prompt_version": PROMPT_VERSION},
        )
        return updated

    def return_evidence(state: RAGState) -> RAGState:
        started = perf_counter()
        relevant = state["relevant_ids"]
        evidence = select_context(
            [item for item in state["pool"] if item["chunk_id"] in relevant],
            list(relevant),
            list(relevant),
            config,
        )
        updated: RAGState = {
            **state,
            "evidence": evidence,
            "duration_seconds": perf_counter() - state["started"],
        }
        if state["status"] == "sufficient":
            updated["summary"] = (
                f"{len(evidence)} evidence chunks support the original question under the recorded constraints."
            )
        elif state["status"] == "insufficient_evidence":
            updated["summary"] = (
                state["summary"]
                + " "
                + f"Insufficient evidence after {state['retrieval_attempts']} retrieval attempt(s); {len(evidence)} chunks passed relevance and constraint checks."
            )
        elif state["status"] == "needs_clarification" and state["retrieval_attempts"]:
            updated["summary"] = (
                "Clarify the requested activity, location or preferences before sufficient evidence can be selected."
            )
        updated["trace"] = _event(
            updated,
            "return_evidence",
            started,
            "end",
            ids=[item["chunk_id"] for item in evidence],
            details={"status": state["status"]},
        )
        return updated

    graph = StateGraph(RAGState, input_schema=RAGInput, output_schema=RAGOutput)
    graph.add_node("prepare_query", prepare_query)
    graph.add_node("retrieve_evidence", retrieve_evidence)
    graph.add_node("grade_evidence", grade_evidence)
    graph.add_node("rewrite_query", rewrite_query)
    graph.add_node("return_evidence", return_evidence)
    graph.add_edge(START, "prepare_query")
    graph.add_conditional_edges(
        "prepare_query",
        lambda state: "retrieve_evidence" if state["status"] == "pending" else "return_evidence",
        {"retrieve_evidence": "retrieve_evidence", "return_evidence": "return_evidence"},
    )
    graph.add_edge("retrieve_evidence", "grade_evidence")
    graph.add_conditional_edges(
        "grade_evidence",
        lambda state: _grade_route(state, config),
        {"rewrite_query": "rewrite_query", "return_evidence": "return_evidence"},
    )
    graph.add_conditional_edges(
        "rewrite_query",
        lambda state: "retrieve_evidence" if state["status"] == "pending" else "return_evidence",
        {"retrieve_evidence": "retrieve_evidence", "return_evidence": "return_evidence"},
    )
    graph.add_edge("return_evidence", END)
    return graph.compile()


class RAGSubgraph:
    def __init__(
        self,
        retriever: EvidenceRetriever,
        client: DecisionClient,
        destinations: tuple[str, ...],
        config: AgenticRAGConfig,
        *,
        query_token_count: Callable[[str], int] | None = None,
        query_token_limit: int = 256,
    ) -> None:
        self.config = config
        self.compiled = build_rag_subgraph(
            retriever,
            client,
            destinations,
            config,
            query_token_count=query_token_count,
            query_token_limit=query_token_limit,
        )

    def invoke(self, request: RAGInput) -> RAGOutput:
        started = perf_counter()
        with tracing_context(enabled=False):
            result = cast(
                RAGOutput,
                self.compiled.invoke(
                    request,
                    config={"recursion_limit": 12 + 3 * self.config.max_retries, "callbacks": []},
                ),
            )
        result["duration_seconds"] = perf_counter() - started
        return result
