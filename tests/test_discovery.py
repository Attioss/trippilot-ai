from dataclasses import replace
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from conftest import http_response, page

from trip_pilot.api import HTTPResponse, IngestionError, MediaWikiClient
from trip_pilot.config import IngestionConfig
from trip_pilot.discovery import discover, verify_page
from trip_pilot.storage import read_json


def test_discovers_paginated_verified_districts_and_excludes_other_pages(
    config: IngestionConfig,
) -> None:
    responses = [
        {"query": {"pages": [page()]}},
        {
            "query": {"pages": [page("Budapest/Budavár", 2, 20)]},
            "continue": {"gapcontinue": "Budapest/Zugló", "continue": "gapcontinue||"},
        },
        {
            "query": {
                "pages": [
                    page("Budapest/Zugló", 3, 30),
                    {**page("Budapest/Itinerary", 4, 40), "categories": []},
                ]
            }
        },
    ]
    calls: list[dict[str, list[str]]] = []

    def transport(url: str, headers: dict[str, str], timeout: float) -> HTTPResponse:
        calls.append(parse_qs(urlparse(url).query))
        return http_response(url, responses.pop(0))

    with MediaWikiClient(config, transport=transport, sleep=lambda _: None) as client:
        result = discover(client, "Budapest alias")
    assert [item.title for item in result.pages] == [
        "Budapest",
        "Budapest/Budavár",
        "Budapest/Zugló",
    ]
    assert calls[0]["redirects"] == ["1"]
    assert calls[1]["gapprefix"] == ["Budapest/"]
    assert calls[2]["gapcontinue"] == ["Budapest/Zugló"]
    assert all("revids" not in call for call in calls)
    manifest = read_json(config.data_dir / result.manifest_path)
    assert manifest["excluded"][0]["title"] == "Budapest/Itinerary"
    assert all((config.data_dir / item).exists() for item in manifest["evidence"])


@pytest.mark.parametrize(
    "change",
    [
        {"missing": True},
        {"invalid": True},
        {"ns": 1},
        {"contentmodel": "json"},
        {"revisions": []},
        {"revisions": [{"revid": 0}]},
        {"redirect": True},
    ],
)
def test_rejects_unverified_pages(change: dict[str, Any]) -> None:
    with pytest.raises(IngestionError):
        verify_page({**page(), **change}, "destination")


def test_repeated_continuation_fails_before_downloads(config: IngestionConfig) -> None:
    calls = 0

    def transport(url: str, headers: dict[str, str], timeout: float) -> HTTPResponse:
        nonlocal calls
        calls += 1
        payload = {"query": {"pages": [page()]}}
        if calls > 1:
            payload["continue"] = {"gapcontinue": "same"}
        return http_response(url, payload)

    with MediaWikiClient(config, transport=transport, sleep=lambda _: None) as client:
        with pytest.raises(IngestionError, match="repeated"):
            discover(client, "Budapest")
    assert calls == 3


@pytest.mark.parametrize(
    "max_pages,max_requests,match", [(1, 5, "max_pages"), (100, 1, "max_discovery_requests")]
)
def test_discovery_bounds(
    config: IngestionConfig, max_pages: int, max_requests: int, match: str
) -> None:
    responses = [
        {"query": {"pages": [page()]}},
        {
            "query": {"pages": [page("Budapest/Budavár", 2, 20)]},
            "continue": {"gapcontinue": "more"},
        },
    ]
    with MediaWikiClient(
        replace(config, max_pages=max_pages, max_discovery_requests=max_requests),
        transport=lambda url, *_: http_response(url, responses.pop(0)),
        sleep=lambda _: None,
    ) as client:
        with pytest.raises(IngestionError, match=match):
            discover(client, "Budapest")


def test_destination_without_districts_is_supported(config: IngestionConfig) -> None:
    responses = [{"query": {"pages": [page()]}}, {"batchcomplete": True}]
    with MediaWikiClient(
        config, transport=lambda url, *_: http_response(url, responses.pop(0)), sleep=lambda _: None
    ) as client:
        assert len(discover(client, "Budapest").pages) == 1


def test_missing_destination_has_no_manifest(config: IngestionConfig) -> None:
    with MediaWikiClient(
        config,
        transport=lambda url, *_: http_response(
            url, {"query": {"pages": [{"title": "Unknown", "missing": True}]}}
        ),
        sleep=lambda _: None,
    ) as client:
        with pytest.raises(IngestionError, match="Missing"):
            discover(client, "Unknown")
    assert not (config.data_dir / "raw" / "discovery").exists()
