"""Build an owner review packet and inspect eligible repository files, without inference."""

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any

from trip_pilot.assessment.audit import audit, read_records
from trip_pilot.storage import digest, read_json, write_json

ROOT = Path.cwd()


def cell(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    # Raw outputs remain literal inside this Markdown table, including source HTML.
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("|", "&#124;")
        .replace("\n", "<br>")
    )


def functional_packet(
    profile: str = "optimized_final",
    reviews_path: Path = Path("data/evaluation/functional_reviews.json"),
    output_dir: Path = Path("data/delivery"),
    markdown: Path = Path("docs/FUNCTIONAL_REVIEW.md"),
) -> None:
    suite = read_json(ROOT / "data/evaluation/cases.json")
    reviews = read_json(ROOT / reviews_path)
    decisions = {row["case_id"]: row for row in reviews["profiles"][profile]["cases"]}
    records = {
        row["case_id"]: row
        for row in read_records(ROOT / "data/evaluation" / profile / "functional.jsonl")
    }
    rows = []
    packet = []
    for case in suite["cases"]:
        output = records[case["id"]]["output"]
        review = decisions[case["id"]]
        evidence = [
            {
                "id": citation["evidence_id"],
                "quote": citation["quote"],
                "sources": [
                    {
                        key: source.get(key)
                        for key in (
                            "page_title",
                            "revision_id",
                            "revision_url",
                            "source_url",
                            "license",
                        )
                    }
                    for source in citation["sources"]
                ],
            }
            for citation in output["response"].get("citations", [])
        ]
        record = {
            "id": case["id"],
            "question": case["request"]["question"],
            "original_acceptance": {"expected": case["expected"], "review": case["review"]},
            "actual_final_answer": output["final_answer"],
            "budget": output["response"].get("budget"),
            "evidence": evidence,
            "workflow_status": output["status"],
            "provisional_verdict": review["outcome"],
            "explanation": review["explanation"],
            "independent_human_review": False,
        }
        packet.append(record)
        evidence_text = (
            "<br>".join(
                f"`{item['id']}`: "
                + "; ".join(
                    f"[{cell(source['page_title'])}, revision {source['revision_id']}]({source['revision_url']})"
                    for source in item["sources"]
                )
                for item in evidence
            )
            or "No citations; see exact tool/status output."
        )
        rows.append(
            "| "
            + " | ".join(
                [
                    case["id"],
                    cell(record["question"]),
                    cell(record["original_acceptance"]),
                    cell(output["final_answer"]),
                    evidence_text,
                    cell(f"{review['outcome']} ({output['status']}): {review['explanation']}"),
                ]
            )
            + " |"
        )
    header = (
        "# Functional owner-review packet\n\n"
        "All 15 questions, unchanged original acceptance criteria, and **verbatim final answers** "
        "come from the frozen suite and corrected final raw run. Long answers expand this table; "
        "nothing is replaced with a more successful answer. Evidence links are revision-specific. "
        "Verdicts are provisional coding-assistant inspections, not independently validated accuracy. "
        "Owner review/sign-off is pending. Workflow status is shown separately.\n\n"
        f"The [JSON packet](../{output_dir.as_posix()}/functional_review.json) also includes exact structured "
        f"budget results and full evidence quotes; [raw execution](../data/evaluation/{profile}/functional.jsonl) "
        "contains all tool results and traces. Criteria were not revised after execution.\n\n"
        "| Case | Question | Original acceptance criteria | Actual final response | Relevant evidence | Provisional verdict and limitation |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
    )
    (ROOT / markdown).write_text(header + "\n".join(rows) + "\n", encoding="utf-8")
    write_json(
        ROOT / output_dir / "functional_review.json",
        {
            "suite_sha256": digest((ROOT / "data/evaluation/cases.json").read_bytes()),
            "functional_sha256": digest(
                (ROOT / "data/evaluation" / profile / "functional.jsonl").read_bytes()
            ),
            "cases": packet,
        },
    )


def inventory(output: Path = Path("data/delivery/repository_inventory.json")) -> None:
    ignored = {
        ".git",
        ".venv",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".delivery-staging",
        "models",
        "production",
        "htmlcov",
    }
    active = read_json(ROOT / "data/index/manifest.json")["fingerprint"]
    paths = []
    for directory, dirs, names in os.walk(ROOT):
        relative = Path(directory).relative_to(ROOT)
        dirs[:] = [name for name in dirs if name not in ignored]
        if relative == Path("data/index/generations"):
            dirs[:] = [name for name in dirs if name == active]
        if relative == Path("data/delivery"):
            names = [
                name
                for name in names
                if name not in {"repository_inventory.json", "integrity.json"}
            ]
        for name in names:
            if Path(directory) / name == ROOT / output:
                continue
            if name == ".env" or name.endswith((".pyc", ".pyo")) or name == ".coverage":
                continue
            paths.append(Path(directory) / name)
    patterns = {
        "private_key": r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        "github_token": r"\bgh[pousr]_[A-Za-z0-9]{30,}\b",
        "hf_token": r"\bhf_[A-Za-z0-9]{30,}\b",
        "aws_key": r"\bAKIA[A-Z0-9]{16}\b",
    }
    findings, records = [], []
    personal_refs = []
    for path in sorted(paths):
        content = path.read_bytes()
        relative_path = path.relative_to(ROOT).as_posix()
        records.append({"path": relative_path, "bytes": len(content), "sha256": digest(content)})
        if path.suffix != ".faiss":
            text = content.decode("utf-8", errors="replace")
            for label, pattern in patterns.items():
                if re.search(pattern, text):
                    findings.append({"path": relative_path, "pattern": label})
            if re.search(
                r"C:[/\\]Users[/\\][A-Za-z0-9_. -]+[/\\]|/home/(?!vscode/)[A-Za-z0-9_.-]+/", text
            ):
                personal_refs.append(relative_path)
    write_json(
        ROOT / output,
        {
            "files": records,
            "file_count": len(records),
            "total_bytes": sum(row["bytes"] for row in records),
            "largest_files": sorted(records, key=lambda row: row["bytes"], reverse=True)[:15],
            "secret_pattern_findings": findings,
            "personal_path_references": personal_refs,
            "scope": "Eligible delivery files only; narrow token/private-key patterns, not a comprehensive secret or privacy audit. Public source venue contacts are intentional.",
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quality", action="store_true", help="Write Phase 9 outputs separately")
    args = parser.parse_args()
    output_dir = Path("data/quality" if args.quality else "data/delivery")
    if args.quality:
        functional_packet(
            "quality_final",
            output_dir / "functional_reviews.json",
            output_dir,
            Path("docs/QUALITY_FUNCTIONAL_REVIEW.md"),
        )
    else:
        functional_packet()
    audits = {
        name: audit(ROOT / "data/evaluation" / name)
        for name in ("baseline", "optimized", "optimized_final")
    }
    for name, original in (
        ("baseline", "baseline_integrity.json"),
        ("optimized", "optimized_trial_integrity.json"),
        ("optimized_final", "optimized_final_integrity.json"),
    ):
        if (
            audits[name]["raw_sha256"]
            != read_json(ROOT / "data/evaluation" / original)["raw_sha256"]
        ):
            raise ValueError(f"Preserved assessment bytes changed: {name}")
    if args.quality:
        audits["quality_final"] = audit(ROOT / "data/evaluation/quality_final")
    write_json(ROOT / output_dir / "integrity.json", audits)
    inventory(output_dir / "repository_inventory.json")
    print("Generated owner review packet; preserved runs pass integrity checks.")


if __name__ == "__main__":
    main()
