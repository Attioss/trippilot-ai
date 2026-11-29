"""Bounded, untrusted evidence projections; full source records remain untouched."""

import json
from typing import Any

from trip_pilot.agentic_rag.config import AgenticRAGConfig


def context_record(evidence: dict[str, Any]) -> dict[str, Any]:
    facts = []
    for source in evidence["sources"]:
        listing = source.get("listing", {})
        fields = listing.get("fields", {})
        facts.append(
            {
                "destination": source.get("destination"),
                "page_title": source.get("page_title"),
                "section_path": source.get("section_path"),
                "listing": {
                    key: fields[key]
                    for key in ("name", "price", "hours", "address")
                    if fields.get(key)
                },
                "raw_price": listing.get("raw_fields", {}).get("price"),
            }
        )
    return {"chunk_id": evidence["chunk_id"], "text": evidence["text"], "source_facts": facts}


def context_size(evidence: list[dict[str, Any]]) -> int:
    return len(
        json.dumps(
            [context_record(item) for item in evidence], ensure_ascii=False, separators=(",", ":")
        ).encode()
    )


def select_context(
    pool: list[dict[str, Any]],
    current_ids: list[str],
    relevant_ids: list[str],
    config: AgenticRAGConfig,
) -> list[dict[str, Any]]:
    priority = {key: rank for rank, key in enumerate(dict.fromkeys([*current_ids, *relevant_ids]))}
    ranked = sorted(
        pool,
        key=lambda item: (
            priority.get(item["chunk_id"], len(priority)),
            -item["score"],
            item["chunk_id"],
        ),
    )
    selected: list[dict[str, Any]] = []
    for item in ranked:
        if (
            len(selected) < config.max_evidence_chunks
            and context_size([*selected, item]) <= config.evidence_context_bytes
        ):
            selected.append(item)
    return selected
