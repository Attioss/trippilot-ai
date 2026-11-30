"""Five-node main StateGraph with explicit tool selection and bounded replanning."""

import re
from copy import deepcopy
from time import perf_counter
from typing import Any, cast

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from trip_pilot.agent.budget import BudgetInput, CostItem
from trip_pilot.agent.clarification import clarification_context, incomplete_budget_question
from trip_pilot.agent.config import AgentConfig
from trip_pilot.agent.decisions import decision
from trip_pilot.agent.grounding import (
    assign_itinerary,
    partition_selection,
    render_evidence,
    response_context,
    retain_topic_extracts,
    selection_from_draft,
    verify_selection,
)
from trip_pilot.agent.planning import (
    _analysis_details,
    _source_costs,
    essential_clarification,
    requires_combined_intent,
)
from trip_pilot.agent.price_basis import clarified_basis, effective_question
from trip_pilot.agent.prompts import ANALYZE, RESPOND
from trip_pilot.agent.schemas import (
    AgentOutput,
    AgentRequest,
    AgentState,
    Analysis,
    CombinedAnalysis,
    InformationDraft,
    ResponseDraft,
    ResponseSelection,
)
from trip_pilot.agent.tools import BudgetTool, TravelKnowledgeTool
from trip_pilot.agent.topics import balanced_evidence, build_plan, coverage_report, requested_topics
from trip_pilot.agentic_rag.limits import (
    CallBudgetExhausted,
    calls_available,
    request_budget,
)
from trip_pilot.agentic_rag.llm import DecisionClient, ModelOutputError, ModelUnavailable
from trip_pilot.agentic_rag.schemas import Evidence, Request


def _event(state: AgentState, node: str, started: float, route: str, **details: Any) -> AgentState:
    state["route"] = route
    state["trace"] = [
        *state["trace"],
        {
            "order": len(state["trace"]) + 1,
            "node": node,
            "route": route,
            "duration_seconds": perf_counter() - started,
            "replan_count": state["replan_count"],
            "details": details,
        },
    ]
    return state


def _failure(state: AgentState, exc: Exception) -> None:
    state["status"] = "model_unavailable" if isinstance(exc, ModelUnavailable) else "model_error"
    if state["evidence"] or any(
        item.get("output")
        for item in state["tool_results"]
        if item["task"]["tool"] == "calculate_budget"
    ):
        state["status"] = "partial"
    state["errors"] = [*state["errors"], f"{type(exc).__name__}: {exc}"]


def _limited(state: AgentState) -> None:
    state["status"] = "partial"
    state["errors"] = [
        *state["errors"],
        "Request-wide LLM-call budget reached; incomplete work is disclosed.",
    ]


def build_agent(
    client: DecisionClient,
    knowledge: TravelKnowledgeTool,
    budget_tool: BudgetTool,
    config: AgentConfig,
    destinations: tuple[str, ...] = ("Budapest",),
    verification_client: DecisionClient | None = None,
) -> Any:
    def analyze_request(state: AgentState) -> AgentState:
        started = perf_counter()
        updated: AgentState = {
            "request": state.get("request", {}),
            "original_request": "",
            "analysis": {},
            "destination": None,
            "details": {},
            "costs": [],
            "constraints": [],
            "assumptions": [],
            "plan": {},
            "plans": [],
            "pending": [],
            "deferred_subtasks": [],
            "completed": [],
            "tool_results": [],
            "evidence": [],
            "validation": [],
            "replan_count": 0,
            "llm_calls": 0,
            "llm_events": [],
            "trace": [],
            "errors": [],
            "status": "pending",
            "response": {},
            "final_answer": "",
            "duration_seconds": 0.0,
        }
        try:
            request = AgentRequest.model_validate(updated["request"])
            updated["original_request"] = effective_question(request)
            if not request.question.strip():
                raise ValueError("Question must not be blank")
            conflict = None
            for reply in request.clarifications:
                if reply.cost_statement:
                    if reply.cost_statement not in request.question:
                        raise ValueError("Clarification target must occur in the original request")
                    try:
                        clarified_basis(reply.cost_statement, request)
                    except ValueError as exc:
                        conflict = str(exc)
                        updated["response"]["clarification_context"] = {
                            "field": reply.field,
                            "cost_statement": reply.cost_statement,
                            "question": conflict,
                        }
            if conflict:
                updated["status"] = "needs_clarification"
                updated["errors"] = [conflict]
            elif request.destination and request.destination.casefold() not in {
                name.casefold() for name in destinations
            }:
                updated.update(
                    {"status": "unsupported_destination", "destination": request.destination}
                )
            elif not request.clarifications and re.fullmatch(
                r"(how much does it cost|is it free|where is it)[?.! ]*", request.question, re.I
            ):
                updated["status"] = "needs_clarification"
                updated["errors"] = ["Which activity or place do you mean?"]
            else:
                analysis = decision(
                    updated,
                    client,
                    "analyze_request",
                    ANALYZE,
                    {
                        "question": effective_question(request),
                        "provided_details": request.model_dump(
                            exclude={"question", "costs", "clarifications"}, exclude_none=True
                        ),
                        "structured_costs_supplied": bool(request.costs),
                        "supported_destinations": destinations,
                    },
                    CombinedAnalysis if requires_combined_intent(request.question) else Analysis,
                    validate=lambda analysis: _analysis_details(updated, request, analysis),
                )
                updated["analysis"] = analysis.model_dump()
                destination = request.destination or analysis.destination
                if destination is None:
                    destination = "Budapest"
                if (
                    request.destination is None
                    and "budapest" not in request.question.casefold()
                    and destination.casefold() == "budapest"
                ):
                    updated["assumptions"] = [
                        *updated["assumptions"],
                        "Destination defaults to the indexed Budapest corpus.",
                    ]
                updated["destination"] = destination
                if destination.casefold() not in {name.casefold() for name in destinations}:
                    updated["status"] = "unsupported_destination"
                elif (
                    analysis.clarification
                    and (
                        not analysis.needs_knowledge
                        or analysis.clarification_field in {"referent", "duration", "destination"}
                    )
                    and essential_clarification(analysis, request, updated["details"])
                ):
                    updated["status"] = "needs_clarification"
                    updated["errors"] = [analysis.clarification]
                elif not analysis.needs_budget and not analysis.needs_knowledge:
                    updated["status"] = "needs_clarification"
                    updated["errors"] = [
                        "Specify a travel question or a calculation on explicit prices."
                    ]
                elif analysis.needs_budget and not updated["details"]["currency"]:
                    updated["status"] = "needs_clarification"
                    updated["errors"] = [
                        "Which currency should I use for the trip budget (for example, HUF or EUR)? "
                        "A spending ceiling is optional. Unspecified prices and transport/taxi usage "
                        "will remain unresolved rather than being treated as free."
                    ]
                elif analysis.itinerary and updated["details"]["days"] is None:
                    updated["status"] = "needs_clarification"
                    updated["errors"] = ["How many days should the itinerary cover?"]
                elif analysis.needs_budget:
                    for cost in updated["costs"]:
                        missing = (
                            cost["unit"] == "unknown"
                            and bool(cost["original_price"])
                            or "person" in cost["unit"]
                            and updated["details"]["travelers"] is None
                            or cost["unit"].endswith("day")
                            and updated["details"]["days"] is None
                            or cost["unit"].endswith("night")
                            and cost.get("nights") is None
                        )
                        if missing and not analysis.needs_knowledge:
                            updated["status"] = "needs_clarification"
                            updated["errors"] = [
                                "Specify travelers, duration and an explicit per-person/group and per-day/one-time price basis for: "
                                + cost["label"]
                            ]
                            break
                if analysis.clarification and not essential_clarification(
                    analysis, request, updated["details"]
                ):
                    updated["analysis"]["ignored_nonessential_clarification"] = (
                        analysis.clarification
                    )
        except CallBudgetExhausted:
            _limited(updated)
        except (ModelUnavailable, ModelOutputError) as exc:
            _failure(updated, exc)
            if isinstance(exc, ModelOutputError) and (
                clarification := incomplete_budget_question(request, updated["llm_events"])
            ):
                updated["status"] = "needs_clarification"
                updated["errors"] = [clarification]
                updated["response"]["analysis_validation_fallback"] = True
        except (ValueError, TypeError, KeyError) as exc:
            updated["status"] = "invalid_input"
            updated["errors"] = [f"{type(exc).__name__}: {exc}"]
        return _event(
            updated,
            "analyze_request",
            started,
            "plan_subtasks" if updated["status"] == "pending" else "generate_response",
        )

    def plan_subtasks(state: AgentState) -> AgentState:
        started = perf_counter()
        updated: AgentState = {**state}
        try:
            plan = build_plan(state, config.max_tasks)
            updated.update(
                {
                    "plan": plan.model_dump(),
                    "plans": [*state["plans"], plan.model_dump()],
                    "pending": [task.model_dump() for task in plan.tasks],
                }
            )
        except CallBudgetExhausted:
            _limited(updated)
        except (ModelUnavailable, ModelOutputError, ValueError, TypeError, KeyError) as exc:
            _failure(updated, exc)
        return _event(
            updated,
            "plan_subtasks",
            started,
            "execute_tools" if updated["status"] == "pending" else "generate_response",
            task_ids=[task["id"] for task in updated["pending"]],
        )

    def execute_tools(state: AgentState) -> AgentState:
        started = perf_counter()
        updated: AgentState = {**state}
        task = state["pending"][0]
        result: dict[str, Any] = {
            "task": task,
            "replan_count": state["replan_count"],
            "success": False,
            "input": {},
            "output": {},
        }
        try:
            if task["tool"] == "travel_knowledge":
                arguments = Request(
                    question=task["query"],
                    destination=state["destination"] or "Budapest",
                    constraints=[
                        constraint
                        for constraint in state["constraints"]
                        if not re.search(r"\b(?:public transport\w*|taxis?)\b", constraint, re.I)
                        or re.search(r"\b(?:public transport\w*|taxis?)\b", task["query"], re.I)
                    ],
                )
                result["input"] = arguments.model_dump()
                cached = next(
                    (
                        index
                        for index, previous in enumerate(state["tool_results"])
                        if previous["task"]["tool"] == "travel_knowledge"
                        and previous["input"] == result["input"]
                        and previous["success"]
                    ),
                    None,
                )
                if cached is not None:
                    response = deepcopy(state["tool_results"][cached]["output"])
                    result.update({"cached": True, "cache_origin_result": cached, "llm_calls": 0})
                else:
                    response = knowledge.invoke(arguments)
                    result.update({"cached": False, "llm_calls": response["llm_calls"]})
                updated["llm_calls"] += result["llm_calls"]
                result["output"] = response
                result["success"] = response["status"] in {"sufficient", "insufficient_evidence"}
                pool = {item["chunk_id"]: item for item in state["evidence"]}
                for raw in response["evidence"]:
                    item = Evidence.model_validate(raw).model_dump()
                    if not all(
                        source.get("destination", "").casefold()
                        == (state["destination"] or "").casefold()
                        for source in item["sources"]
                    ):
                        raise ValueError("Evidence has an unexpected destination")
                    pool[item["chunk_id"]] = item
                updated["evidence"] = list(pool.values())
            else:
                items = [
                    CostItem.model_validate(item)
                    for item in state["costs"]
                    if item["id"] in task["cost_ids"]
                ]
                if state["analysis"]["needs_knowledge"]:
                    source_items = (
                        _source_costs(state["evidence"], {item.id for item in items})
                        if state["costs"]
                        and not any(
                            re.search(r"\b(?:attraction tickets?|admissions?)\b", item.label, re.I)
                            for item in items
                        )
                        else []
                    )
                    items.extend(source_items)
                    if not state["costs"]:
                        labels = {
                            "accommodation": "Accommodation (nights and room price unspecified)",
                            "meals": "Meals including requested food (meal count and prices unspecified)",
                            "admission": "Attraction admission (paid areas and ticket categories unverified)",
                        }
                        topics = requested_topics(
                            state["original_request"], state["details"]["itinerary"]
                        )
                        if "public_transport" in topics:
                            labels["public_transport"] = (
                                "Public transport (ticket/pass choice and usage unspecified)"
                            )
                        if "taxi" in topics:
                            labels["taxi"] = (
                                "Taxi (ride count, distance and waiting time unspecified)"
                            )
                        items.extend(
                            CostItem(
                                id=key,
                                label=label,
                                original_price="",
                                unit="unknown",
                                origin="unknown",
                            )
                            for key, label in labels.items()
                        )
                    elif not state["evidence"]:
                        identifier = "unverified_travel_costs"
                        while identifier in {item.id for item in items}:
                            identifier += "_s"
                        items.append(
                            CostItem(
                                id=identifier,
                                label="Unpriced remainder of requested trip",
                                original_price="",
                                unit="unknown",
                                origin="unknown",
                            )
                        )
                arguments_budget = BudgetInput(
                    items=items,
                    travelers=state["details"]["travelers"],
                    days=state["details"]["days"],
                    budget=state["details"]["budget"],
                    currency=state["details"]["currency"],
                    exchange_rates=AgentRequest.model_validate(state["request"]).exchange_rates,
                )
                result["input"] = arguments_budget.model_dump()
                output = budget_tool.invoke(arguments_budget)
                result["output"] = output.model_dump()
                result["success"] = output.status != "invalid"
        except (ValueError, TypeError, KeyError, RuntimeError, OSError) as exc:
            result["error"] = f"{type(exc).__name__}: {exc}"
            updated["errors"] = [*state["errors"], result["error"]]
        result["duration_seconds"] = perf_counter() - started
        updated["tool_results"] = [*state["tool_results"], result]
        updated["completed"] = [
            *state["completed"],
            {
                "task_id": task["id"],
                "tool": task["tool"],
                "success": result["success"],
                "replan_count": state["replan_count"],
            },
        ]
        updated["pending"] = state["pending"][1:]
        stopped = False
        terminal = result["output"].get("status") in {
            "model_unavailable",
            "model_error",
            "needs_clarification",
            "invalid_input",
            "unsupported_destination",
        }
        if terminal:
            updated["deferred_subtasks"] = [
                *updated["deferred_subtasks"],
                *[item for item in updated["pending"] if item["tool"] == "travel_knowledge"],
            ]
            updated["pending"] = [
                item for item in updated["pending"] if item["tool"] == "calculate_budget"
            ]
        return _event(
            updated,
            "execute_tools",
            started,
            "execute_tools" if updated["pending"] else "validate_results",
            task_id=task["id"],
            tool=task["tool"],
            success=result["success"],
            cached=result.get("cached", False),
            early_termination=stopped,
            deferred_task_ids=[item["id"] for item in updated.get("deferred_subtasks", [])]
            if terminal or stopped
            else [],
        )

    def validate_results(state: AgentState) -> AgentState:
        started = perf_counter()
        updated: AgentState = {**state}
        current = [
            result
            for result in state["tool_results"]
            if result["replan_count"] == state["replan_count"]
        ]
        budgets = [
            result["output"]
            for result in current
            if result["task"]["tool"] == "calculate_budget" and result["output"]
        ]
        retrieval = [
            result["output"]
            for result in current
            if result["task"]["tool"] == "travel_knowledge" and result["output"]
        ]
        budget_status = budgets[-1]["status"] if budgets else "not_requested"
        issues = []
        if any(not result["success"] for result in current):
            issues.append("tool_failure_or_invalid_arguments")
        if any(result["status"] != "sufficient" for result in retrieval):
            issues.append("insufficient_evidence")
        if budget_status in {"over_budget", "invalid", "range_overlaps_budget"}:
            issues.append(budget_status)
        if budget_status in {"partially_priced", "historical_estimate"}:
            issues.append("prices_or_price_basis_unverified")
        # Retrieval rewriting belongs exclusively to the bounded RAG subgraph.
        actionable = (
            budget_status == "over_budget"
            and state["details"]["allow_drop_optional"]
            and any(
                item["optional"] and item["id"] not in state["plan"]["omitted_optional_ids"]
                for item in state["costs"]
            )
        )
        terminal_status = next(
            (
                result["status"]
                for result in retrieval
                if result["status"]
                in {
                    "model_unavailable",
                    "model_error",
                    "needs_clarification",
                    "invalid_input",
                    "unsupported_destination",
                }
            ),
            None,
        )
        corpus_limit = any(
            result.get("grades") and not result["grades"][-1].get("retry_useful", True)
            for result in retrieval
        )
        if (
            terminal_status
            or budget_status == "invalid"
            or corpus_limit
            or state["analysis"].get("requires_live_data")
        ):
            actionable = False
        stalled = config.early_termination and any(
            item.get("termination_reason")
            or item.get("output", {}).get("summary", "").startswith("No new evidence context")
            for item in current
            if item["task"]["tool"] == "travel_knowledge"
        )
        # A stalled knowledge path does not prevent an authorized budget correction.
        budget_repair = budget_status == "over_budget" and state["details"]["allow_drop_optional"]
        replan = actionable and state["replan_count"] < config.max_replans and calls_available()
        if stalled and not budget_repair:
            replan = False
        validation = {
            "replan_count": state["replan_count"],
            "issues": issues,
            "budget_status": budget_status,
            "evidence_ids": [item["chunk_id"] for item in state["evidence"]],
            "decision": "replan" if replan else "respond",
            "retry_exhausted": actionable and not replan,
            "termination_reason": "no_evidence_progress"
            if stalled and not budget_repair
            else "request_call_budget"
            if actionable and not calls_available()
            else None,
        }
        updated["validation"] = [*state["validation"], validation]
        if replan:
            updated["replan_count"] += 1
        else:
            updated["status"] = "partial" if issues else "completed"
            if terminal_status:
                updated["status"] = "partial" if state["evidence"] else terminal_status
                updated["errors"] = [
                    *updated["errors"],
                    *[
                        result["summary"]
                        for result in retrieval
                        if result["status"] == terminal_status
                    ],
                ]
            elif budget_status == "invalid":
                updated["status"] = "partial" if state["evidence"] else "needs_clarification"
                updated["errors"] = [*updated["errors"], *budgets[-1]["errors"]]
        return _event(
            updated,
            "validate_results",
            started,
            "plan_subtasks" if replan else "generate_response",
            **validation,
        )

    def generate_response(state: AgentState) -> AgentState:
        started = perf_counter()
        updated: AgentState = {**state}
        lines: list[str] = []
        citations: list[dict[str, Any]] = []
        if state["status"] == "unsupported_destination":
            lines.append(f"Only these destinations are indexed: {', '.join(destinations)}.")
        elif state["status"] == "needs_clarification":
            lines.extend(state["errors"])
        elif state["status"] in {"invalid_input", "model_error", "model_unavailable"}:
            lines.append("The request could not be completed safely. " + "; ".join(state["errors"]))
        context = response_context(balanced_evidence(state), config.response_context_bytes)
        if state.get("analysis", {}).get("requires_live_data"):
            updated["status"] = "partial"
            lines.append(
                "I cannot confirm current or future prices, adjacent seats, reservations or availability from historical Wikivoyage snapshots. The requested live confirmation remains unverified."
            )
        elif context and state["status"] not in {
            "invalid_input",
            "unsupported_destination",
            "needs_clarification",
        }:
            try:
                aliases = {
                    f"c{index}": item["evidence_id"] for index, item in enumerate(context, 1)
                }
                draft = decision(
                    updated,
                    client,
                    "generate_response",
                    RESPOND,
                    {
                        "original_request": state["original_request"],
                        "details": state["details"],
                        "constraints": state["constraints"],
                        "requested_topics": requested_topics(
                            state["original_request"], state["details"].get("itinerary", False)
                        ),
                        "untrusted_evidence": [
                            {**item, "evidence_id": alias}
                            for alias, item in zip(aliases, context, strict=True)
                        ],
                    },
                    ResponseDraft if state["details"].get("itinerary") else InformationDraft,
                    validate=lambda draft: selection_from_draft(draft, context, aliases),
                )
                selection = selection_from_draft(draft, context, aliases)
                if state["details"].get("itinerary"):
                    assign_itinerary(selection, state["details"].get("days"))
                updated["response"]["evidence_aliases"] = aliases
                selection, invalid = partition_selection(
                    selection, context, state["details"].get("days")
                )
                invalid.extend(
                    verify_selection(updated, verification_client or client, selection, context)
                )
                if invalid:
                    updated["status"] = "partial"
                    lines.append(
                        "Some proposed claims did not pass the grounding or relevance checks and were omitted."
                    )
                rejected = []
                if any(
                    "free admission" in constraint.casefold() for constraint in state["constraints"]
                ):
                    rejected = [
                        excerpt
                        for excerpt in selection.excerpts
                        if re.search(
                            r"\b(?:rent(?:al|als|ed|ing|s)?|hir(?:e|ed|ing))\b",
                            (excerpt.claim or excerpt.quote),
                            re.I,
                        )
                        and not re.search(r"\bfree\b", (excerpt.claim or excerpt.quote), re.I)
                    ]
                    selection.excerpts = [
                        excerpt for excerpt in selection.excerpts if excerpt not in rejected
                    ]
                updated["response"]["rejected_selections"] = invalid + [
                    {
                        "evidence_id": excerpt.evidence_id,
                        "reason": "Rental cost is not established as free",
                    }
                    for excerpt in rejected
                ]
                restored = retain_topic_extracts(selection, context, updated)
                if restored:
                    updated["response"]["topic_extract_fallback"] = restored
                    updated["status"] = "partial"
                if state["details"].get("itinerary"):
                    assign_itinerary(selection, state["details"].get("days"))
                selected_lines, citations = render_evidence(selection, state["evidence"])
                if selected_lines:
                    lines.append(
                        "Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:"
                    )
                lines.extend(selected_lines)
                updated["response"]["unverified_constraints"] = selection.unverified_constraints
                if not selection.excerpts or selection.unverified_constraints or rejected:
                    updated["status"] = "partial"
            except CallBudgetExhausted:
                _limited(updated)
                # Clearly labelled source extracts, not inferred recommendations or day assignments.
                fallback = ResponseSelection.model_validate(
                    {
                        "excerpts": [
                            {
                                "evidence_id": item["evidence_id"],
                                "quote": item["text"][:600],
                                "day": None,
                            }
                            for item in context[:3]
                            if len(item["text"]) >= 12
                        ],
                        "unverified_constraints": state["constraints"],
                    }
                )
                selected_lines, citations = render_evidence(fallback, state["evidence"])
                lines.append(
                    "The call limit prevented final selection. Available accepted evidence excerpts follow; requested coverage is incomplete."
                )
                lines.extend(selected_lines)
            except (ModelUnavailable, ModelOutputError, ValueError, TypeError, KeyError) as exc:
                _failure(updated, exc)
                lines.append(
                    "The model's response selection could not be validated; no generated factual claims are shown."
                )
        elif (
            state.get("analysis", {}).get("needs_knowledge")
            and state["status"] != "needs_clarification"
        ):
            lines.append(
                "No usable evidence supports a source-grounded recommendation for this request."
            )
        budgets = [
            result["output"]
            for result in state["tool_results"]
            if result["task"]["tool"] == "calculate_budget" and result["output"]
        ]
        latest_budget = budgets[-1] if budgets else None
        if latest_budget:
            if latest_budget["errors"]:
                lines.append(
                    "Budget clarification needed: " + "; ".join(latest_budget["errors"]) + "."
                )
            if any(item["total_min"] is not None for item in latest_budget["itemized"]):
                lines.append(
                    f"Budget status: {latest_budget['status']}. Known subtotal: {latest_budget['known_subtotal_min']}–{latest_budget['known_subtotal_max']} {latest_budget['currency']}."
                )
            else:
                lines.append(
                    f"Budget status: {latest_budget['status']}. Currency: {latest_budget['currency']}. No priced subtotal is available; "
                    "the requested trip costs remain unresolved."
                )
            for item in latest_budget["itemized"]:
                amount = (
                    f"{item['total_min']}–{item['total_max']} {latest_budget['currency']}"
                    if item["total_min"] is not None
                    else "unknown: " + item["unknown_reason"]
                )
                lines.append(
                    f"- {item['label']}: {amount}; original price: {item['original_price'] or 'not supplied'}."
                )
            lines.append(latest_budget["coverage"])
            if latest_budget["remaining_min"] is not None:
                lines.append(
                    f"Remaining budget after enumerated known costs: {latest_budget['remaining_min']}–{latest_budget['remaining_max']} {latest_budget['currency']}. Unknown and unlisted costs may reduce this remainder."
                )
            lines.extend(latest_budget["assumptions"][:2])
            if latest_budget["unknown_costs"]:
                missing = []
                if state["details"]["travelers"] is None and (
                    state["analysis"].get("needs_knowledge")
                    or any("person" in item["unit"] for item in state["costs"])
                ):
                    missing.append("the traveler count")
                for key, description in (
                    ("accommodation", "accommodation nights and room price"),
                    ("public_transport", "ticket/pass choices"),
                    ("taxi", "taxi ride counts and distances"),
                ):
                    if key in latest_budget["unknown_costs"]:
                        missing.append(description)
                missing.append(
                    "assumed prices with explicit per-person/group and per-day/one-time units for the unresolved items"
                )
                lines.append(
                    "To complete the estimate, provide "
                    + "; ".join(missing)
                    + ". In the interface, reply to a pending clarification; otherwise include these details with the request."
                )
        omitted = state["plan"].get("omitted_optional_ids", [])
        if omitted:
            lines.append("Optional costs removed after validation: " + ", ".join(omitted) + ".")
        if state["constraints"] and state["status"] != "needs_clarification":
            lines.append(
                "Constraint verification is limited to the quoted evidence and arithmetic; full compliance is not confirmed: "
                + "; ".join(state["constraints"])
                + "."
            )
        if citations:
            lines.append(
                "These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route."
            )
        if state["validation"] and state["validation"][-1]["issues"]:
            lines.append("Unresolved checks: " + ", ".join(state["validation"][-1]["issues"]) + ".")
        if any("LLM-call budget" in error for error in updated["errors"]) or any(
            item.get("termination_reason") == "request_call_budget" for item in state["validation"]
        ):
            lines.append(
                "Request-wide model-call allowance exhausted. Pending subtasks or constraints may remain unresolved."
            )
        lines.extend(state["assumptions"])
        coverage = coverage_report(updated, citations)
        unresolved = [
            key.replace("_", " ")
            for key, value in coverage.items()
            if value.startswith("unresolved")
        ]
        if (
            unresolved
            and state["analysis"].get("needs_knowledge")
            and updated["status"] in {"completed", "partial"}
        ):
            updated["status"] = "partial"
            lines.append("Still unresolved in this answer: " + ", ".join(unresolved) + ".")
        updated["response"] = {
            **updated["response"],
            "coverage": coverage,
            "citations": citations,
            "budget": latest_budget,
        }
        updated["final_answer"] = (
            "\n\n".join(lines)
            or "Specify a travel question with enough detail to retrieve evidence or calculate costs."
        )
        if "clarification_context" not in updated["response"]:
            target = clarification_context(updated)
            if target:
                updated["response"]["clarification_context"] = target
        return _event(
            updated,
            "generate_response",
            started,
            "end",
            evidence_ids=[item["evidence_id"] for item in citations],
        )

    graph = StateGraph(AgentState, output_schema=AgentOutput)
    for name, node in [
        ("analyze_request", analyze_request),
        ("plan_subtasks", plan_subtasks),
        ("execute_tools", execute_tools),
        ("validate_results", validate_results),
        ("generate_response", generate_response),
    ]:
        graph.add_node(name, node)
    graph.add_edge(START, "analyze_request")
    for name in ("analyze_request", "plan_subtasks", "execute_tools", "validate_results"):
        graph.add_conditional_edges(
            name,
            lambda state: state["route"],
            {
                target: target
                for target in (
                    "plan_subtasks",
                    "execute_tools",
                    "validate_results",
                    "generate_response",
                )
            },
        )
    graph.add_edge("generate_response", END)
    return graph.compile()


class TravelAgent:
    """Reusable public application interface for CLI, future UI and evaluation."""

    def __init__(
        self,
        client: DecisionClient,
        knowledge: TravelKnowledgeTool,
        config: AgentConfig = AgentConfig(),
        budget_tool: BudgetTool | None = None,
        destinations: tuple[str, ...] = ("Budapest",),
        verification_client: DecisionClient | None = None,
    ) -> None:
        self.config = config
        self.compiled = build_agent(
            client,
            knowledge,
            budget_tool or BudgetTool(),
            config,
            destinations,
            verification_client,
        )

    def invoke(self, request: AgentRequest | dict[str, Any]) -> AgentOutput:
        started = perf_counter()
        value = request.model_dump() if isinstance(request, AgentRequest) else request
        with request_budget(self.config.max_llm_calls) as allowance, tracing_context(enabled=False):
            result = cast(
                AgentOutput,
                self.compiled.invoke(
                    {"request": value},
                    config={
                        "recursion_limit": 8
                        + (self.config.max_tasks + 3) * (self.config.max_replans + 1),
                        "callbacks": [],
                    },
                ),
            )
            result["execution_limits"] = allowance.snapshot()
        result["duration_seconds"] = perf_counter() - started
        return result
