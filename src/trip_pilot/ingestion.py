"""Orchestration, per-page error isolation and machine-readable run reports."""

import logging
from typing import Any

from trip_pilot.api import IngestionError, MediaWikiClient
from trip_pilot.discovery import discover
from trip_pilot.downloader import download_page, processed_path
from trip_pilot.parser import parse_document
from trip_pilot.storage import destination_key, utc_now, write_json

LOGGER = logging.getLogger(__name__)


def ingest(client: MediaWikiClient, destination: str) -> dict[str, Any]:
    config = client.config
    discovery = discover(client, destination)
    license_response = client.request(action="query", meta="siteinfo", siprop="rightsinfo")
    rights = license_response.payload.get("query", {}).get("rightsinfo", {})
    if not rights.get("text") or not rights.get("url"):
        raise IngestionError("Wikivoyage did not provide license text and URL")
    license_info = {"name": rights["text"], "url": rights["url"]}
    report: dict[str, Any] = {
        "destination": discovery.destination,
        "started_at": utc_now(),
        "discovery_manifest": discovery.manifest_path,
        "verified_pages": len(discovery.pages),
        "downloaded": 0,
        "reused": 0,
        "written": 0,
        "unchanged": 0,
        "sections": 0,
        "blocks": 0,
        "listings": 0,
        "priced_listings": 0,
        "documents": [],
        "errors": [],
    }
    for page in discovery.pages:
        try:
            snapshot, downloaded = download_page(client, page)
            report["downloaded" if downloaded else "reused"] += 1
            document = parse_document(
                snapshot,
                page,
                destination=discovery.destination,
                language=config.language,
                license_info=license_info,
                raw_path=str(snapshot.raw_path.relative_to(config.data_dir)),
                license_raw_path=str(license_response.raw_path.relative_to(config.data_dir)),
            )
            if not document["statistics"]["blocks"]:
                raise IngestionError(f"Parser produced no text blocks for {page.title}")
            path = processed_path(config.data_dir, config.language, page)
            changed = write_json(path, document)
            report["written" if changed else "unchanged"] += 1
            for name, count in document["statistics"].items():
                report[name] += count
            report["documents"].append(
                {
                    "title": page.title,
                    "page_id": page.page_id,
                    "revision_id": page.revision_id,
                    "path": str(path.relative_to(config.data_dir)),
                    **document["statistics"],
                }
            )
            LOGGER.info(
                "%s: %s, %s",
                page.title,
                "downloaded" if downloaded else "cached",
                "written" if changed else "unchanged",
            )
        except (IngestionError, OSError, ValueError, KeyError, TypeError) as exc:
            LOGGER.error("%s: %s", page.title, exc)
            report["errors"].append({"title": page.title, "error": str(exc)})
    report["completed_at"] = utc_now()
    report["successful_pages"] = len(report["documents"])
    report_path = (
        config.data_dir
        / "processed"
        / "manifests"
        / f"{destination_key(config.language, discovery.destination)}.json"
    )
    report["report_path"] = str(report_path.relative_to(config.data_dir))
    write_json(report_path, report)
    return report
