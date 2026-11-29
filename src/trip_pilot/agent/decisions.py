"""Request-local structured decisions with one bounded repair and complete public accounting."""

from collections.abc import Callable
from hashlib import sha256
from time import perf_counter
from typing import Any

from trip_pilot.agent.planning import NoProgress
from trip_pilot.agent.prompts import VERSION
from trip_pilot.agent.schemas import AgentState
from trip_pilot.agentic_rag.limits import CallBudgetExhausted, claim_call
from trip_pilot.agentic_rag.llm import DecisionClient, ModelOutputError


def decision(
    state: AgentState,
    client: DecisionClient,
    node: str,
    prompt: str,
    payload: dict[str, Any],
    schema: Any,
    validate: Callable[[Any], object] | None = None,
    repair: bool = True,
) -> Any:
    try:
        claim_call(node)
    except CallBudgetExhausted:
        state["llm_events"] = [
            *state["llm_events"],
            {
                "node": node,
                "skipped": True,
                "reason": "request_call_budget",
                "duration_seconds": 0.0,
            },
        ]
        raise
    state["llm_calls"] += 1
    started = perf_counter()
    event: dict[str, Any] = {
        "node": node,
        "prompt_version": VERSION,
        "prompt_sha256": sha256(prompt.encode()).hexdigest(),
    }
    recorded = False
    try:
        result = client.complete(prompt, payload, schema)
        event["metrics"] = result.metrics
        try:
            validated = schema.model_validate(result.value)
        except ValueError as exc:
            raise ModelOutputError("Malformed structured decision") from exc
        if validate:
            validate(validated)
        event["decision"] = validated.model_dump()
        return validated
    except (ModelOutputError, ValueError) as exc:
        if isinstance(exc, NoProgress):
            raise
        event["validation_error"] = str(exc)[:240]
        if metrics := getattr(exc, "metrics", None):
            event["metrics"] = metrics
        if repair:
            event["duration_seconds"] = perf_counter() - started
            state["llm_events"] = [*state["llm_events"], event]
            recorded = True
            return decision(
                state,
                client,
                node,
                prompt
                + "\nRepair the structured output using the validation error; preserve the original task.",
                {**payload, "validation_error": str(exc)[:240]},
                schema,
                validate,
                repair=False,
            )
        raise ModelOutputError(
            "Structured decision failed validation after one repair",
            metrics=getattr(exc, "metrics", {}),
        ) from exc
    finally:
        if not recorded:
            event["duration_seconds"] = perf_counter() - started
            state["llm_events"] = [*state["llm_events"], event]
