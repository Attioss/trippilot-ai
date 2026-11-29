import json
from dataclasses import replace
from typing import Any
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse

import pytest
from conftest import http_response

from trip_pilot.api import HTTPResponse, IngestionError, MediaWikiClient
from trip_pilot.config import IngestionConfig
from trip_pilot.storage import digest, read_json


def test_archives_original_bytes_and_request_metadata(config: IngestionConfig) -> None:
    raw = b'{ "query": {"pages": []}, "batchcomplete": true }'

    def transport(url: str, headers: dict[str, str], timeout: float) -> HTTPResponse:
        assert timeout == config.timeout_seconds
        assert headers["User-Agent"].startswith("TripPilot/")
        assert headers["Accept-Encoding"] == "gzip"
        params = parse_qs(urlparse(url).query)
        assert params["formatversion"] == ["2"]
        assert params["maxlag"] == ["5"]
        return HTTPResponse(raw, 200, {}, url)

    with MediaWikiClient(config, transport=transport, sleep=lambda _: None) as client:
        response = client.request(action="query", titles="Budapest")
    assert response.raw_path.read_bytes() == raw
    assert response.sha256 == digest(raw)
    metadata = read_json(response.raw_path.with_suffix(".metadata.json"))
    assert metadata["retrieved_at"] == response.retrieved_at
    assert metadata["request_url"] == response.request_url


@pytest.mark.parametrize("first", [429, 500, 503, "maxlag", "ratelimited", "network"])
def test_retries_only_transient_failures(config: IngestionConfig, first: int | str) -> None:
    calls = 0
    sleeps: list[float] = []

    def transport(url: str, headers: dict[str, str], timeout: float) -> HTTPResponse:
        nonlocal calls
        calls += 1
        if calls > 1:
            return http_response(url, {"query": {}})
        if first == "network":
            raise URLError("temporary")
        if isinstance(first, str):
            return http_response(url, {"error": {"code": first, "info": "busy"}})
        return http_response(url, {}, first)

    with MediaWikiClient(config, transport=transport, sleep=sleeps.append) as client:
        assert client.request(action="query").payload == {"query": {}}
    assert calls == 2
    assert config.retry_base_seconds in sleeps


def test_bounded_attempts(config: IngestionConfig) -> None:
    calls = 0

    def transport(url: str, headers: dict[str, str], timeout: float) -> HTTPResponse:
        nonlocal calls
        calls += 1
        raise TimeoutError("connection timed out")

    with MediaWikiClient(config, transport=transport, sleep=lambda _: None) as client:
        with pytest.raises(IngestionError, match="after 3 attempts"):
            client.request(action="query")
    assert calls == 3


@pytest.mark.parametrize(
    "payload,status,match",
    [
        ({}, 403, "Permanent HTTP error: 403"),
        ({"error": {"code": "badvalue", "info": "bad parameter"}}, 200, "badvalue"),
        ([], 200, "not an object"),
    ],
)
def test_permanent_errors_are_not_retried(
    config: IngestionConfig,
    payload: Any,
    status: int,
    match: str,
) -> None:
    calls = 0

    def transport(url: str, headers: dict[str, str], timeout: float) -> HTTPResponse:
        nonlocal calls
        calls += 1
        return http_response(url, payload, status)

    with MediaWikiClient(config, transport=transport, sleep=lambda _: None) as client:
        with pytest.raises(IngestionError, match=match):
            client.request(action="query")
    assert calls == 1


def test_malformed_json(config: IngestionConfig) -> None:
    with MediaWikiClient(
        config,
        transport=lambda url, *_: HTTPResponse(b"not json", 200, {}, url),
        sleep=lambda _: None,
    ) as client:
        with pytest.raises(IngestionError, match="invalid JSON"):
            client.request(action="query")


def test_retry_after_is_respected(config: IngestionConfig) -> None:
    sleeps: list[float] = []
    responses = [429, 200]
    with MediaWikiClient(
        config,
        transport=lambda url, *_: http_response(url, {}, responses.pop(0), {"retry-after": "7"}),
        sleep=sleeps.append,
    ) as client:
        client.request(action="query")
    assert 7.0 in sleeps


def test_response_archive_is_idempotent(config: IngestionConfig) -> None:
    with MediaWikiClient(
        config, transport=lambda url, *_: http_response(url, {}), sleep=lambda _: None
    ) as client:
        first = client.request(action="query")
        before = first.raw_path.stat().st_mtime_ns
        second = client.request(action="query")
    assert second.retrieved_at == first.retrieved_at
    assert second.raw_path.stat().st_mtime_ns == before
    assert json.loads(second.raw_path.read_bytes()) == {}


def test_retry_backoff_is_bounded(config: IngestionConfig) -> None:
    with MediaWikiClient(replace(config, retry_max_seconds=2)) as client:
        assert client._delay(100, None) == 2
