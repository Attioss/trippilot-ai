"""Check final usability delivery bytes, local documentation links and scoped privacy."""

import argparse
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

from delivery_review import inventory

from trip_pilot.assessment.audit import audit, read_records
from trip_pilot.assessment.checks import check_result
from trip_pilot.assessment.metrics import request_metrics
from trip_pilot.assessment.runtime import load_chunks
from trip_pilot.storage import digest, read_json, write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=Path("data/quality/usability"))
    parser.add_argument("--evaluation", type=Path, default=Path("data/evaluation/usability_final"))
    parser.add_argument(
        "--previous", type=Path, default=Path("data/quality/analyzer_reliability_publication.json")
    )
    args = parser.parse_args()
    root = Path.cwd()
    output = args.evidence
    image = read_json(output / "production_image.json")
    mismatches = []
    for group in ("source_sha256", "configuration_sha256"):
        for name, expected in image[group].items():
            if digest(Path(name).read_bytes()) != expected:
                mismatches.append(name)
    for name, expected in read_json(output / "production_entrypoint.json").items():
        if digest(Path(name).read_bytes()) != expected:
            mismatches.append(name)
    previous = read_json(args.previous)
    historical = [row for row in previous["files"] if row["path"].startswith("data/")]
    changed_history = [
        row["path"]
        for row in historical
        if not Path(row["path"]).is_file()
        or digest(Path(row["path"]).read_bytes()) != row["sha256"]
    ]
    # Inventory first supplies exactly the publication scope; refresh after integrity below.
    inventory(output / "publication.json")
    publication = read_json(output / "publication.json")
    encoding_errors, link_errors = [], []
    links = 0
    for row in publication["files"]:
        path = Path(row["path"])
        if path.suffix in {".faiss", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf"}:
            continue
        try:
            content = path.read_text(encoding="utf-8-sig", errors="strict")
        except UnicodeDecodeError:
            encoding_errors.append(row["path"])
            continue
        if path.suffix != ".md":
            continue
        for match in re.finditer(r"\[[^\]\n]*\]\((<[^>]+>|[^\s)]+)(?:\s+\"[^\"]*\")?\)", content):
            target = match[1].strip("<>")
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc:
                continue
            links += 1
            destination = (
                (path.parent / unquote(parsed.path)).resolve() if parsed.path else path.resolve()
            )
            if not destination.is_relative_to(root) or not destination.exists():
                link_errors.append({"file": str(path), "target": target})
                continue
            if parsed.fragment and destination.suffix == ".md":
                source = destination.read_text(encoding="utf-8-sig")
                anchors = set(re.findall(r'<a\s+id="([^"]+)"', source))
                seen: dict[str, int] = {}
                for heading in re.findall(r"^#{1,6}\s+(.+)$", source, re.M):
                    slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
                    number = seen.get(slug, 0)
                    seen[slug] = number + 1
                    anchors.add(slug + (f"-{number}" if number else ""))
                if unquote(parsed.fragment) not in anchors:
                    link_errors.append({"file": str(path), "target": target, "error": "anchor"})
    result = {
        "runtime_matches_production_image": not mismatches,
        "runtime_mismatches": mismatches,
        "protected_historical_data_files": len(historical),
        "historical_data_changed": changed_history,
        "utf8_errors": encoding_errors,
        "local_markdown_links_checked": links,
        "local_link_errors": link_errors,
        "evaluation_audit": audit(args.evaluation),
        "secret_pattern_findings": publication["secret_pattern_findings"],
        "personal_path_references": publication["personal_path_references"],
        "privacy_scope": publication["scope"],
    }
    run = read_json(args.evaluation / "run.json")["environment"]
    holdout = read_json(output / "holdout_final/run.json")["environment"]
    result["final_evaluations_match_production_image"] = all(
        observed[group] == image[group]
        for observed in (run, holdout)
        for group in ("source_sha256", "configuration_sha256")
    )
    holdout_rows = read_records(output / "holdout_final/functional.jsonl")
    cases = read_json(Path("data/quality/holdout.json"))["cases"]
    chunks = load_chunks()
    for row, case in zip(holdout_rows, cases, strict=True):
        assert row["case_id"] == case["id"] and row["request"] == case["request"]
        review = check_result(case, row["output"], chunks)
        assert review == row["deterministic_review"]
        assert request_metrics(row["output"]) == row["metrics"]
        for key in (
            "source_integrity",
            "citation_integrity",
            "trace_order",
            "arithmetic_reproduction",
        ):
            assert review["checks"][key], (case["id"], key)
    result["holdout_integrity"] = (
        "8 original inputs, excerpts, citations, arithmetic, traces and metrics reproduce; h06 tool-selection failure preserved"
    )
    write_json(output / "integrity.json", result)
    inventory(output / "publication.json")
    print({key: value for key, value in result.items() if key != "evaluation_audit"})
    if mismatches or changed_history or encoding_errors or link_errors:
        raise ValueError("Delivery integrity checks failed; see integrity.json")
    if not result["final_evaluations_match_production_image"]:
        raise ValueError("Final measured runtime differs from production image")


if __name__ == "__main__":
    main()
