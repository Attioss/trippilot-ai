"""Discover existing destination/district pages before downloading their content."""

from dataclasses import asdict, dataclass
from typing import Any

from trip_pilot.api import IngestionError, MediaWikiClient
from trip_pilot.storage import destination_key, utc_now, write_json


@dataclass(frozen=True)
class VerifiedPage:
    page_id: int
    title: str
    revision_id: int
    revision_timestamp: str
    source_url: str
    kind: str


@dataclass(frozen=True)
class Discovery:
    destination: str
    pages: list[VerifiedPage]
    manifest_path: str


def verify_page(page: dict[str, Any], kind: str) -> VerifiedPage:
    if "missing" in page or "invalid" in page or page.get("ns") != 0:
        raise IngestionError(f"Missing or invalid main-namespace page: {page.get('title')}")
    if page.get("contentmodel") != "wikitext" or "redirect" in page:
        raise IngestionError(
            f"Unsupported content model or unresolved redirect: {page.get('title')}"
        )
    try:
        revision = page["revisions"][0]
        result = VerifiedPage(
            page_id=int(page["pageid"]),
            title=str(page["title"]),
            revision_id=int(revision["revid"]),
            revision_timestamp=revision["timestamp"],
            source_url=page["canonicalurl"],
            kind=kind,
        )
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise IngestionError(f"Incomplete verification metadata: {page.get('title')}") from exc
    if result.page_id < 1 or result.revision_id < 1 or not result.source_url:
        raise IngestionError(f"Invalid page/revision metadata: {result.title}")
    return result


def discover(client: MediaWikiClient, destination: str) -> Discovery:
    config = client.config
    params: dict[str, str | int] = {
        "action": "query",
        "prop": "info|revisions",
        "inprop": "url",
        "rvprop": "ids|timestamp",
    }
    root_response = client.request(**params, titles=destination, redirects=1)
    roots = root_response.payload.get("query", {}).get("pages", [])
    if len(roots) != 1:
        raise IngestionError(f"Expected one destination page for {destination}")
    root = verify_page(roots[0], "destination")
    pages = {root.page_id: root}
    evidence = [str(root_response.raw_path.relative_to(config.data_dir))]
    excluded: list[dict[str, str]] = []
    continuation: dict[str, str | int] = {}
    seen_continuations: set[str] = set()
    for _ in range(config.max_discovery_requests):
        response = client.request(
            **{**params, "prop": "info|revisions|categories"},
            generator="allpages",
            gapprefix=root.title + "/",
            gapnamespace=0,
            gapfilterredir="nonredirects",
            gaplimit="max",
            clcategories=config.district_category,
            cllimit="max",
            **continuation,
        )
        evidence.append(str(response.raw_path.relative_to(config.data_dir)))
        for candidate in response.payload.get("query", {}).get("pages", []):
            title = candidate.get("title", "")
            categories = {item["title"] for item in candidate.get("categories", [])}
            if not title.startswith(root.title + "/") or config.district_category not in categories:
                excluded.append({"title": title, "reason": "Not a destination district subpage"})
                continue
            page = verify_page(candidate, "district")
            pages[page.page_id] = page
            if len(pages) > config.max_pages:
                raise IngestionError(f"Discovery exceeds max_pages={config.max_pages}")
        continuation = response.payload.get("continue", {})
        if not continuation:
            break
        marker = repr(sorted(continuation.items()))
        if marker in seen_continuations:
            raise IngestionError("MediaWiki repeated a discovery continuation token")
        seen_continuations.add(marker)
    else:
        raise IngestionError("Discovery exceeded max_discovery_requests; no content downloaded")
    ordered = [root] + sorted(
        (page for page in pages.values() if page.page_id != root.page_id),
        key=lambda page: page.title,
    )
    manifest = (
        config.data_dir
        / "raw"
        / "discovery"
        / f"{destination_key(config.language, root.title)}.json"
    )
    write_json(
        manifest,
        {
            "requested_destination": destination,
            "destination": root.title,
            "verified_at": utc_now(),
            "api_url": config.api_url,
            "district_category": config.district_category,
            "pages": [asdict(page) for page in ordered],
            "excluded": excluded,
            "evidence": evidence,
        },
    )
    return Discovery(root.title, ordered, str(manifest.relative_to(config.data_dir)))
