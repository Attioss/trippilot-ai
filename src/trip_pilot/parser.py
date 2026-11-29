"""Clean source prose and retain structured listing fields and prices."""

import html
import re
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlencode

import mwparserfromhell
from bs4 import BeautifulSoup
from mwparserfromhell.nodes import Heading, Template, Text

from trip_pilot.api import APIResponse
from trip_pilot.discovery import VerifiedPage

PARSER_VERSION = "1.0.1"
LISTING_TYPES = {"see", "do", "buy", "eat", "drink", "sleep", "listing", "go", "marker"}
BOILERPLATE = {
    "pagebanner",
    "mapframe",
    "mapshape",
    "mapmask",
    "geo",
    "ispartof",
    "isin",
    "quickbar",
    "routebox",
    "related",
    "commons",
    "wikipedia",
    "wikidata",
    "outlinecity",
    "usablecity",
    "guidecity",
    "starcity",
    "outlinedistrict",
    "usabledistrict",
    "guidedistrict",
    "stardistrict",
    "stub",
    "districts discussion",
    "disambiguation",
    "defaultsort",
    "mapgroup",
    "mapgroup-end",
}
NOISE = (
    "script, style, .mw-editsection, .reference, .reflist, .references, "
    ".toc, #toc, .navbox, .metadata, .noprint, .mw-kartographer-map, "
    ".mw-kartographer-container, .thumb, figure, .gallery, .sistersitebox, "
    ".printfooter, .catlinks, .geo, .listing-map, .maplink"
)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _plain_wikitext(value: str, depth: int = 0) -> str:
    """Conservatively render source text without requiring MediaWiki HTML calls."""
    if depth > 20:
        return value
    code = mwparserfromhell.parse(value)
    for link in code.filter_wikilinks(recursive=False):
        if str(link.title).strip().lower().startswith(("file:", "image:", "category:")):
            code.replace(link, "")
    for tag in code.filter_tags(recursive=False):
        tag_name = str(tag.tag).lower()
        attributes = {str(attr.name).lower(): str(attr.value) for attr in tag.attributes}
        classes = set(attributes.get("class", "").split())
        noise_classes = {
            "navbox",
            "metadata",
            "noprint",
            "thumb",
            "gallery",
            "sistersitebox",
            "toc",
            "references",
            "reference",
            "reflist",
            "printfooter",
            "catlinks",
        }
        hidden = re.search(r"display\s*:\s*none", attributes.get("style", ""), re.IGNORECASE)
        if (
            tag_name in {"ref", "references", "gallery", "mapframe", "maplink", "script", "style"}
            or classes & noise_classes
            or hidden
        ):
            code.replace(tag, "")
        elif tag_name in {"li", "dt", "dd"} and tag.wiki_markup:
            # strip_code otherwise drops these markers and merges adjacent items.
            code.replace(tag, Text(str(tag.wiki_markup)))
        elif tag_name == "table" and tag.contents:
            rows = []
            for row in tag.contents.filter_tags(matches=lambda item: str(item.tag) == "tr"):
                cells = (
                    row.contents.filter_tags(matches=lambda item: str(item.tag) in {"td", "th"})
                    if row.contents
                    else []
                )
                rows.append(
                    " | "
                    + " | ".join(_plain_wikitext(str(cell.contents), depth + 1) for cell in cells)
                )
            code.replace(tag, Text("\n" + "\n".join(rows) + "\n"))
        elif tag_name in {"br", "hr"}:
            code.replace(tag, Text("\n"))
        elif tag.contents:
            content = _plain_wikitext(str(tag.contents), depth + 1)
            if tag_name in {"p", "div", "blockquote"}:
                content = "\n\n" + content + "\n\n"
            code.replace(tag, Text(content))
    for template in code.filter_templates(recursive=False):
        name = str(template.name).strip().lower().replace("_", " ")
        fields = {
            str(param.name).strip().lower(): str(param.value).strip() for param in template.params
        }
        positional = [value for key, value in fields.items() if key.isdigit()]
        if name in BOILERPLATE:
            replacement = ""
        elif name in LISTING_TYPES:
            replacement = ". ".join(
                value
                for key, value in fields.items()
                if value
                and key not in {"lat", "long", "wikidata", "wikipedia", "lastedit", "type", "image"}
            )
        elif name in {"huf", "ft", "eur", "usd", "gbp"}:
            replacement = " ".join(positional) + " " + name.upper()
        elif name == "unesco":
            replacement = "UNESCO World Heritage Site"
        elif name == "lang":
            replacement = fields.get("2", "")
        elif name == "rint":
            replacement = " ".join(positional[1:])
        elif name == "regionlist":
            replacement = "\n\n".join(
                value
                for key, value in fields.items()
                if re.fullmatch(r"region\d+(name|description|items)", key)
            )
        else:
            replacement = " ".join(
                positional
                + [
                    value
                    for key, value in fields.items()
                    if key in {"text", "content", "description", "name", "price"}
                ]
            )
        code.replace(template, _plain_wikitext(replacement, depth + 1))
    text = code.strip_code(normalize=True, collapse=True)
    if not re.search(r"</?[a-zA-Z]", text):
        return html.unescape(text)
    soup = BeautifulSoup(text, "html.parser")
    for node in soup.select(NOISE):
        node.decompose()
    return soup.get_text(" ")


def clean_wikitext(value: str) -> str:
    """Readable field text; original fields are retained beside this view."""
    return normalize(_plain_wikitext(value))


@dataclass
class Block:
    kind: str
    text: str


@dataclass
class Section:
    heading: str
    level: int
    path: list[str]
    anchor: str | None
    blocks: list[Block]


@dataclass
class Listing:
    kind: str
    section_path: list[str]
    fields: dict[str, str]
    raw_fields: dict[str, str]
    price: str | None
    source_wikitext: str


def parse_sections(wikitext: str) -> list[Section]:
    sections = [Section("Introduction", 0, [], None, [])]
    stack: list[tuple[int, str]] = []
    for source_section in mwparserfromhell.parse(wikitext).get_sections(
        include_lead=True, flat=True
    ):
        content = []
        for node in source_section.nodes:
            if not isinstance(node, Heading):
                content.append(str(node))
                continue
            heading = clean_wikitext(str(node.title))
            while stack and stack[-1][0] >= node.level:
                stack.pop()
            stack.append((node.level, heading))
            # No inferred URL anchors: MediaWiki anchor encoding is source-specific.
            sections.append(Section(heading, node.level, [title for _, title in stack], None, []))
        pending: list[str] = []

        def flush() -> None:
            if text := normalize(" ".join(pending)):
                sections[-1].blocks.append(Block("paragraph", text))
            pending.clear()

        for line in _plain_wikitext("".join(content)).splitlines():
            line = line.strip()
            if not line:
                flush()
            elif line.startswith(("{|", "|-", "|}", "----")):
                flush()
            elif match := re.match(r"^([*#;:!|]+)\s*(.*)", line):
                flush()
                marker, text = match.groups()
                kind = {
                    ";": "definition_term",
                    ":": "definition",
                    "!": "table_row",
                    "|": "table_row",
                }.get(marker[0], "list_item")
                if text := normalize(text.replace("||", " | ").replace("!!", " | ")):
                    sections[-1].blocks.append(Block(kind, text))
            else:
                pending.append(line)
        flush()
    return sections


def parse_listings(wikitext: str) -> list[Listing]:
    code = mwparserfromhell.parse(wikitext)
    stack: list[tuple[int, str]] = []
    listings: list[Listing] = []
    for section in code.get_sections(include_lead=True, flat=True):
        for node in section.nodes:
            if isinstance(node, Heading):
                heading = clean_wikitext(str(node.title))
                while stack and stack[-1][0] >= node.level:
                    stack.pop()
                stack.append((node.level, heading))
                continue
            templates = (
                [node]
                if isinstance(node, Template)
                else mwparserfromhell.parse(str(node)).filter_templates()
            )
            for template in templates:
                kind = str(template.name).strip().lower().replace("_", " ")
                if kind not in LISTING_TYPES:
                    continue
                raw = {
                    str(param.name).strip(): str(param.value).strip() for param in template.params
                }
                fields = {name: clean_wikitext(value) for name, value in raw.items()}
                listings.append(
                    Listing(
                        kind,
                        [title for _, title in stack],
                        fields,
                        raw,
                        fields.get("price") or None,
                        str(template),
                    )
                )
    return listings


def parse_document(
    snapshot: APIResponse,
    page: VerifiedPage,
    *,
    destination: str,
    language: str,
    license_info: dict[str, str],
    raw_path: str,
    license_raw_path: str,
) -> dict[str, Any]:
    wikitext = snapshot.payload["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]
    sections = parse_sections(wikitext)
    listings = parse_listings(wikitext)
    base = f"https://{language}.wikivoyage.org/w/index.php?"
    return {
        "schema_version": 1,
        "parser_version": PARSER_VERSION,
        "title": page.title,
        "destination": destination,
        "language": language,
        "page_kind": page.kind,
        "provenance": {
            "source": "Wikivoyage",
            "source_url": page.source_url,
            "page_id": page.page_id,
            "revision_id": page.revision_id,
            "revision_timestamp": page.revision_timestamp,
            "revision_url": base + urlencode({"oldid": page.revision_id}),
            "history_url": base + urlencode({"title": page.title, "action": "history"}),
            "retrieved_at": snapshot.retrieved_at,
            "raw_path": raw_path,
            "raw_sha256": snapshot.sha256,
            "api_request_url": snapshot.request_url,
            "license": license_info,
            "license_raw_path": license_raw_path,
            "attribution": f"{page.title} — Wikivoyage contributors; see source history for authors.",
            "transformations": "Wikitext headings and prose parsed locally; navigation/media/reference controls removed; whitespace normalized; source listing templates extracted. Prices retained as source text.",
        },
        "sections": [asdict(section) for section in sections],
        "listings": [asdict(listing) for listing in listings],
        "statistics": {
            "sections": len(sections),
            "blocks": sum(len(section.blocks) for section in sections),
            "listings": len(listings),
            "priced_listings": sum(bool(listing.price) for listing in listings),
        },
    }
