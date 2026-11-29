"""Load only current manifest-listed documents; stale directory entries are ignored."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from trip_pilot.rag.config import RetrievalError
from trip_pilot.storage import digest, read_json


@dataclass(frozen=True)
class Corpus:
    documents: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    manifests: list[str]


def load_corpus(data_dir: Path, destinations: tuple[str, ...]) -> Corpus:
    documents: dict[tuple[str, int], dict[str, Any]] = {}
    sources: dict[tuple[str, int], dict[str, Any]] = {}
    manifests: list[str] = []
    found: set[str] = set()
    try:
        for manifest_path in sorted((data_dir / "processed" / "manifests").glob("*.json")):
            manifest = read_json(manifest_path)
            destination = manifest.get("destination")
            if destination not in destinations:
                continue
            if destination in found:
                raise RetrievalError(f"Multiple current manifests for destination {destination}")
            found.add(destination)
            records = manifest.get("documents", [])
            if (
                manifest.get("errors")
                or not records
                or manifest.get("verified_pages") != len(records)
            ):
                raise RetrievalError(
                    f"Incomplete ingestion manifest: {manifest_path}; rerun ingestion"
                )
            manifests.append(str(manifest_path.relative_to(data_dir)))
            for record in records:
                path = (data_dir / record["path"]).resolve()
                if not path.is_relative_to((data_dir / "processed").resolve()):
                    raise RetrievalError("Manifest document path escapes processed directory")
                document = read_json(path)
                provenance = document["provenance"]
                if (
                    document.get("schema_version") != 1
                    or not isinstance(document.get("sections"), list)
                    or not isinstance(document.get("listings"), list)
                ):
                    raise RetrievalError(f"Unsupported document schema: {path}")
                if (
                    document["destination"] != destination
                    or document["title"] != record["title"]
                    or provenance["page_id"] != record["page_id"]
                    or provenance["revision_id"] != record["revision_id"]
                ):
                    raise RetrievalError(
                        f"Manifest/document identity mismatch: {path}; rerun ingestion"
                    )
                for required in (
                    "source_url",
                    "revision_url",
                    "revision_id",
                    "license",
                    "attribution",
                ):
                    if not provenance.get(required):
                        raise RetrievalError(f"Missing provenance {required}: {path}")
                key = (document["language"], provenance["page_id"])
                source = {
                    "path": record["path"],
                    "sha256": digest(path.read_bytes()),
                    "destination": destination,
                    "page_id": provenance["page_id"],
                    "revision_id": provenance["revision_id"],
                }
                if key in sources and sources[key] != source:
                    raise RetrievalError(f"Conflicting current document versions: {path}")
                document["document_path"] = record["path"]
                documents[key], sources[key] = document, source
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RetrievalError(f"Cannot load current corpus: {exc}") from exc
    if missing := set(destinations) - found:
        raise RetrievalError(f"No ingestion manifest for destinations: {sorted(missing)}")
    return Corpus(
        [documents[key] for key in sorted(documents)],
        [sources[key] for key in sorted(sources)],
        manifests,
    )
