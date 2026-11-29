"""Revision-pinned document snapshots with validated, repairable local caching."""

from pathlib import Path
from typing import Any

from trip_pilot.api import APIResponse, IngestionError, MediaWikiClient
from trip_pilot.discovery import VerifiedPage
from trip_pilot.storage import digest, read_json, write_json


def validate_snapshot(payload: dict[str, Any], page: VerifiedPage) -> None:
    pages = payload.get("query", {}).get("pages", [])
    if len(pages) != 1 or pages[0].get("pageid") != page.page_id:
        raise IngestionError(f"Snapshot page mismatch for {page.title}")
    revisions = pages[0].get("revisions", [])
    if len(revisions) != 1 or revisions[0].get("revid") != page.revision_id:
        raise IngestionError(f"Snapshot page/revision mismatch for {page.title}")
    slot = revisions[0].get("slots", {}).get("main", {})
    if slot.get("contentmodel") != "wikitext" or not isinstance(slot.get("content"), str):
        raise IngestionError(f"Snapshot is missing wikitext for {page.title}")
    if not slot["content"].strip():
        raise IngestionError(f"Snapshot is empty for {page.title}")


def download_page(client: MediaWikiClient, page: VerifiedPage) -> tuple[APIResponse, bool]:
    """Return snapshot and whether content was fetched over the network."""
    root = client.config.data_dir
    index_path = (
        root
        / "raw"
        / "snapshots"
        / client.config.language
        / f"{page.page_id}-{page.revision_id}.json"
    )
    try:
        index = read_json(index_path)
        raw_path = (root / index["raw_path"]).resolve()
        if not raw_path.is_relative_to((root / "raw" / "api").resolve()):
            raise ValueError("Invalid cached raw response path")
        payload = read_json(raw_path)
        if digest(raw_path.read_bytes()) != index["sha256"]:
            raise ValueError("Raw snapshot checksum mismatch")
        validate_snapshot(payload, page)
        return APIResponse(
            payload, raw_path, index["retrieved_at"], index["sha256"], index["request_url"]
        ), False
    except (OSError, ValueError, KeyError, TypeError, IngestionError):
        pass
    response = client.request(
        action="query",
        revids=page.revision_id,
        prop="revisions",
        rvprop="ids|timestamp|content",
        rvslots="main",
    )
    validate_snapshot(response.payload, page)
    write_json(
        index_path,
        {
            "page_id": page.page_id,
            "revision_id": page.revision_id,
            "raw_path": str(response.raw_path.relative_to(root)),
            "sha256": response.sha256,
            "retrieved_at": response.retrieved_at,
            "request_url": response.request_url,
        },
    )
    return response, True


def processed_path(data_dir: Path, language: str, page: VerifiedPage) -> Path:
    return data_dir / "processed" / language / f"{page.page_id}.json"
