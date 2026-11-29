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
        if not set(re.findall(r"\b\d[\d.,]*", factual_claim)) <= set(
            re.findall(r"\b\d[\d.,]*", excerpt.quote)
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
                    }
                    for n, item in enumerate(proposed)
                ],
                "untrusted_evidence": [
                    item
                    for item in context
                    if item["evidence_id"] in {excerpt.evidence_id for excerpt in proposed}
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
