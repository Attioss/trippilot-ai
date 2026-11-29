"""User-fact anchoring, plan policy and conservative source-price collection."""

import re
from typing import Any

from trip_pilot.agent.budget import CostItem, money
from trip_pilot.agent.config import AgentConfig
from trip_pilot.agent.schemas import AgentRequest, AgentState, Analysis, Plan
from trip_pilot.agentic_rag.llm import ModelOutputError


class NoProgress(ValueError):
    """A valid plan repeats work without a changed query or cost selection."""


def essential_clarification(analysis: Analysis, request: AgentRequest) -> bool:
    """Only pause for a declared missing input that is actually required by the request."""
    field = analysis.clarification_field
    if field == "referent":
        return bool(re.search(r"\b(it|this|that|these|those)\b", request.question, re.I))
    if field == "duration":
        return analysis.itinerary and request.days is None and analysis.days is None
    if field == "currency":
        return analysis.needs_budget and request.currency is None and analysis.currency is None
    if field in {"travelers", "price_basis"}:
        costs = list(request.costs) or analysis.costs
        return analysis.needs_budget and any(
            item.unit == "unknown"
            if field == "price_basis"
            else "person" in item.unit and request.travelers is None and analysis.travelers is None
            for item in costs
        )
    return False


def _number_present(value: int | str, question: str) -> bool:
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}
    return bool(re.search(rf"(?<!\d){re.escape(str(value))}(?!\d)", question)) or (
        isinstance(value, int)
        and bool(re.search(rf"\b{words.get(value, '__absent__')}\b", question, re.I))
    )


def _analysis_details(state: AgentState, request: AgentRequest, analysis: Analysis) -> None:
    """Only accept extracted user facts grounded in their original request."""
    question = request.question
    details: dict[str, Any] = {}
    for key in ("days", "travelers", "budget", "currency", "dates"):
        supplied = getattr(request, key)
        extracted = getattr(analysis, key)
        if supplied is None and extracted is not None:
            if key in {"days", "travelers", "budget"} and not _number_present(extracted, question):
                raise ModelOutputError(f"Unanchored extracted {key}")
            if key == "dates" and extracted.casefold() not in question.casefold():
                raise ModelOutputError("Unanchored extracted dates")
            if key == "currency" and extracted not in question.upper():
                symbols = {"EUR": "€", "USD": "$", "GBP": "£", "HUF": "Ft"}
                if symbols.get(extracted, "__absent__") not in question:
                    raise ModelOutputError("Unanchored extracted currency")
        details[key] = supplied if supplied is not None else extracted
    if details["budget"] is not None:
        money(details["budget"])
    preferences = [item for item in analysis.preferences if item.casefold() in question.casefold()]
    constraints = list(
        dict.fromkeys(
            [
                *request.constraints,
                *[item for item in analysis.constraints if item.casefold() in question.casefold()],
            ]
        )
    )
    if len(constraints) > 5 or any(not item.strip() or len(item) > 120 for item in constraints):
        raise ValueError("At most five constraints of 1..120 characters are supported")
    details["preferences"] = preferences
    details["itinerary"] = analysis.itinerary
    costs = list(request.costs)
    if not costs:
        for item in analysis.costs:
            if item.statement not in question or (item.price and item.price not in item.statement):
                raise ModelOutputError("Extracted price is not a verbatim user statement")
            numeric_pattern = r"\d+(?:\.\d+)?(?:\s*[-–]\s*\d+(?:\.\d+)?)?"
            price_numbers = re.findall(numeric_pattern, item.price)
            statement_numbers = re.findall(numeric_pattern, item.statement)

            def normalize(text: str) -> str:
                return re.sub(r"\s+", "", text).replace("–", "-")

            if price_numbers and (
                len(price_numbers) != 1
                or normalize(price_numbers[0])
                not in {normalize(value) for value in statement_numbers}
            ):
                raise ModelOutputError(
                    "Extracted amount is not a complete numeric price/range in the user statement"
                )
            if (
                item.currency not in item.statement.upper()
                and {
                    "EUR": "€",
                    "USD": "$",
                    "GBP": "£",
                    "HUF": "Ft",
                }.get(item.currency, "__absent__")
                not in item.statement
            ):
                raise ModelOutputError("Extracted cost currency is not in the user statement")
            # The unit must be explicit in the quoted user statement; otherwise reject the guess.
            statement = item.statement.casefold()
            if item.unit != "unknown":
                people = "per person" if "person" in item.unit else "per group"
                periodic = "per day" if item.unit.endswith("day") else "once"
                if people not in statement or periodic not in statement:
                    raise ModelOutputError("Price unit is not explicit in the user statement")
            if item.optional and "optional" not in statement:
                raise ModelOutputError("Optional cost was not marked optional by the user")
            costs.append(
                CostItem(
                    id=item.id,
                    label=item.statement,
                    original_price=item.price,
                    currency=item.currency,
                    unit=item.unit,
                    optional=item.optional,
                    source_refs=["user_request"],
                )
            )
    if len({item.id for item in costs}) != len(costs):
        raise ValueError("Cost IDs must be unique")
    details["allow_drop_optional"] = request.allow_drop_optional
    state.update(
        {
            "details": details,
            "constraints": constraints,
            "costs": [item.model_dump() for item in costs],
        }
    )


def _validate_plan(state: AgentState, plan: Plan, config: AgentConfig) -> None:
    if len(plan.tasks) > config.max_tasks:
        raise ValueError("Plan exceeds task limit")
    seen: set[str] = set()
    costs = {item["id"]: item for item in state["costs"]}
    omitted = set(plan.omitted_optional_ids)
    if omitted and (
        not state["replan_count"]
        or not state["details"]["allow_drop_optional"]
        or not any(v["budget_status"] == "over_budget" for v in state["validation"])
        or not omitted <= set(costs)
        or any(not costs[key]["optional"] for key in omitted)
    ):
        raise ValueError(
            "Only authorized optional costs may be omitted after an over-budget result"
        )
    budgets = 0
    retrievals = 0
    knowledge_ids: set[str] = set()
    for task in plan.tasks:
        if task.id in seen or not set(task.depends_on) <= seen:
            raise ValueError("Task IDs must be unique and dependencies must precede tasks")
        seen.add(task.id)
        if task.tool == "travel_knowledge":
            retrievals += 1
            knowledge_ids.add(task.id)
            if not task.query.strip() or task.cost_ids:
                raise ValueError("Knowledge tool requires a question and no cost IDs")
        else:
            budgets += 1
            if state["analysis"]["needs_knowledge"] and (
                not knowledge_ids or not knowledge_ids <= set(task.depends_on)
            ):
                raise ValueError(
                    "Budget must depend on preceding knowledge tasks when both tools are needed"
                )
            if task.query or len(task.cost_ids) != len(set(task.cost_ids)):
                raise ValueError("Budget task cannot contain a query or duplicate cost IDs")
            if set(task.cost_ids) != set(costs) - omitted:
                raise ValueError("Budget task must include every non-omitted supplied cost ID")
    if plan.tasks[-1].tool != "calculate_budget" and state["analysis"]["needs_budget"]:
        raise ValueError("Budget task must follow knowledge tasks")
    if budgets > 1 or bool(budgets) != state["analysis"]["needs_budget"]:
        raise ValueError("Budget tool selection conflicts with analyzed request")
    if bool(retrievals) != state["analysis"]["needs_knowledge"]:
        raise ValueError("Knowledge tool selection conflicts with analyzed request")
    signature = [
        (task.tool, task.query.strip().casefold(), sorted(task.cost_ids)) for task in plan.tasks
    ]
    for previous in state["plans"]:
        old = [
            (task["tool"], task["query"].strip().casefold(), sorted(task["cost_ids"]))
            for task in previous["tasks"]
        ]
        if signature == old:
            raise NoProgress(
                "Replan repeats previous tool inputs; stopped without executing them again"
            )


def _source_costs(
    evidence: list[dict[str, Any]], existing_ids: set[str] | None = None
) -> list[CostItem]:
    """Record unresolved listing prices rather than guess a per-person admission unit."""
    result: list[CostItem] = []
    seen: set[str] = set()
    used = set(existing_ids or ())
    for chunk in evidence:
        for source in chunk["sources"]:
            listing = source.get("listing")
            if not listing:
                continue
            name = listing.get("fields", {}).get("name")
            if not name or name.casefold() in seen:
                continue
            seen.add(name.casefold())
            identifier = f"source_{len(result) + 1}"
            while identifier in used:
                identifier += "_s"
            used.add(identifier)
            result.append(
                CostItem(
                    id=identifier,
                    label=name,
                    original_price=listing.get("price") or "",
                    currency=None,
                    unit="unknown",
                    origin="unknown",
                    source_refs=[chunk["chunk_id"]],
                    assumptions=[
                        "Historical listing; currency, category and price basis require verification."
                    ],
                )
            )
            if len(result) == 8:
                return result
    return result
