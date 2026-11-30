"""Literal price-basis interpretation; nights never inherit sightseeing duration."""

import re
from typing import cast

from trip_pilot.agent.budget import Unit, normalize_grouping
from trip_pilot.agent.schemas import AgentRequest

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}


def explicit_count(text: str, unit: str) -> int | None:
    values = {
        int(value) if value.isdecimal() else WORDS[value]
        for value in re.findall(rf"\b(\d+|{'|'.join(WORDS)})[ -]*(?:{unit})\b", text.casefold())
    }
    return values.pop() if len(values) == 1 else None


def basis_parts(text: str) -> tuple[set[str], set[str]]:
    people = {key for key in ("person", "group") if re.search(rf"\bper[ -]+{key}\b", text, re.I)}
    # 'for 2 person/night' describes the group covered by the price, not a per-person rate.
    if re.search(r"\bfor\s+\d+\s*persons?\s*/\s*night\b", text, re.I):
        people.add("group")
    periods = {
        key for key in ("day", "night") if re.search(rf"(?:\bper[ -]+|/)\s*{key}\b", text, re.I)
    }
    if re.search(r"\b(?:once|one[ -]time)\b", text, re.I):
        periods.add("once")
    return people, periods


def price_basis(text: str) -> Unit:
    people, periods = basis_parts(text)
    if len(people) != 1 or len(periods) != 1:
        return "unknown"
    value = f"per_{people.pop()}_{periods.pop()}"
    return cast(Unit, value)


def effective_question(request: AgentRequest) -> str:
    question = request.question
    units = {"duration": "days", "travelers": "travelers", "nights": "nights"}
    for reply in request.clarifications:
        answer = reply.answer.strip().casefold()
        count = int(answer) if answer.isdecimal() else WORDS.get(answer)
        question += (
            f"\n\nClarification question: {reply.question}\nUser clarification: {reply.answer}"
        )
        if count is not None and reply.field in units:
            question += f"\nSupplied answer in the requested unit: {count} {units[reply.field]}"
    return question


def clarified_basis(statement: str, request: AgentRequest) -> tuple[Unit, int | None]:
    people, periods = basis_parts(statement)
    nights = explicit_count(statement, "nights?")
    replies = [reply for reply in request.clarifications if reply.cost_statement == statement]
    corrections = [
        i
        for i, reply in enumerate(replies)
        if re.match(r"\s*(?:correction\b|I meant\b)", reply.answer, re.I)
    ]
    if corrections:
        replies = replies[corrections[-1] :]
    for reply in replies:
        correcting = bool(re.match(r"\s*(?:correction\b|I meant\b)", reply.answer, re.I))
        supplied_people, supplied_periods = basis_parts(reply.answer)
        if len(supplied_people) > 1 or len(supplied_periods) > 1:
            raise ValueError(
                "The clarification contains alternative price bases. Please state one per-person/group and day/night/one-time basis."
            )
        original_prices = set(
            re.findall(r"\b([\d.]+)\s*(HUF|EUR|USD|GBP)\b", normalize_grouping(statement), re.I)
        )
        new_prices = set(
            re.findall(r"\b([\d.]+)\s*(HUF|EUR|USD|GBP)\b", normalize_grouping(reply.answer), re.I)
        )
        if original_prices and new_prices - original_prices:
            raise ValueError(
                "The clarification introduces a different monetary amount or currency. Cancel and start a new request with the revised prices; no changed price has been selected."
            )
        for existing, supplied in ((people, supplied_people), (periods, supplied_periods)):
            if supplied and existing and supplied != existing and not correcting:
                raise ValueError(
                    "The clarification contradicts the original price basis. Confirm the intended basis explicitly with 'Correction: ...', or cancel and start a new request."
                )
            if supplied:
                existing.clear()
                existing.update(supplied)
        count = explicit_count(reply.answer, "nights?")
        if reply.field == "nights":
            answer = reply.answer.strip().casefold()
            count = int(answer) if answer.isdecimal() else WORDS.get(answer, count)
        if nights is not None and count is not None and count != nights and not correcting:
            raise ValueError(
                "The clarification contradicts the stated accommodation nights. Please supply one consistent night count."
            )
        nights = count if count is not None else nights
    basis = (
        cast(Unit, f"per_{next(iter(people))}_{next(iter(periods))}")
        if len(people) == len(periods) == 1
        else "unknown"
    )
    return basis, nights
