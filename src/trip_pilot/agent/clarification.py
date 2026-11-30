"""Safe input questions after bounded analyzer repair, without accepting invalid facts."""

import re
from typing import Any

from pydantic import ValidationError

from trip_pilot.agent.price_basis import explicit_count, price_basis
from trip_pilot.agent.schemas import AgentRequest, AgentState, Analysis


def incomplete_budget_question(request: AgentRequest, events: list[dict[str, Any]]) -> str | None:
    """Ask only about a provably missing input in an actual quoted price statement.

    A rejected model decision never reaches planning or arithmetic. Its cost text is
    useful here only when independently matched to the original user input.
    """
    if not events or events[-1].get("validation_stage") != "semantic":
        return None
    try:
        candidate = Analysis.model_validate(events[-1].get("rejected_decision"))
    except ValidationError:
        return None
    if not candidate.needs_budget or request.costs:
        return None
    # A malformed extraction may omit the price from its quote. Ask about units
    # using only literal monetary input; never calculate from a rejected extraction.
    if re.search(
        r"\b\d+(?:\.\d+)?\s*(?:EUR|USD|GBP|HUF)\b|[€$£]\s*\d", request.question, re.I
    ) and (
        not re.search(r"\bper (?:person|group)\b", request.question, re.I)
        or not re.search(r"\b(?:per day|per night|once|one[ -]time)\b", request.question, re.I)
    ):
        return (
            "For the prices in your request, is each amount per person or per group, "
            "and per day, per night or one-time? Unclear costs remain unresolved; no total has been assumed."
        )
    quotes = []
    for item in candidate.costs:
        match = re.search(re.escape(item.statement), request.question, re.I)
        if match is None or not item.price or item.price not in match.group():
            return None
        quotes.append(match.group())
    if not quotes:
        return None
    for quote in quotes:
        if price_basis(quote) == "unknown":
            return (
                f"For '{quote}', is the price per person or per group, and per day, per night or one-time? "
                "I will keep the cost unresolved until its price basis is clear."
            )
        if price_basis(quote).endswith("night") and explicit_count(quote, "nights?") is None:
            return f"How many accommodation nights should '{quote}' cover? Sightseeing days do not establish the number of nights."
    if (
        request.travelers is None
        and any(re.search(r"\bper person\b", quote, re.I) for quote in quotes)
        and not re.search(
            r"\b(?:\d+|one|two|three|four|five|six|seven)\s+(?:travelers|travellers|people|persons|adults|children)\b",
            request.question,
            re.I,
        )
    ):
        return "How many travelers should the per-person costs cover? No party size or total has been assumed."
    return None


def clarification_context(state: AgentState) -> dict[str, Any] | None:
    """A small explicit continuation target, never model reasoning or conversation memory."""
    for cost in state.get("costs", []):
        if not cost["original_price"]:
            continue
        field = (
            "price_basis"
            if cost["unit"] == "unknown"
            else "nights"
            if cost["unit"].endswith("night") and cost.get("nights") is None
            else None
        )
        if field:
            question = (
                f"For '{cost['label']}', is this per person or per group, and per day, per night or one-time?"
                if field == "price_basis"
                else f"How many accommodation nights should '{cost['label']}' cover?"
            )
            return {"field": field, "cost_statement": cost["label"], "question": question}
    if state["status"] != "needs_clarification":
        return None
    question = state["final_answer"]
    # Semantic-repair fallback already quotes the independently anchored price statement.
    quote = re.search(r"^For '(.*)', is the price", question)
    nightly = re.search(r"^How many accommodation nights should '(.*)' cover", question)
    field = state.get("analysis", {}).get("clarification_field")
    if question.startswith("How many days"):
        field = "duration"
    if question.startswith("How many travelers"):
        field = "travelers"
    return {
        "field": "price_basis" if quote else "nights" if nightly else field,
        "cost_statement": quote[1] if quote else nightly[1] if nightly else None,
        "question": question[:1000],
    }
