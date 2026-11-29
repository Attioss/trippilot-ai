from pathlib import Path

from conftest import SOURCE, content, page

from trip_pilot.api import APIResponse
from trip_pilot.discovery import verify_page
from trip_pilot.parser import clean_wikitext, parse_document, parse_listings, parse_sections


def test_section_order_hierarchy_and_paragraph_boundaries() -> None:
    sections = parse_sections(SOURCE)
    assert [item.heading for item in sections] == ["Introduction", "See", "Museums", "Eat"]
    assert sections[2].path == ["See", "Museums"]
    assert sections[3].path == ["Eat"]
    assert sections[0].blocks[0].text == "Budapest is on the Danube. Café prices vary."
    assert sections[0].blocks[1].text == "Second paragraph costs 1400 HUF."
    assert sections[2].level == 3


def test_listings_preserve_raw_and_clean_fields_prices_and_sections() -> None:
    listings = parse_listings(SOURCE)
    assert len(listings) == 3
    museum = listings[0]
    assert museum.section_path == ["See", "Museums"]
    assert museum.fields["name"] == "Castle Museum"
    assert museum.fields["hours"] == "Tu–Su 10:00–18:00"
    assert museum.fields["lat"] == "47.5"
    assert museum.fields["url"] == "https://example.org"
    assert museum.raw_fields["price"] == "{{HUF|3200}}; students €5"
    assert museum.price == "3200 HUF; students €5"
    assert "{{see|" in museum.source_wikitext
    assert listings[1].price == "Free entry"
    assert listings[2].price is None


def test_removes_boilerplate_and_preserves_prose_prices() -> None:
    text = " ".join(block.text for section in parse_sections(SOURCE) for block in section.blocks)
    assert "Reference noise" not in text
    assert "Image noise" not in text
    assert "pagebanner" not in text
    assert "3200 HUF" in text
    assert "Quiet rooms" in text
    assert "{{" not in text and "[[" not in text


def test_list_items_keep_boundaries() -> None:
    sections = parse_sections("==See==\n* First sight\n* Second sight\n\nParagraph.")
    assert [(block.kind, block.text) for block in sections[1].blocks] == [
        ("list_item", "First sight"),
        ("list_item", "Second sight"),
        ("paragraph", "Paragraph."),
    ]


def test_nested_templates_links_and_unicode() -> None:
    assert clean_wikitext("{{lang|hu|[[Budavár]]}} &amp; ''café''") == "Budavár & café"
    assert clean_wikitext("{{HUF|{{nowrap|1,400}}}}") == "1,400 HUF"
    assert (
        clean_wikitext("{{rint|budapest|M2}} from {{station|Deák Ferenc tér|M1}}")
        == "M2 from Deák Ferenc tér M1"
    )


def test_inline_html_preserves_nested_prices_and_removes_navigation() -> None:
    assert clean_wikitext("<small>{{HUF|500}}</small>") == "500 HUF"
    assert clean_wikitext('<div class="navbox">Navigation noise</div>Real prose.') == "Real prose."
    assert clean_wikitext('<span style="display: none">Hidden</span>Visible') == "Visible"
    sections = parse_sections("<p>First {{HUF|500}}</p><p>Second paragraph</p>")
    assert [block.text for block in sections[0].blocks] == ["First 500 HUF", "Second paragraph"]


def test_empty_document_and_no_inferred_prices() -> None:
    assert parse_listings("Ordinary text costing €5") == []
    assert parse_sections("")[0].blocks == []
    assert parse_listings("{{eat|name=No price|price=}}")[0].price is None


def test_markers_are_retained_as_travel_listings() -> None:
    listing = parse_listings("==Get in==\n{{marker|type=go|name=Station|lat=47.5|long=19.1}}")[0]
    assert listing.kind == "marker"
    assert listing.fields["type"] == "go"
    assert listing.section_path == ["Get in"]


def test_document_provenance_and_statistics() -> None:
    snapshot = APIResponse(
        content(),
        Path("raw/api/test.json"),
        "2026-11-28T12:00:00+00:00",
        "abc",
        "https://en.wikivoyage.org/w/api.php?revids=10",
    )
    document = parse_document(
        snapshot,
        verify_page(page(), "destination"),
        destination="Budapest",
        language="en",
        license_info={"name": "CC BY-SA", "url": "https://creativecommons.org/licenses/by-sa/4.0/"},
        raw_path="raw/api/test.json",
        license_raw_path="raw/api/license.json",
    )
    provenance = document["provenance"]
    assert provenance["revision_id"] == 10
    assert "oldid=10" in provenance["revision_url"]
    assert "action=history" in provenance["history_url"]
    assert "Wikivoyage contributors" in provenance["attribution"]
    assert provenance["retrieved_at"] == snapshot.retrieved_at
    assert provenance["raw_sha256"] == "abc"
    assert document["statistics"]["listings"] == 3
    assert document["statistics"]["priced_listings"] == 2
