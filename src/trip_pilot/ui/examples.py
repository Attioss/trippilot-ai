"""Example user requests only. No synthetic results or prerecorded backend responses."""

from typing import NotRequired, TypedDict


class Example(TypedDict):
    id: str
    label: str
    path: str
    icon: str
    question: str
    constraints: NotRequired[list[str]]
    allow_drop_optional: NotRequired[bool]


EXAMPLES: tuple[Example, ...] = (
    {
        "id": "museum",
        "label": "Find Hungarian masterpieces",
        "path": "Knowledge retrieval",
        "icon": "🖼️",
        "question": "Which museum in Budapest has Hungarian paintings and fine art?",
    },
    {
        "id": "budget",
        "label": "Calculate my travel costs",
        "path": "Deterministic budget tool",
        "icon": "💶",
        "question": "Calculate only these assumed costs for 2 travelers for 3 days: hotel 40 EUR per group per day; meals 10-15 EUR per person per day. Budget 300 EUR. No research is needed.",
    },
    {
        "id": "itinerary",
        "label": "Two days of art & archaeology",
        "path": "Planning + both tools",
        "icon": "🗺️",
        "question": "Suggest a 2-day Budapest itinerary for 2 travelers with Hungarian paintings and Roman archaeology in Aquincum. Retrieve both topics and calculate assumed hotel 40 EUR per group per day and meals 15 EUR per person per day against a 200 EUR budget. Keep unresolved admission costs unknown.",
    },
    {
        "id": "free",
        "label": "Explore Margaret Island",
        "path": "Free-admission constraints",
        "icon": "🌿",
        "question": "Suggest outdoor attractions on Margaret Island in Budapest with free admission.",
        "constraints": ["free admission"],
    },
    {
        "id": "replan",
        "label": "Trim optional costs",
        "path": "Budget validation + replanning",
        "icon": "🔀",
        "question": "Calculate all these assumed costs initially for 2 travelers for 2 days: hotel 40 EUR per group per day; meals 15 EUR per person per day; optional spa 30 EUR per person once. Budget 150 EUR. If over budget, remove the optional spa and recalculate. No research is needed.",
        "allow_drop_optional": True,
    },
    {
        "id": "clarify",
        "label": "Ask an ambiguous question",
        "path": "Clarification · early exit",
        "icon": "💬",
        "question": "How much does it cost?",
    },
)
