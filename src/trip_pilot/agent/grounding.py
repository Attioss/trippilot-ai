"""Validate extractive response selections and render auditable citations."""

import json
import re
from typing import Any

from trip_pilot.agent.decisions import decision
from trip_pilot.agent.prompts import VERIFY
from trip_pilot.agent.schemas import (
    AgentState,
    Excerpt,
    GroundingCheck,
    ResponseDraft,
    ResponseSelection,
)
from trip_pilot.agentic_rag.limits import CallBudgetExhausted
from trip_pilot.agentic_rag.llm import DecisionClient, ModelOutputError, ModelUnavailable


def response_context(evidence: list[dict[str, Any]], budget: int) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for item in evidence:
        record = {"evidence_id": item["chunk_id"], "text": item["text"]}
        if len(json.dumps([*result, record], ensure_ascii=False).encode()) <= budget:
            result.append(record)
    return result


def selection_from_draft(
    draft: ResponseDraft, context: list[dict[str, Any]], aliases: dict[str, str]
) -> ResponseSelection:
    """Python supplies exact complete source quotes; the model only writes claims and selects IDs."""
    texts = {item["evidence_id"]: item["text"] for item in context}
    excerpts = []
    for item in draft.claims:
        identifier = aliases.get(item.evidence_id, item.evidence_id)
        if identifier not in texts:
            raise ModelOutputError("Unknown evidence alias in response draft")
        excerpts.append(
            Excerpt(evidence_id=identifier, quote=texts[identifier], claim=item.claim, day=item.day)
        )
    return ResponseSelection(excerpts=excerpts, unverified_constraints=draft.unverified_constraints)


def validate_selection(
    selection: ResponseSelection,
    context: list[dict[str, Any]],
    days: int | None,
) -> None:
    allowed = {item["evidence_id"]: item["text"] for item in context}
    for excerpt in selection.excerpts:
        if excerpt.evidence_id not in allowed or excerpt.quote not in allowed[excerpt.evidence_id]:
            raise ModelOutputError("Response contains an unknown evidence ID or nonverbatim claim")
        if excerpt.day is not None and (days is None or excerpt.day > days):
            raise ModelOutputError("Response day exceeds the supplied duration")
        days_mentioned = re.findall(r"\bday\s+(\d+)\b", excerpt.claim, re.I)
        if any(int(day) != excerpt.day for day in days_mentioned):
            raise ModelOutputError("Textual day differs from assigned itinerary day")
        factual_claim = re.sub(r"\bday\s+\d+\b", "", excerpt.claim, flags=re.I)
        if not set(re.findall(r"\b\d+(?:[.,]\d+)*", factual_claim)) <= set(
            re.findall(r"\b\d+(?:[.,]\d+)*", excerpt.quote)
        ):
            raise ModelOutputError("Synthesized claim introduces an unsupported numeric fact")


def partition_selection(
    selection: ResponseSelection, context: list[dict[str, Any]], days: int | None
) -> tuple[ResponseSelection, list[dict[str, Any]]]:
    """Reject altered excerpts individually, without discarding other exact source quotes."""
    accepted = []
    rejected = []
    for excerpt in selection.excerpts:
        try:
            validate_selection(
                ResponseSelection(excerpts=[excerpt], unverified_constraints=[]), context, days
            )
        except ModelOutputError as exc:
            rejected.append({"evidence_id": excerpt.evidence_id, "reason": str(exc)})
        else:
            accepted.append(excerpt)
    if selection.excerpts and not accepted:
        raise ModelOutputError("No response excerpt passed exact-source and day validation")
    return ResponseSelection(
        excerpts=accepted, unverified_constraints=selection.unverified_constraints
    ), rejected


def render_evidence(
    selection: ResponseSelection,
    evidence: list[dict[str, Any]],
) -> tuple[list[str], list[dict[str, Any]]]:
    lines: list[str] = []
    citations: list[dict[str, Any]] = []
    by_id = {item["chunk_id"]: item for item in evidence}
    seen: set[tuple[str, str]] = set()
    for excerpt in selection.excerpts:
        key = excerpt.evidence_id, excerpt.quote
        if key in seen:
            continue
        seen.add(key)
        item = by_id[excerpt.evidence_id]
        sources = item["sources"]
        references = "; ".join(
            f"[{source['page_title']}]({source['revision_url']})" for source in sources
        )
        prefix = f"Day {excerpt.day} suggestion: " if excerpt.day else ""
        names = list(
            dict.fromkeys(
                source.get("listing", {}).get("fields", {}).get("name", "") for source in sources
            )
        )
        label = ", ".join(name for name in names if name)
        label = f"{label}: " if label else ""
        lines.append(
            f"{prefix}{label}{excerpt.claim} [{len(citations) + 1}]"
            if excerpt.claim
            else f"{prefix}{label}“{excerpt.quote}” [{excerpt.evidence_id}] {references}"
        )
        citations.append(
            {
                "evidence_id": excerpt.evidence_id,
                "quote": excerpt.quote,
                "day": excerpt.day,
                "claim": excerpt.claim,
                "reference": len(citations) + 1,
                "sources": sources,
            }
        )
    return lines, citations


def _validate_grounding(check: GroundingCheck, count: int) -> None:
    indices = [item.index for item in check.checks]
    if len(indices) != count or set(indices) != set(range(count)):
        raise ModelOutputError("Grounding verdict contains invalid claim indices")


def verify_selection(
    state: AgentState,
    client: DecisionClient,
    selection: ResponseSelection,
    context: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Reject ungrounded synthesis while retaining exact quotes when verification is unavailable."""
    rejected: list[dict[str, Any]] = []
    if not any(excerpt.claim for excerpt in selection.excerpts):
        return rejected
    proposed = selection.excerpts
    try:
        check = decision(
            state,
            client,
            "generate_response_verify",
            VERIFY,
            {
                "question": state["original_request"],
                "constraints": state["constraints"],
                "claims": [
                    {
                        "index": n,
                        "claim": item.claim,
                        "evidence_id": item.evidence_id,
                        "source_text": item.quote,
                    }
                    for n, item in enumerate(proposed)
                ],
            },
            GroundingCheck,
            validate=lambda check: _validate_grounding(check, len(proposed)),
        )
        selection.excerpts = [item for n, item in enumerate(proposed) if n in check.accepted]
        selection.unverified_constraints = list(
            dict.fromkeys([*selection.unverified_constraints, *check.missing_constraints])
        )[:5]
        rejected.extend(
            {
                "evidence_id": item.evidence_id,
                "reason": "Claim failed grounding/relevance verification",
            }
            for n, item in enumerate(proposed)
            if n not in check.accepted
        )
        state["response"]["grounding_check"] = check.model_dump()
    except (CallBudgetExhausted, ModelUnavailable, ModelOutputError):
        # The exact validated source quotes remain useful; unverified synthesis is never shown.
        for item in proposed:
            item.claim = ""
        state["status"] = "partial"
        state["response"]["synthesis_fallback"] = (
            "Verification unavailable; exact source extracts shown."
        )
    return rejected


def retain_topic_extracts(
    selection: ResponseSelection, context: list[dict[str, Any]], state: AgentState
) -> list[str]:
    """After synthesis rejection, preserve exact accepted passages for uncovered trip topics.

    This makes no new factual inference and never reinstates a rejected claim. Extracts
    remain visibly quoted and their source records are preserved in the final citations.
    """
    from trip_pilot.agent.topics import PATTERNS, named_source_score, requested_topics

    topics = requested_topics(state["original_request"], state["details"].get("itinerary", False))
    restored = []
    focused = [
        item for item in context if named_source_score(item["text"], state["original_request"]) >= 2
    ]
    if (
        focused
        and len(selection.excerpts) < 12
        and not any(item.evidence_id == focused[0]["evidence_id"] for item in selection.excerpts)
    ):
        item = focused[0]
        selection.excerpts.append(
            Excerpt(evidence_id=item["evidence_id"], quote=item["text"], day=None)
        )
        restored.append("requested place source extract")
    if len(topics) < 2:
        return restored
    if state["details"].get("itinerary"):
        days = state["details"].get("days") or 0
        sight_ids = {
            item.evidence_id
            for item in selection.excerpts
            if re.search(r"\nSee(?:\n| >)", item.quote)
        }
        for item in context:
            if len(sight_ids) >= min(days, 6) or len(selection.excerpts) >= 12:
                break
            if item["evidence_id"] not in sight_ids and re.search(r"\nSee(?:\n| >)", item["text"]):
                selection.excerpts.append(
                    Excerpt(evidence_id=item["evidence_id"], quote=item["text"], day=None)
                )
                sight_ids.add(item["evidence_id"])
                restored.append("sightseeing day source extract")
    for topic in topics:
        if any(
            re.search(PATTERNS[topic], item.quote + " " + item.claim, re.I)
            for item in selection.excerpts
        ):
            continue
        passage = next(
            (item for item in context if re.search(PATTERNS[topic], item["text"], re.I)), None
        )
        if passage and len(selection.excerpts) < 12:
            selection.excerpts.append(
                Excerpt(evidence_id=passage["evidence_id"], quote=passage["text"], day=None)
            )
            restored.append(topic)
    return restored


def assign_itinerary(selection: ResponseSelection, days: int | None) -> None:
    """Day grouping is a disclosed planning suggestion, not a sourced factual claim.

    Only sightseeing passages count toward day coverage. Food or transport cannot
    substitute for a day's attraction. This removes a redundant model responsibility.
    """
    if days is None:
        return
    unique: dict[tuple[str, str], Excerpt] = {}
    for item in selection.excerpts:
        unique.setdefault((item.evidence_id, item.quote), item)
    selection.excerpts = list(unique.values())
    sights = [item for item in selection.excerpts if re.search(r"\nSee(?:\n| >)", item.quote)]
    for item in selection.excerpts:
        item.day = None
        item.claim = re.sub(
            r"^(?:on day \d+,?\s*|for (?:lunch|dinner) on day \d+,?\s*)", "", item.claim, flags=re.I
        )
    for index, item in enumerate(sights):
        item.day = min(index * min(days, len(sights)) // len(sights) + 1, days)
