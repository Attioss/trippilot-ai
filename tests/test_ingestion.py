import pytest
from conftest import FakeWiki, content, http_response, page

from trip_pilot.api import IngestionError, MediaWikiClient
from trip_pilot.config import IngestionConfig
from trip_pilot.discovery import verify_page
from trip_pilot.downloader import download_page, validate_snapshot
from trip_pilot.ingestion import ingest
from trip_pilot.storage import read_json


def test_ingestion_is_idempotent_and_retains_provenance(config: IngestionConfig) -> None:
    wiki = FakeWiki()
    with MediaWikiClient(config, transport=wiki, sleep=lambda _: None) as client:
        first = ingest(client, "Budapest")
        output = config.data_dir / first["documents"][0]["path"]
        before = output.stat().st_mtime_ns
        second = ingest(client, "Budapest")
    assert first["downloaded"] == first["written"] == 2
    assert second["downloaded"] == second["written"] == 0
    assert second["reused"] == second["unchanged"] == 2
    assert output.stat().st_mtime_ns == before
    assert not second["errors"]
    assert second["listings"] == 6
    document = read_json(output)
    assert (config.data_dir / document["provenance"]["raw_path"]).exists()
    assert document["provenance"]["license"]["name"].endswith("4.0")
    content_requests = [i for i, call in enumerate(wiki.calls) if "revids" in call]
    assert len(content_requests) == 2
    assert content_requests[0] >= 3  # Discovery and license happen first.


@pytest.mark.parametrize(
    "damage",
    ["missing_processed", "corrupt_processed", "missing_raw", "corrupt_raw", "corrupt_index"],
)
def test_rerun_repairs_local_data(config: IngestionConfig, damage: str) -> None:
    wiki = FakeWiki()
    with MediaWikiClient(config, transport=wiki, sleep=lambda _: None) as client:
        first = ingest(client, "Budapest")
        output = config.data_dir / first["documents"][0]["path"]
        document = read_json(output)
        raw = config.data_dir / document["provenance"]["raw_path"]
        if damage == "missing_processed":
            output.unlink()
        elif damage == "corrupt_processed":
            output.write_text("not JSON")
        elif damage == "missing_raw":
            raw.unlink()
        elif damage == "corrupt_raw":
            raw.write_text("{}")
        else:
            (config.data_dir / "raw" / "snapshots" / "en" / "1-10.json").write_text("[]")
        second = ingest(client, "Budapest")
    assert not second["errors"]
    assert read_json(output)["provenance"]["revision_id"] == 10
    assert read_json(raw)["query"]["pages"][0]["pageid"] == 1
    assert second["downloaded"] == (
        1 if damage in {"missing_raw", "corrupt_raw", "corrupt_index"} else 0
    )


def test_new_revision_replaces_processed_and_retains_old_raw(config: IngestionConfig) -> None:
    wiki = FakeWiki()
    with MediaWikiClient(config, transport=wiki, sleep=lambda _: None) as client:
        first = ingest(client, "Budapest")
        path = config.data_dir / first["documents"][0]["path"]
        old_raw = config.data_dir / read_json(path)["provenance"]["raw_path"]
        wiki.root_revision = 11
        second = ingest(client, "Budapest")
    assert second["downloaded"] == second["written"] == 1
    assert second["unchanged"] == 1
    assert read_json(path)["provenance"]["revision_id"] == 11
    assert old_raw.exists()


def test_partial_failure_is_recorded_and_successes_are_preserved(config: IngestionConfig) -> None:
    wiki = FakeWiki()
    wiki.bad_revision = 20
    with MediaWikiClient(config, transport=wiki, sleep=lambda _: None) as client:
        report = ingest(client, "Budapest")
    assert report["successful_pages"] == 1
    assert report["errors"][0]["title"] == "Budapest/Budavár"
    assert "missingrev" in report["errors"][0]["error"]
    assert (config.data_dir / report["report_path"]).exists()
    assert (config.data_dir / report["documents"][0]["path"]).exists()


@pytest.mark.parametrize("payload", [content(2), content(revision_id=11), content(source="")])
def test_mismatched_or_empty_snapshots_are_rejected(payload: dict) -> None:
    with pytest.raises(IngestionError):
        validate_snapshot(payload, verify_page(page(), "destination"))


def test_invalid_snapshot_is_never_cached(config: IngestionConfig) -> None:
    with MediaWikiClient(
        config,
        transport=lambda url, *_: http_response(url, content(revision_id=99)),
        sleep=lambda _: None,
    ) as client:
        with pytest.raises(IngestionError, match="mismatch"):
            download_page(client, verify_page(page(), "destination"))
    assert not list((config.data_dir / "raw" / "snapshots").glob("**/*.json"))
