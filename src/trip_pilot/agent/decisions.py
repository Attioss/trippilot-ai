"""Request-local structured decisions with one bounded repair and complete public accounting."""

from collections.abc import Callable
from hashlib import sha256
from time import perf_counter
from typing import Any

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
    stage = "model_output"
    public_decision = None
    try:
        result = client.complete(prompt, payload, schema)
        public_decision = result.value
        event["metrics"] = result.metrics
        stage = "schema"
        try:
            validated = schema.model_validate(result.value)
        except ValueError as exc:
            raise ModelOutputError(f"Malformed structured decision: {exc}") from exc
        stage = "semantic"
        if validate:
            validate(validated)
        event["decision"] = validated.model_dump()
        return validated
    except (ModelOutputError, ValueError) as exc:
        event["validation_error"] = str(exc)[:240]
        event["validation_stage"] = stage
        event["error_type"] = type(exc).__name__
        if public_decision is not None:
            event["rejected_decision"] = public_decision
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
                + "\nRepair the rejected public decision using the validation error and original task. "
                "Check all fields, not just the first error. Unknown facts stay null; "
                "budget is a supplied ceiling, never a computed total. Use only supplied cost IDs.",
                {
                    **payload,
                    "validation_error": str(exc)[:1200],
                    "rejected_decision": public_decision,
                },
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
