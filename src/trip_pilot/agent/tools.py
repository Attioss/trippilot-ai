"""Explicit typed tool boundary, independent of the workflow planner."""

from typing import Protocol

from trip_pilot.agent.budget import BudgetInput, BudgetOutput, calculate_budget
from trip_pilot.agentic_rag.schemas import RAGInput, RAGOutput, Request


class KnowledgeService(Protocol):
    def invoke(self, request: RAGInput) -> RAGOutput: ...


class TravelKnowledgeTool:
    """Wrap the existing compiled RAG subgraph through its measured public callable."""

    name = "travel_knowledge"

    def __init__(self, service: KnowledgeService) -> None:
        self.service = service

    def invoke(self, arguments: Request) -> RAGOutput:
        validated = Request.model_validate(arguments.model_dump())
        return self.service.invoke(
            {
                "question": validated.question,
                "destination": validated.destination,
                "constraints": validated.constraints,
            }
        )


class BudgetTool:
    name = "calculate_budget"

    def invoke(self, arguments: BudgetInput) -> BudgetOutput:
        return calculate_budget(BudgetInput.model_validate(arguments.model_dump()))
