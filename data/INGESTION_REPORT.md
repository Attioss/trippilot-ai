# Budapest Phase 1 ingestion report

Validation completed at **2026-11-28 23:08:09 UTC** (2026-11-29 in Budapest). All Python commands, dependency operations and tests ran in the existing Docker `app` container as `vscode`, using `uv`. Docker infrastructure was not changed. No commit or push was made.

## Observed corpus

The official English Wikivoyage MediaWiki API verified the Budapest destination page and **20 travel-district pages** through their canonical titles, IDs, revisions and `Category:District articles` membership. No district titles were hardcoded. The complete discovered set was verified before downloading revision content.

| Measure | Actual result |
| --- | ---: |
| Verified and processed documents | 21 |
| Source sections, including lead sections | 661 |
| Text blocks | 2,868 |
| Listing and inline marker records | 2,193 |
| Records with explicit nonempty price text | 914 |
| Original API JSON responses archived | 24 |
| Original API JSON bytes, excluding sidecar metadata | 1,396,942 |
| Structured document JSON bytes | 5,719,931 |
| Remaining ingestion errors | 0 |

The 24 original responses comprise 21 revision-source snapshots and three discovery/license responses. Listing counts include inline markers and may include the same venue on different pages. They are not counts of unique establishments.

The source license API returned **Creative Commons Attribution-Share Alike 4.0**, with [this license URL](https://creativecommons.org/licenses/by-sa/4.0/deed.en). Every document preserves this license, contributor attribution, its source and revision URLs, page history, revision timestamp, retrieval timestamp and raw checksum.

## Discovered documents

| Document | Revision | Sections | Blocks | Listings | With price |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Budapest](processed/en/4964.json) | 5443464 | 74 | 442 | 104 | 10 |
| [Angyalföld](processed/en/178701.json) | 5396078 | 40 | 125 | 93 | 45 |
| [Aquincum](processed/en/171893.json) | 5434258 | 25 | 171 | 144 | 88 |
| [Belváros](processed/en/133863.json) | 5434259 | 50 | 141 | 122 | 36 |
| [Budavár](processed/en/132758.json) | 5434260 | 25 | 99 | 85 | 37 |
| [Csepel](processed/en/177454.json) | 5396085 | 21 | 105 | 97 | 61 |
| [East Pest](processed/en/4968.json) | 5434261 | 30 | 222 | 189 | 86 |
| [Erzsébetváros](processed/en/137316.json) | 5396087 | 37 | 84 | 68 | 17 |
| [Ferencváros](processed/en/172292.json) | 5434262 | 22 | 71 | 67 | 24 |
| [Hegyvidék](processed/en/132759.json) | 5434265 | 30 | 86 | 77 | 25 |
| [Józsefváros](processed/en/172296.json) | 5434267 | 30 | 90 | 83 | 27 |
| [Kőbánya](processed/en/178471.json) | 5396093 | 26 | 121 | 113 | 59 |
| [North Buda](processed/en/178702.json) | 5434270 | 32 | 71 | 64 | 32 |
| [North Pest](processed/en/137448.json) | 5396095 | 33 | 95 | 65 | 5 |
| [South Buda](processed/en/134005.json) | 5440252 | 28 | 128 | 120 | 22 |
| [South Pest](processed/en/170383.json) | 5396098 | 19 | 123 | 80 | 33 |
| [Terézváros](processed/en/178732.json) | 5396099 | 27 | 81 | 74 | 29 |
| [Városliget](processed/en/182398.json) | 5396100 | 27 | 106 | 95 | 59 |
| [Víziváros](processed/en/182355.json) | 5434274 | 32 | 199 | 168 | 66 |
| [Zugló](processed/en/172664.json) | 5434275 | 24 | 118 | 110 | 54 |
| [Óbuda](processed/en/134301.json) | 5434276 | 29 | 190 | 175 | 99 |

## Verification

| Check | Actual result |
| --- | --- |
| `uv run pytest -q` | **65 passed in 0.64s**, no warnings |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check src tests` | 16 files already formatted |
| `uv run mypy src` | No issues in 9 source files |
| `uv sync --locked` | Succeeded; 19 packages checked |
| Editor diagnostics | No errors found in source and tests |
| Final live ingestion rerun | 21 reused, 21 unchanged, 0 downloaded, 0 written, 0 errors |
| Processed SHA-256 and modification-time comparison | All 21 unchanged across the final rerun |
| Archived response checksums | All 24 validated |
| Document page/revision IDs and revision timestamps | All 21 matched their raw snapshots |

Commands used the prefix `docker compose exec -T -u vscode app`. The tests cover downloader requests and response preservation, timeouts/retries, API and HTTP errors, Retry-After cooldowns, paginated discovery and bounds, missing pages, Unicode, heading paths, paragraph/list/definition/table boundaries, nested price templates, listing fields, provenance, changed revisions, partial failures, cache corruption/repair and idempotence. All unit tests use synthetic fixtures and mocked HTTP responses.

During the first live run, source rate limiting left four pages pending after 17 successful downloads. Increasing request spacing to five seconds and resuming from existing snapshots completed all pages. A long Retry-After now blocks subsequent requests from the same client until its cooldown expires. The parser was finalized as version `1.0.1`; all processed documents were regenerated from cached source snapshots before the final idempotence check.

Machine-readable evidence: [final ingestion manifest](processed/manifests/en-142f41284e5517e5.json), [discovery manifest](raw/discovery/en-142f41284e5517e5.json), and [corpus validation](validation.json).

## Implementation files

- [Contributor instructions](../AGENTS.md), [project specification](../PROJECT_SPEC.md), [README](../README.md) and [configuration](../ingestion.toml).
- [Package initialization](../src/trip_pilot/__init__.py), [CLI](../src/trip_pilot/__main__.py), [configuration loader](../src/trip_pilot/config.py), [API client](../src/trip_pilot/api.py), [discovery](../src/trip_pilot/discovery.py), [downloader](../src/trip_pilot/downloader.py), [parser](../src/trip_pilot/parser.py), [storage](../src/trip_pilot/storage.py) and [ingestion orchestration](../src/trip_pilot/ingestion.py).
- [Synthetic fixtures](../tests/conftest.py) and tests for [API behavior](../tests/test_api.py), [configuration](../tests/test_config.py), [discovery](../tests/test_discovery.py), [ingestion](../tests/test_ingestion.py), [parsing](../tests/test_parser.py) and [additional edge cases](../tests/test_additional_cases.py).
- Updated [project dependencies and tooling](../pyproject.toml) and [uv lockfile](../uv.lock).
- Generated [raw API responses](raw/api/), [snapshot indexes](raw/snapshots/en/), [discovery evidence](raw/discovery/), [structured documents](processed/en/) and [run manifest](processed/manifests/).

## Limits

Prices, opening hours and transport information are source claims and may be stale; price strings are not currency-normalized or independently verified. Unknown MediaWiki templates may lose presentation or generated text during local cleaning; original source and listing templates remain available. District classification is configurable, but English Budapest is the only live-tested destination. Contributor attribution links to source history rather than downloading individual author lists. Media and external linked sources are not downloaded. Old processed files are retained after upstream removal; use the latest manifest as the corpus inventory. Run only one ingestion process per data directory. Configure an operator contact in the user agent before regular automated use.

Embeddings, vector search, LangGraph, Streamlit and travel-plan generation remain outside Phase 1.
