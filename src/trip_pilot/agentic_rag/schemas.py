"""Typed graph input/state/output and strictly validated model decisions."""

from typing import Any, Literal, NotRequired, TypedDict

from pydantic import BaseModel, ConfigDict, Field

Status = Literal[
    "sufficient",
    "insufficient_evidence",
    "needs_clarification",
    "unsupported_destination",
    "invalid_input",
    "model_unavailable",
    "model_error",
    "retrieval_error",
]


class RAGInput(TypedDict):
    question: str
    destination: NotRequired[str]
    constraints: NotRequired[list[str]]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    question: str = Field(min_length=1, max_length=800)
    destination: str = Field(default="Budapest", min_length=1, max_length=100)
    constraints: list[str] = Field(default_factory=list, max_length=5)


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    chunk_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    kind: str
    token_count: int = Field(gt=0)
    sources: list[dict[str, Any]] = Field(min_length=1)
    score: float = Field(allow_inf_nan=False)


class Grade(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    relevant_chunk_ids: list[str] = Field(max_length=12)
    sufficient: bool
    needs_clarification: bool
    unmet_constraints: list[str] = Field(max_length=6)
    summary: str = Field(min_length=1, max_length=300)
    retry_useful: bool


class Rewrite(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(min_length=3, max_length=500)


class NodeEvent(TypedDict):
    order: int
    node: str
    duration_seconds: float
    retry_count: int
    route: str
    query: str
    chunk_ids: list[str]
    details: dict[str, Any]


class RAGOutput(TypedDict):
    original_question: str
    destination: str
    constraints: list[str]
    status: Status
    evidence: list[dict[str, Any]]
    candidates: list[dict[str, Any]]
    summary: str
    queries: list[str]
    retry_count: int
    retrieval_attempts: int
    llm_calls: int
    evidence_context_bytes: int
    grades: list[dict[str, Any]]
    trace: list[NodeEvent]
    errors: list[str]
    duration_seconds: float


class RAGState(TypedDict, total=False):
    question: str
    destination: str
    constraints: list[str]
    original_question: str
    query: str
    queries: list[str]
    status: Status | Literal["pending"]
    retry_count: int
    retrieval_attempts: int
    llm_calls: int
    pool: list[dict[str, Any]]
    candidates: list[dict[str, Any]]
    relevant_ids: list[str]
    evidence: list[dict[str, Any]]
    evidence_context_bytes: int
    grades: list[dict[str, Any]]
    summary: str
    trace: list[NodeEvent]
    errors: list[str]
    started: float
    duration_seconds: float
