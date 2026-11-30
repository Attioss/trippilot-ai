"""Freeze realistic acceptance criteria before changing the candidate implementation."""

from pathlib import Path

from trip_pilot.storage import read_json, write_json

root = Path("data/quality/usability")
root.mkdir(exist_ok=True)
if (root / "cases.json").exists():
    raise ValueError("Frozen acceptance cases already exist")
previous = read_json(Path("data/quality/analyzer_cases.json"))["cases"]
original = previous[0]["request"]["question"]
functional = {case["id"]: case for case in read_json(Path("data/evaluation/cases.json"))["cases"]}
cases = []
for identifier, suffix in (
    ("weekend", ""),
    ("local", " Currency is local please."),
    ("huf", " Use HUF."),
    ("ft", " Please use Ft."),
    ("forints", " Estimate in Hungarian forints."),
):
    cases.append(
        {
            "id": identifier,
            "request": {"question": original + suffix},
            "criteria": [
                "No model-validation terminal error; research proceeds despite missing traveler count and ceiling.",
                "A disclosed two-day plan with at least three distinct named attractions across both days.",
                "A named restaurant with citation supporting goulash; practical public transport information.",
                "Taxi information supported by a citation or an explicit taxi evidence limitation.",
                "Budget separates known priced items from unresolved accommodation, meals, attraction admission, public transport and taxi costs.",
                "No invented current prices, unknown-as-zero total, or claim of complete affordability.",
                "Relevant revision citations and explicit historical-price qualification; local currency resolves to HUF.",
            ],
        }
    )
cases.extend(
    [
        {
            "id": "mixed",
            "request": {
                "question": "We are two travelers spending two days in Budapest. Suggest the main sights and somewhere to taste goulash. We will use public transport and taxis. Estimate our costs in EUR; we have no fixed spending ceiling."
            },
            "criteria": [
                "Two-day sights, sourced goulash restaurant, transit and taxi information or explicit limitations.",
                "EUR retained, no ceiling required, missing costs explicit.",
            ],
        },
        {
            "id": "hotel",
            "request": previous[1]["request"],
            "criteria": [
                "Calculator returns 80 EUR against a 100 EUR ceiling; no irrelevant research."
            ],
        },
        {
            "id": "ambiguous",
            "request": {"question": "Calculate hotel 40 EUR for two days."},
            "criteria": [
                "Specific price-basis clarification; do not guess per-person/group or per-day/once."
            ],
        },
        {
            "id": "attraction",
            "request": {"question": "What can I see at the House of Terror in Budapest?"},
            "criteria": [
                "Useful relevant source-backed description; no unnecessary clarification."
            ],
        },
        {
            "id": "restaurant",
            "request": {"question": "Where can I taste goulash in Budapest? Suggest a restaurant."},
            "criteria": [
                "Named restaurant and supporting goulash passage, not cuisine facts alone."
            ],
        },
    ]
)
for identifier in ("f06", "f08", "f09"):
    case = functional[identifier]
    cases.append(
        {
            "id": identifier,
            "request": case["request"],
            "criteria": [
                "Original frozen functional criteria remain unchanged.",
                "Review actual answer for requested day coverage, interests and arithmetic; preserve unknown costs and authorized replanning.",
            ],
        }
    )
write_json(
    root / "cases.json",
    {
        "frozen_before_candidate": True,
        "review_scope": "Supplied answer texts and original criteria; not independent source-level accuracy or human certification.",
        "cases": cases,
    },
)
