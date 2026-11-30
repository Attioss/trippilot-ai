"""Validated public application and local model decision contracts."""

from typing import Any, Literal, NotRequired, TypedDict

from pydantic import AliasChoices, Field, computed_field

from trip_pilot.agent.budget import Contract, CostItem, ExchangeRate, Unit


class ClarificationReply(Contract):
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(min_length=1, max_length=600)
    field: str | None = Field(default=None, max_length=40)
    cost_statement: str | None = Field(default=None, max_length=300)


class AgentRequest(Contract):
    question: str = Field(min_length=1, max_length=1800)
    destination: str | None = Field(default=None, max_length=100)
    days: int | None = Field(default=None, ge=1, le=3660)
    dates: str | None = Field(default=None, max_length=100)
    travelers: int | None = Field(default=None, ge=1, le=1000)
    budget: str | None = Field(default=None, pattern=r"^\d+(?:\.\d{1,6})?$")
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    constraints: list[str] = Field(default_factory=list, max_length=5)
    costs: list[CostItem] = Field(default_factory=list, max_length=24)
    exchange_rates: list[ExchangeRate] = Field(default_factory=list, max_length=16)
    allow_drop_optional: bool = False
    clarifications: list[ClarificationReply] = Field(default_factory=list, max_length=3)


class ExtractedCost(Contract):
    id: str = Field(min_length=1, max_length=40)
    statement: str = Field(min_length=1, max_length=300)
    price: str = Field(max_length=80)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    unit: Unit
    nights: int | None = Field(default=None, ge=1, le=3660)
    optional: bool


class Analysis(Contract):
    intent: Literal[
        "information",
        "itinerary",
        "budget",
        "itinerary_budget",
        "information_budget",
        "clarification",
    ] = Field(
        description="Include budget intent whenever costs are to be calculated or estimated, even without supplied prices."
    )
    requires_live_data: bool
    destination: str | None
    days: int | None = Field(
        ge=1,
        le=3660,
        description="Trip duration in days explicitly stated in the question, including number words. Null if absent.",
    )
    dates: str | None = Field(max_length=100)
    travelers: int | None = Field(
        ge=1,
        le=1000,
        description="Explicitly stated party size only. Null when absent; 'I' does not specify a count.",
    )
    budget: str | None = Field(
        pattern=r"^\d+(?:\.\d{1,6})?$",
        validation_alias=AliasChoices("budget_ceiling", "budget"),
        description="User-supplied spending ceiling or comparison amount ONLY, without currency. Never a computed cost total. Null when absent; never substitute zero.",
    )
    currency: str | None
    preferences: list[str] = Field(
        max_length=5,
        description="Retain explicit requested interests as exact substrings (sights, food, activities, architecture). Empty only when no interests were supplied.",
    )
    constraints: list[str] = Field(max_length=5)
    clarification: str | None = Field(max_length=250)
    clarification_field: (
        Literal["referent", "duration", "travelers", "currency", "price_basis", "destination"]
        | None
    ) = None
    costs: list[ExtractedCost] = Field(
        max_length=16,
        description="Only costs explicitly supplied in the question. Empty for a general estimate with no supplied prices; never invent priced items.",
    )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def itinerary(self) -> bool:
        return self.intent in {"itinerary", "itinerary_budget"}

    @computed_field  # type: ignore[prop-decorator]
    @property
    def needs_knowledge(self) -> bool:
        return self.intent in {"information", "itinerary", "itinerary_budget", "information_budget"}

    @computed_field  # type: ignore[prop-decorator]
    @property
    def needs_budget(self) -> bool:
        return self.intent in {"budget", "itinerary_budget", "information_budget"}


class CombinedAnalysis(Analysis):
    """A clearly combined request cannot drop either requested capability."""

    intent: Literal["itinerary_budget", "information_budget"]


class Task(Contract):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,30}$")
    tool: Literal["travel_knowledge", "calculate_budget"]
    query: str = Field(max_length=500)
    cost_ids: list[str] = Field(max_length=32)
    depends_on: list[str] = Field(max_length=6)


class Plan(Contract):
    tasks: list[Task] = Field(min_length=1, max_length=6)
    omitted_optional_ids: list[str] = Field(max_length=24)


class Excerpt(Contract):
    evidence_id: str = Field(max_length=100)
    quote: str = Field(min_length=12)
    day: int | None = Field(ge=1, le=3660)
    claim: str = Field(default="", max_length=500)


class ResponseSelection(Contract):
    excerpts: list[Excerpt] = Field(max_length=12)
    unverified_constraints: list[str] = Field(max_length=5)


class ClaimCheck(Contract):
    index: int = Field(ge=0, le=11)
    supported: bool
    relevant: bool


class GroundingCheck(Contract):
    checks: list[ClaimCheck] = Field(max_length=12)
    missing_constraints: list[str] = Field(max_length=6)

    @property
    def accepted(self) -> list[int]:
        return [check.index for check in self.checks if check.supported and check.relevant]


class DraftClaim(Contract):
    evidence_id: str = Field(min_length=1, max_length=100)
    claim: str = Field(min_length=12, max_length=500)
    day: int | None = Field(ge=1, le=3660)


class ResponseDraft(Contract):
    claims: list[DraftClaim] = Field(max_length=12)
    unverified_constraints: list[str] = Field(max_length=5)


class InformationDraft(ResponseDraft):
    claims: list[DraftClaim] = Field(max_length=3)


class AgentState(TypedDict, total=False):
    deferred_subtasks: list[dict[str, Any]]
    request: dict[str, Any]
    original_request: str
    analysis: dict[str, Any]
    destination: str | None
    details: dict[str, Any]
    costs: list[dict[str, Any]]
    constraints: list[str]
    assumptions: list[str]
    plan: dict[str, Any]
    plans: list[dict[str, Any]]
    pending: list[dict[str, Any]]
    completed: list[dict[str, Any]]
    tool_results: list[dict[str, Any]]
    evidence: list[dict[str, Any]]
    validation: list[dict[str, Any]]
    replan_count: int
    llm_calls: int
    llm_events: list[dict[str, Any]]
    trace: list[dict[str, Any]]
    errors: list[str]
    status: str
    route: str
    final_answer: str
    response: dict[str, Any]
    duration_seconds: float


class AgentOutput(TypedDict):
    execution_limits: NotRequired[dict[str, Any]]
    deferred_subtasks: NotRequired[list[dict[str, Any]]]
    request: dict[str, Any]
    analysis: dict[str, Any]
    original_request: str
    destination: str | None
    details: dict[str, Any]
    constraints: list[str]
    assumptions: list[str]
    plan: dict[str, Any]
    plans: list[dict[str, Any]]
    pending: list[dict[str, Any]]
    completed: list[dict[str, Any]]
    tool_results: list[dict[str, Any]]
    evidence: list[dict[str, Any]]
    validation: list[dict[str, Any]]
    replan_count: int
    llm_calls: int
    llm_events: list[dict[str, Any]]
    trace: list[dict[str, Any]]
    errors: list[str]
    status: str
    final_answer: str
    response: dict[str, Any]
    duration_seconds: float
