"""Session-local transcript and at-most-once submission processing."""

from copy import deepcopy
from time import perf_counter
from typing import Any, Protocol
from uuid import uuid4

from trip_pilot.ui.resources import AgentService

HISTORY = "trip_pilot_turns"
PENDING = "trip_pilot_pending"
CLARIFICATION = "trip_pilot_clarification"


class StateStore(Protocol):
    """The small mapping surface shared by Streamlit session state and offline tests."""

    def __contains__(self, key: str) -> bool: ...
    def __getitem__(self, key: str) -> Any: ...
    def __setitem__(self, key: str, value: Any) -> None: ...


def initialize(state: StateStore) -> None:
    if HISTORY not in state:
        state[HISTORY] = []
    if PENDING not in state:
        state[PENDING] = None
    if CLARIFICATION not in state:
        state[CLARIFICATION] = None


def queue_request(state: StateStore, request: dict[str, Any]) -> None:
    initialize(state)
    if state[PENDING] is not None:
        return
    submitted = deepcopy(request)
    continuation = state[CLARIFICATION]
    if continuation:
        submitted = deepcopy(continuation["request"])
        replies = submitted.get("clarifications", [])
        if len(replies) >= 3:
            raise ValueError(
                "The clarification limit is reached. Cancel and start a new request with the supplied details."
            )
        if len(request["question"]) > 600:
            raise ValueError(
                "Please keep the clarification answer within 600 characters or start a new request."
            )
        submitted["clarifications"] = [
            *replies,
            {
                **continuation["target"],
                "answer": request["question"],
            },
        ]
    state[PENDING] = {
        "id": uuid4().hex,
        "request": submitted,
        "display_question": request["question"],
    }


def take_request(state: StateStore) -> dict[str, Any] | None:
    """Consume before invoking anything: a rerun cannot replay the submitted request."""
    initialize(state)
    pending = state[PENDING]
    state[PENDING] = None
    if pending is None:
        return None
    if any(turn["id"] == pending["id"] for turn in state[HISTORY]):
        return None
    turn = {**pending, "state": "running", "result": None, "error": None}
    state[HISTORY] = [*state[HISTORY], turn]
    return turn


def finish_request(
    state: StateStore,
    turn: dict[str, Any],
    service: AgentService,
) -> None:
    started = perf_counter()
    try:
        result = service.invoke(deepcopy(turn["request"]))
        if not isinstance(result, dict) or not isinstance(result.get("final_answer"), str):
            raise ValueError("Invalid application result contract")
        turn.update({"result": deepcopy(result), "state": "done"})
        target = result.get("response", {}).get("clarification_context")
        if result.get("status") == "needs_clarification" and not target:
            target = {
                "question": result["final_answer"][:1000],
                "field": None,
                "cost_statement": None,
            }
        if target:
            state[CLARIFICATION] = {
                "request": deepcopy(turn["request"]),
                "target": deepcopy(target),
                "context": {
                    key: deepcopy(result.get(key)) for key in ("analysis", "details", "constraints")
                },
            }
        else:
            state[CLARIFICATION] = None
    except Exception as exc:
        # UI boundary: do not show exceptions containing paths, credentials or internal configuration.
        turn.update({"error": friendly_error(exc), "state": "error"})
    turn["ui_duration_seconds"] = perf_counter() - started
    state[HISTORY] = [turn if old["id"] == turn["id"] else old for old in state[HISTORY]]


def friendly_error(exc: Exception) -> str:
    if isinstance(exc, ImportError):
        return "A backend dependency is unavailable. Run uv sync --locked inside the app container and retry."
    if isinstance(exc, (ConnectionError, TimeoutError)) or type(exc).__name__ == "ModelUnavailable":
        return "The local model is unavailable or timed out. Check the existing Ollama service and retry."
    if isinstance(exc, (FileNotFoundError, OSError)) or type(exc).__name__ == "RetrievalError":
        return "The local index or model cache is unavailable or incompatible. Check the existing retrieval assets; this UI will not rebuild them automatically."
    return "The local agent could not complete this request. Your question is preserved above. Check the local service status and retry the full request."


def clear_conversation(state: StateStore) -> None:
    state[HISTORY] = []
    state[PENDING] = None
    state[CLARIFICATION] = None


def cancel_clarification(state: StateStore) -> None:
    state[CLARIFICATION] = None
