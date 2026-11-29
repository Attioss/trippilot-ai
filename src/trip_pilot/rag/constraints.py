"""Conservative recognition of explicit free admission; never infer a missing price."""

import re
from typing import Any


def requests_free_admission(text: str) -> bool:
    return bool(
        re.search(
            r"\bfree\s+(admission|entry|entrance|activities|things|attractions|museums|parks|views|outdoor|walking)|\b(admission|entry|entrance)\s+(is\s+)?free\b|\bare\s+free\b|\bfor free\b|without paying|no admission fee|zero[- ]cost",
            text,
            re.IGNORECASE,
        )
    )


def supports_free_admission(evidence: dict[str, Any]) -> bool:
    listings = [source["listing"] for source in evidence["sources"] if "listing" in source]
    if listings:
        return any(
            re.fullmatch(
                r"\s*(free(?:\s+(?:entry|entrance|admission|of charge|to visit))?[.!]?|(?:entry|entrance|admission):?\s*free[.!]?|0\s*(?:HUF|Ft|EUR|€))\s*",
                listing.get("fields", {}).get("price", ""),
                re.IGNORECASE,
            )
            for listing in listings
        )
    text = evidence["text"]
    return bool(
        re.search(
            r"\b(free admission|admission is free|free entry|entry is free|admission:\s*free)\b",
            text,
            re.IGNORECASE,
        )
    ) and not re.search(
        r"\b(not free|no free|for children|for students|for seniors|for residents|under \d+|only on|except)\b",
        text,
        re.IGNORECASE,
    )
