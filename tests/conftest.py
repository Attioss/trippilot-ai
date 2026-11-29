"""Shared offline safety and synthetic API fixtures."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest

from trip_pilot.api import HTTPResponse
from trip_pilot.config import IngestionConfig

SOURCE = """{{pagebanner|Example.jpg}}
'''Budapest''' is on the [[Danube]]. Café prices vary.

Second paragraph costs {{HUF|1400}}.

==See==
Visit the castle.<ref>Reference noise</ref>

===Museums===
* {{see|name=[[Castle Museum]]|url=https://example.org|lat=47.5|long=19.0
|hours=Tu–Su 10:00–18:00|price={{HUF|3200}}; students €5
|content=A museum with ''art''.|lastedit=2026-01-02}}
* A free viewpoint.

==Eat==
{{eat|name=Café|price=Free entry|content=Try [[goulash]].}}
{{sleep|name=Guest house|content=Quiet rooms.}}
[[File:Castle.jpg|thumb|Image noise]]
[[Category:District articles]]
{{IsPartOf|Budapest}}
"""


def page(title: str = "Budapest", page_id: int = 1, revision_id: int = 10) -> dict[str, Any]:
    return {
        "pageid": page_id,
        "ns": 0,
        "title": title,
        "contentmodel": "wikitext",
        "canonicalurl": "https://en.wikivoyage.org/wiki/" + title.replace(" ", "_"),
        "revisions": [{"revid": revision_id, "timestamp": "2026-01-01T00:00:00Z"}],
        "categories": [{"title": "Category:District articles"}],
    }


def content(page_id: int = 1, revision_id: int = 10, source: str = SOURCE) -> dict[str, Any]:
    return {
        "query": {
            "pages": [
                {
                    "pageid": page_id,
                    "title": "Budapest",
                    "revisions": [
                        {
                            "revid": revision_id,
                            "timestamp": "2026-01-01T00:00:00Z",
                            "slots": {"main": {"contentmodel": "wikitext", "content": source}},
                        }
                    ],
                }
            ]
        }
    }


def http_response(
    url: str,
    payload: Any = None,
    status: int = 200,
    headers: dict[str, str] | None = None,
) -> HTTPResponse:
    return HTTPResponse(
        json.dumps(payload, ensure_ascii=False).encode(), status, headers or {}, url
    )


@pytest.fixture
def config(tmp_path: Path) -> IngestionConfig:
    return replace(IngestionConfig(), data_dir=tmp_path, request_interval_seconds=0.0)


class FakeWiki:
    def __init__(self) -> None:
        self.calls: list[dict[str, list[str]]] = []
        self.bad_revision: int | None = None
        self.root_revision = 10

    def __call__(self, url: str, headers: dict[str, str], timeout: float) -> HTTPResponse:
        query = parse_qs(urlparse(url).query)
        self.calls.append(query)
        if "revids" in query:
            revision = int(query["revids"][0])
            if self.bad_revision == revision:
                return http_response(url, {"error": {"code": "missingrev", "info": "Unavailable"}})
            payload = content(2 if revision == 20 else 1, revision)
        elif "meta" in query:
            payload = {
                "query": {
                    "rightsinfo": {
                        "text": "Creative Commons Attribution-ShareAlike 4.0",
                        "url": "https://creativecommons.org/licenses/by-sa/4.0/",
                    }
                }
            }
        elif "generator" in query:
            payload = {"query": {"pages": [page("Budapest/Budavár", 2, 20)]}}
        else:
            payload = {"query": {"pages": [page(revision_id=self.root_revision)]}}
        return http_response(url, payload)


@pytest.fixture(autouse=True)
def forbid_external_network(monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    def blocked(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("Unit tests must use mocked network/model dependencies")

    monkeypatch.setattr(socket.socket, "connect", blocked)
