from dataclasses import replace

import pytest
from conftest import http_response

from trip_pilot.api import IngestionError, MediaWikiClient
from trip_pilot.config import IngestionConfig
from trip_pilot.parser import parse_sections


def test_table_prices_and_definition_boundaries() -> None:
    source = "==Buy==\n;Ticket\n:Full fare\n\n{| class=wikitable\n! Type !! Price\n|-\n| Adult || {{HUF|500}}\n|}"
    blocks = parse_sections(source)[1].blocks
    assert any(block.kind == "definition_term" and block.text == "Ticket" for block in blocks)
    assert any(block.kind == "definition" and block.text == "Full fare" for block in blocks)
    assert any(
        block.kind == "table_row" and "Adult" in block.text and "500 HUF" in block.text
        for block in blocks
    )


def test_long_retry_after_stops_without_retrying_early(config: IngestionConfig) -> None:
    sleeps: list[float] = []
    calls = 0

    def transport(url: str, *_: object):
        nonlocal calls
        calls += 1
        return http_response(url, {}, 429, {"retry-after": "120"})

    with MediaWikiClient(
        replace(config, retry_max_seconds=10),
        transport=transport,
        sleep=sleeps.append,
    ) as client:
        with pytest.raises(IngestionError, match="stopping"):
            client.request(action="query")
        with pytest.raises(IngestionError, match="cooldown"):
            client.request(action="query", titles="Another page")
    assert sleeps == [0.0]
    assert calls == 1
