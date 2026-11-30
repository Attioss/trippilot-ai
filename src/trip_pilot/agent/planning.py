"""User-fact anchoring, plan policy and conservative source-price collection."""

import re
from typing import Any

from trip_pilot.agent.budget import CostItem, money, normalize_grouping
from trip_pilot.agent.price_basis import clarified_basis, effective_question
from trip_pilot.agent.schemas import AgentRequest, AgentState, Analysis
from trip_pilot.agentic_rag.llm import ModelOutputError


def requires_combined_intent(question: str) -> bool:
    """Constrain explicit positive recommendations plus an explicit cost-estimation request."""
    return bool(
        re.search(r"\b(?:suggest|recommend|(?:want|like) to (?:see|visit|taste))\b", question, re.I)
        and re.search(
            r"\b(?:calculate|estimate|total)\b[^.!?]{0,60}\b(?:costs?|budget|price|fare|expenses)\b",
            question,
            re.I,
        )
        and not re.search(
            r"\b(?:not|don't)\s+(?:suggest|recommend|calculate|estimate|total)\b", question, re.I
        )
        and not re.search(
            r"\b(?:calculate only|only calculate|no (?:sightseeing|research|recommendations))\b",
            question,
            re.I,
        )
    )


def _weekend_duration(analysis: Analysis, request: AgentRequest) -> bool:
    """A plain weekend may use two sightseeing days, explicitly disclosed as an assumption."""
    return (
        analysis.itinerary
        and request.days is None
        and bool(re.search(r"\bweekend\b", request.question, re.I))
        and not re.search(
            r"\b(?:long|extended)\s+weekend\b|\b(?:\d+|one|two|three|four|five|six|seven)[ -]days?\b",
            request.question,
            re.I,
        )
    )


def essential_clarification(
    analysis: Analysis, request: AgentRequest, details: dict[str, Any] | None = None
) -> bool:
    """Only pause for a declared missing input that is actually required by the request."""
    field = analysis.clarification_field
    effective = details or {
        key: getattr(request, key) if getattr(request, key) is not None else getattr(analysis, key)
        for key in ("days", "travelers", "currency")
    }
    if field == "referent":
        return bool(re.search(r"\b(it|this|that|these|those)\b", request.question, re.I))
    if field == "duration":
        return (
            analysis.itinerary
            and effective["days"] is None
            and not _weekend_duration(analysis, request)
        )
    if field == "currency":
        return analysis.needs_budget and effective["currency"] is None
    if field in {"travelers", "price_basis"}:
        costs = list(request.costs) or analysis.costs
        return analysis.needs_budget and any(
            item.unit == "unknown"
            if field == "price_basis"
            else "person" in item.unit and effective["travelers"] is None
            for item in costs
        )
    return False


def _number_present(value: int | str, question: str) -> bool:
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}
    return bool(re.search(rf"(?<!\d){re.escape(str(value))}(?!\d)", question)) or (
        isinstance(value, int)
        and bool(re.search(rf"\b{words.get(value, '__absent__')}\b", question, re.I))
    )


def stated_currencies(text: str) -> set[str]:
    """Normalize monetary names and symbols, with word boundaries for abbreviations."""
    aliases = {
        "HUF": r"\b(?:HUF|Ft|(?:Hungarian\s+)?forints?)\b",
        "EUR": r"\b(?:EUR|euros?)\b|€",
        "USD": r"\b(?:USD|US dollars?)\b|\$",
        "GBP": r"\b(?:GBP|pounds? sterling)\b|£",
    }
    return {code for code, pattern in aliases.items() if re.search(pattern, text, re.I)}


def anchored_count(value: int, unit: str, question: str) -> bool:
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}
    number = rf"(?:{value}|{words.get(value, '__absent__')})"
    return bool(re.search(rf"\b{number}[ -]+(?:{unit})\b", question, re.I))


def _analysis_details(state: AgentState, request: AgentRequest, analysis: Analysis) -> None:
    """Only accept extracted user facts grounded in their original request."""
    question = effective_question(request)
    from trip_pilot.agent.topics import requested_topics

    if (
        analysis.needs_knowledge
        and analysis.needs_budget
        and (
            re.search(r"\bweekend\b", question, re.I)
            or re.search(r"\bdays?\b", question, re.I)
            and len(requested_topics(question, False)) > 1
        )
    ):
        analysis.intent = "itinerary_budget"
    if (
        analysis.needs_budget
        and not analysis.needs_knowledge
        and re.search(
            r"\b(?:suggest|recommend|(?:want|like) to (?:see|visit|taste))\b", question, re.I
        )
        and not re.search(r"\b(?:not|don't)\s+(?:suggest|recommend)\b", question, re.I)
        and not re.search(
            r"\b(?:calculate only|only calculate|no (?:sightseeing|research|recommendations))\b",
            question,
            re.I,
        )
    ):
        raise ModelOutputError(
            "Explicit recommendations plus cost estimation require itinerary_budget or information_budget, not budget alone"
        )
    if (
        analysis.needs_knowledge
        and not analysis.needs_budget
        and re.search(
            r"\b(?:calculate|estimate|total)\b[^.!?]{0,60}\b(?:costs?|budget|price|fare|expenses)\b",
            question,
            re.I,
        )
        and not re.search(
            r"\b(?:not|don't|no need to)\s+(?:calculate|estimate|total)\b", question, re.I
        )
    ):
        raise ModelOutputError(
            "Explicit cost calculation/estimation request requires a combined budget intent"
        )
    if (
        analysis.destination
        and not request.destination
        and analysis.destination.casefold() not in question.casefold()
        and analysis.destination.casefold() != "budapest"
    ):
        raise ModelOutputError("Unanchored extracted destination")
    weekend = _weekend_duration(analysis, request)
    details: dict[str, Any] = {}
    currencies = stated_currencies(question)
    for key in ("days", "travelers", "budget", "currency", "dates"):
        supplied = getattr(request, key)
        extracted = getattr(analysis, key)
        if supplied is None and extracted is not None:
            if (
                key in {"days", "travelers", "budget"}
                and not _number_present(extracted, normalize_grouping(question))
                and not (key == "days" and extracted == 2 and weekend)
            ):
                extracted = None
            if (
                key == "travelers"
                and extracted is not None
                and not anchored_count(
                    extracted, r"travelers?|people|persons?|adults?|of us", question
                )
            ):
                extracted = None
            if (
                key == "days"
                and extracted is not None
                and not weekend
                and not anchored_count(extracted, r"days?", question)
            ):
                extracted = None
            if (
                key == "budget"
                and extracted is not None
                and not re.search(
                    rf"(?:\b(?:budget|ceiling|against|under|maximum)\b[^.!?]{{0,25}}\b{re.escape(extracted)}\b|\b{re.escape(extracted)}\b[^.!?]{{0,20}}\b(?:budget|ceiling|maximum)\b)",
                    normalize_grouping(question),
                    re.I,
                )
            ):
                extracted = None
            if key == "dates" and extracted.casefold() not in question.casefold():
                extracted = None
            if key == "currency":
                extracted = next(iter(currencies)) if len(currencies) == 1 else None
        details[key] = supplied if supplied is not None else extracted
    if weekend and details["days"] is None:
        details["days"] = 2
    # Recover omitted, unambiguous literal facts; never infer a price or price basis.
    if details["days"] is None:
        words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
        durations = {
            int(value) if value.isdecimal() else words[value]
            for value in re.findall(
                r"\b(\d+|one|two|three|four|five|six|seven)[ -]days?\b", question.casefold()
            )
        }
        if len(durations) == 1:
            duration = durations.pop()
            if 1 <= duration <= 3660:
                details["days"] = duration
    if details["currency"] is None:
        if len(currencies) == 1:
            details["currency"] = currencies.pop()
        elif (
            not currencies
            and analysis.needs_budget
            and (analysis.destination or "Budapest").casefold() == "budapest"
        ):
            details["currency"] = "HUF"
            state["assumptions"] = [
                *state["assumptions"],
                "Use Budapest's local currency, HUF (Hungarian forints), for the budget; no currency conversion is assumed.",
            ]
    if details["budget"] is not None:
        money(details["budget"])
    preferences = list(analysis.preferences)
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
            quoted = re.search(re.escape(item.statement), question, re.I)
            if quoted is None or (item.price and item.price not in quoted.group()):
                raise ModelOutputError("Extracted price is not a verbatim user statement")
            # Case-only differences are safe; retain the actual user substring as provenance.
            original_statement = quoted.group()
            numeric_pattern = r"\d+(?:\.\d+)?(?:\s*[-–]\s*\d+(?:\.\d+)?)?"
            price_numbers = re.findall(numeric_pattern, normalize_grouping(item.price))
            statement_numbers = re.findall(numeric_pattern, normalize_grouping(item.statement))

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
            if item.currency not in stated_currencies(item.statement):
                raise ModelOutputError("Extracted cost currency is not in the user statement")
            # The unit must be explicit in the quoted user statement; otherwise reject the guess.
            statement = item.statement.casefold()
            literal_unit, nights = clarified_basis(original_statement, request)
            if literal_unit != "unknown":
                item.unit = literal_unit
            elif item.unit != "unknown":
                raise ModelOutputError(
                    "Price unit is not explicit in the user statement; use unit=unknown"
                )
            if item.unit.endswith("night") and item.nights is not None and nights != item.nights:
                raise ModelOutputError(
                    "Accommodation nights must be explicitly stated, not inferred from days"
                )
            if item.optional and "optional" not in statement:
                raise ModelOutputError("Optional cost was not marked optional by the user")
            costs.append(
                CostItem(
                    id=item.id,
                    label=original_statement,
                    original_price=item.price,
                    currency=item.currency,
                    unit=item.unit,
                    nights=nights,
                    optional=item.optional,
                    source_refs=["user_request"],
                )
            )
    if len({item.id for item in costs}) != len(costs):
        raise ValueError("Cost IDs must be unique")
    details["allow_drop_optional"] = request.allow_drop_optional
    details["field_sources"] = {
        key: "user-provided override"
        if getattr(request, key) is not None
        else "unknown"
        if details[key] is None
        else "disclosed weekend assumption"
        if key == "days" and weekend
        else "destination currency inference/assumption"
        if key == "currency" and not stated_currencies(question)
        else "extracted from request"
        for key in ("days", "travelers", "budget", "currency", "dates")
    }
    state.update(
        {
            "details": details,
            "constraints": constraints,
            "costs": [item.model_dump() for item in costs],
        }
    )
    if weekend and details["days"] == 2:
        state["assumptions"] = [
            *state["assumptions"],
            "Assume two sightseeing days for the weekend; accommodation nights and travel dates remain unspecified.",
        ]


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
