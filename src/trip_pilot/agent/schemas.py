"""Validated public application and local model decision contracts."""

from typing import Any, Literal, NotRequired, TypedDict

from pydantic import Field, computed_field

from trip_pilot.agent.budget import Contract, CostItem, ExchangeRate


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


class ExtractedCost(Contract):
    id: str = Field(min_length=1, max_length=40)
    statement: str = Field(min_length=1, max_length=300)
    price: str = Field(max_length=80)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    unit: Literal["per_person_day", "per_person_once", "per_group_day", "per_group_once", "unknown"]
    optional: bool


class Analysis(Contract):
    intent: Literal[
        "information",
        "itinerary",
        "budget",
        "itinerary_budget",
        "information_budget",
        "clarification",
    ]
    requires_live_data: bool
    destination: str | None
    days: int | None = Field(ge=1, le=3660)
    dates: str | None = Field(max_length=100)
    travelers: int | None = Field(ge=1, le=1000)
    budget: str | None = Field(
        pattern=r"^\d+(?:\.\d{1,6})?$", description="Amount only, without a currency suffix"
    )
    currency: str | None
    preferences: list[str] = Field(max_length=5)
    constraints: list[str] = Field(max_length=5)
    clarification: str | None = Field(max_length=250)
    clarification_field: (
        Literal["referent", "duration", "travelers", "currency", "price_basis", "destination"]
        | None
    ) = None
    costs: list[ExtractedCost] = Field(max_length=16)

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


class Task(Contract):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,30}$")
    tool: Literal["travel_knowledge", "calculate_budget"]
    query: str = Field(max_length=500)
    cost_ids: list[str] = Field(max_length=32)
    depends_on: list[str] = Field(max_length=6)


class Plan(Contract):
    tasks: list[Task] = Field(min_length=1, max_length=6)
    omitted_optional_ids: list[str] = Field(max_length=24)


class BudgetTask(Task):
    tool: Literal["calculate_budget"]
    query: Literal[""]
    depends_on: list[str] = Field(max_length=0)


class BudgetPlan(Contract):
    """A budget-only request needs one aggregate calculation, not one call per item."""

    tasks: list[BudgetTask] = Field(min_length=1, max_length=1)
    omitted_optional_ids: list[str] = Field(max_length=24)


class KnowledgeTask(Task):
    tool: Literal["travel_knowledge"]
    cost_ids: list[str] = Field(max_length=0)


class KnowledgePlan(Contract):
    tasks: list[KnowledgeTask] = Field(min_length=1, max_length=6)
    omitted_optional_ids: list[str] = Field(max_length=24)


class Excerpt(Contract):
    evidence_id: str = Field(max_length=100)
    quote: str = Field(min_length=12)
    day: int | None = Field(ge=1, le=3660)
    claim: str = Field(default="", max_length=500)


class ResponseSelection(Contract):
    excerpts: list[Excerpt] = Field(max_length=6)
    unverified_constraints: list[str] = Field(max_length=5)


class ClaimCheck(Contract):
    index: int = Field(ge=0, le=5)
    supported: bool
    relevant: bool


class GroundingCheck(Contract):
    checks: list[ClaimCheck] = Field(max_length=6)
    missing_constraints: list[str] = Field(max_length=6)

    @property
    def accepted(self) -> list[int]:
        return [check.index for check in self.checks if check.supported and check.relevant]


class DraftClaim(Contract):
    evidence_id: str = Field(min_length=1, max_length=100)
    claim: str = Field(min_length=12, max_length=500)
    day: int | None = Field(ge=1, le=3660)


class ResponseDraft(Contract):
    claims: list[DraftClaim] = Field(max_length=6)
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
