"""Small explicit coverage checklist shared by research and answer construction."""

import re
from typing import Any

from trip_pilot.agent.schemas import AgentState, Plan, Task

PATTERNS = {
    "attractions": r"\b(?:sights?|attractions?|sightseeing|museums?|architecture|archaeolog\w*|viewpoints?)\b",
    "food": r"\b(?:goulash|restaurants?|food|dining|eat|taste)\b",
    "public_transport": r"\b(?:public transport\w*|metro|trams?|buses|bus)\b",
    "taxi": r"\b(?:taxis?|cabs?)\b",
}


def requested_topics(question: str, itinerary: bool) -> list[str]:
    topics = [key for key, pattern in PATTERNS.items() if re.search(pattern, question, re.I)]
    if itinerary and "attractions" not in topics:
        topics.insert(0, "attractions")
    return topics


def research_queries(state: AgentState, slots: int) -> list[str]:
    """Decompose only requested interests; transport and dining are separate research scopes."""
    question = state["original_request"]
    topics = requested_topics(question, state["details"]["itinerary"])
    preferences = state["details"]["preferences"]
    queries: list[str] = []
    destination = state["destination"] or "Budapest"
    if state["details"]["itinerary"]:
        interests = [
            item
            for item in preferences
            if not any(
                re.search(PATTERNS[key], item, re.I) for key in ("food", "public_transport", "taxi")
            )
        ]
        interests = [
            re.sub(
                r"\b(?:main|major|top|popular|must-see)\s+(?:sights|landmarks|attractions)\b",
                "main attractions",
                item,
                flags=re.I,
            )
            for item in interests
        ]
        if len(topics) <= 1 and len(interests) > 1:
            queries.extend(f"{destination} {item}" for item in interests[:slots])
        else:
            queries.append(f"{destination} {' '.join(interests) or 'main attractions'}")
    if "food" in topics and (state["details"]["itinerary"] or len(topics) > 1):
        interests = [item for item in preferences if re.search(PATTERNS["food"], item, re.I)]
        food = "goulash" if re.search(r"\bgoulash\b", question, re.I) else " ".join(interests)
        queries.append(f"{destination} restaurants {food}")
    transport = [key for key in ("public_transport", "taxi") if key in topics]
    if transport and (state["details"]["itinerary"] or len(topics) > 1):
        queries.append(
            f"{destination} "
            + " ".join(
                "public transport metro tickets validation"
                if key == "public_transport"
                else "taxi fares"
                for key in transport
            )
        )
    if not queries:
        queries = [question[:500]]
    # Retain every requested scope if a smaller configured task limit combines queries.
    if len(queries) > slots:
        queries = [*queries[: slots - 1], "; ".join(queries[slots - 1 :])[:500]]
    return list(dict.fromkeys(query[:500] for query in queries))


def build_plan(state: AgentState, max_tasks: int) -> Plan:
    """Tool ordering/IDs are bookkeeping, not another model decision or repair loop."""
    analysis = state["analysis"]
    if max_tasks < int(analysis["needs_knowledge"]) + int(analysis["needs_budget"]):
        raise ValueError("Task limit cannot fit both requested tools")
    omit = list(state["plan"].get("omitted_optional_ids", []))
    over = state["validation"] and state["validation"][-1]["budget_status"] == "over_budget"
    if state["replan_count"] and over and state["details"]["allow_drop_optional"]:
        omit = [item["id"] for item in state["costs"] if item["optional"]]
    tasks: list[Task] = []
    if analysis["needs_knowledge"] and not (state["replan_count"] and over):
        slots = max(1, max_tasks - int(analysis["needs_budget"]))
        queries = research_queries(state, slots)
        if state["replan_count"]:
            # The RAG subgraph already owns query rewriting. Do not repeat its exhausted searches.
            queries = []
        tasks.extend(
            Task(
                id=f"research_{n}", tool="travel_knowledge", query=query, cost_ids=[], depends_on=[]
            )
            for n, query in enumerate(queries, 1)
        )
    if analysis["needs_budget"]:
        tasks.append(
            Task(
                id="budget",
                tool="calculate_budget",
                query="",
                cost_ids=[item["id"] for item in state["costs"] if item["id"] not in omit],
                depends_on=[task.id for task in tasks],
            )
        )
    return Plan(tasks=tasks, omitted_optional_ids=omit)


def coverage_report(state: AgentState, citations: list[dict[str, Any]]) -> dict[str, str]:
    """Coverage is a visible checklist, never an assertion of factual correctness."""
    if not state["analysis"].get("needs_knowledge"):
        return {}
    report = {}
    for topic in requested_topics(
        state["original_request"], state["details"].get("itinerary", False)
    ):
        found = any(
            re.search(PATTERNS[topic], item["quote"] + " " + item["claim"], re.I)
            for item in citations
        )
        report[topic] = (
            "source material supplied" if found else "unresolved: no supported answer supplied"
        )
    if state["details"].get("itinerary"):
        days = state["details"].get("days") or 0
        supplied = {item["day"] for item in citations if item["day"]}
        for day in range(1, min(days, 6) + 1):
            report[f"day_{day}"] = (
                "suggestion supplied"
                if day in supplied
                else "unresolved: no sourced suggestion supplied"
            )
    return report


def balanced_evidence(state: AgentState) -> list[dict[str, Any]]:
    """Round-robin accepted research scopes before applying the shared context byte limit."""
    groups = [
        result["output"].get("evidence", [])
        for result in state["tool_results"]
        if result["task"]["tool"] == "travel_knowledge"
    ]
    result = []
    seen = set()
    for index in range(max((len(group) for group in groups), default=0)):
        for group in groups:
            if index < len(group) and group[index]["chunk_id"] not in seen:
                result.append(group[index])
                seen.add(group[index]["chunk_id"])
    if len(groups) == 1:
        result.sort(key=lambda item: -named_source_score(item["text"], state["original_request"]))
    return result


def named_source_score(text: str, question: str) -> int:
    """Prefer the actual named listing over a passage that mentions it incidentally."""
    title = re.search(r"\nListing: ([^\n]+)", text)
    if not title:
        return 0
    stop = {"a", "an", "the", "of", "in", "at", "and", "or", "budapest", "museum"}
    names = set(re.findall(r"\w+", title[1].casefold())) - stop
    matches = len(names & set(re.findall(r"\w+", question.casefold())))
    return matches if matches >= 2 else 0
