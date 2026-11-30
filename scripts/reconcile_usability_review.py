"""Reconcile supplied-answer reviews without rewriting original evaluation evidence."""

from collections import Counter
from pathlib import Path

from trip_pilot.storage import read_json, write_json


def main() -> None:
    root = Path("data/quality/usability")
    original = read_json(root / "acceptance_review.json")
    notes = read_json(root / "acceptance_quality_notes.json")
    findings = {row["id"]: {**row, "review": "partial"} for row in notes["partial_cases"]}
    findings.update({row["id"]: row for row in notes["other_case_findings"]})
    rows = []
    for row in original["cases"]:
        finding = findings[row["id"]]
        rows.append(
            {
                **row,
                "historical_basic_coverage_verdict": row["provisional_review"],
                "provisional_review": finding["review"],
                "review": finding["finding"],
            }
        )
    write_json(
        root / "acceptance_reconciled.json",
        {
            "scope": notes["scope"],
            "supersedes_for_current_answer_quality": "acceptance_review.json",
            "original_evidence_preserved": True,
            "counts": dict(Counter(row["provisional_review"] for row in rows)),
            "cases": rows,
            "limitations": notes["limitations"],
        },
    )
    path = Path("docs/USABILITY_ACCEPTANCE.md")
    text = (
        "# Realistic acceptance questions and actual answers\n\n"
        "The [questions and criteria](../data/quality/usability/cases.json) were frozen before "
        "candidate changes. Answers below are verbatim real inference on Qwen3 8B using the "
        "original GPU service. A subsequent type annotation and more specific missing-detail "
        "wording do not alter model decisions; production browser validation and final "
        "evaluations test the final runtime. Workflow status is separate from answer quality. "
        "Reviews assess supplied answer texts and criteria, not independently verified "
        "source-level accuracy or human certification.\n\n"
    )
    notice = (
        "The reconciled supplied-answer review is **9 pass / 4 partial / 0 fail**. "
        "The initial all-pass basic coverage review remains historical evidence; it did not "
        "resolve individual citation accuracy. The four partials (weekend, local, ft, f08) "
        "are retained from [quality notes](../data/quality/usability/acceptance_quality_notes.json). "
        "The [reconciled JSON](../data/quality/usability/acceptance_reconciled.json) records "
        "each original answer, verdict and limitation.\n\n"
    )
    text += notice
    for row in rows:
        text += (
            f"## {row['id']}\n\n**Question:** {row['question']}\n\n"
            f"**Review:** provisional {row['provisional_review']}. {row['review']}\n\n"
            f"**Measured:** {row['backend_seconds']:.3f} s backend; "
            f"{row['llm_calls']} model calls; workflow `{row['workflow_status']}`.\n\n"
            f"[Raw response, citations and trace](../data/quality/usability/acceptance_release/{row['id']}.json).\n\n"
            f"{row['actual_final_answer']}\n\n"
        )
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
