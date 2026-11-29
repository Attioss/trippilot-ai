"""Request-local call allowance shared by main decisions and nested RAG decisions."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any


class CallBudgetExhausted(RuntimeError):
    """A decision was skipped before calling the model; useful evidence remains valid."""


@dataclass
class CallBudget:
    limit: int | None
    used: int = 0
    blocked: list[str] = field(default_factory=list)

    def claim(self, purpose: str) -> None:
        # Leave one call for grounded response selection. Arithmetic needs no reservation.
        reserve = 0 if purpose.startswith("generate_response") else 1
        if self.limit is not None and self.used >= self.limit - reserve:
            self.blocked.append(purpose)
            raise CallBudgetExhausted(
                "Request-wide LLM-call budget reached; remaining work deferred"
            )
        self.used += 1

    def snapshot(self) -> dict[str, Any]:
        return {
            "max_llm_calls": self.limit,
            "used": self.used,
            "blocked_decisions": list(self.blocked),
            "response_reservation": 1,
        }


_budget: ContextVar[CallBudget | None] = ContextVar("trip_pilot_call_budget", default=None)


def claim_call(purpose: str) -> None:
    current = _budget.get()
    if current is not None:
        current.claim(purpose)


def calls_available(purpose: str = "plan_subtasks") -> bool:
    current = _budget.get()
    if current is None or current.limit is None:
        return True
    return current.used < current.limit - (0 if purpose.startswith("generate_response") else 1)


@contextmanager
def request_budget(limit: int | None) -> Iterator[CallBudget]:
    current = CallBudget(limit)
    token = _budget.set(current)
    try:
        yield current
    finally:
        _budget.reset(token)
