"""Cache only shared backend resources; never cache requests or responses globally."""

import os
from copy import deepcopy
from pathlib import Path
from threading import Lock
from typing import Any, Protocol

import streamlit as st

ROOT = Path(__file__).resolve().parents[3]


class AgentService(Protocol):
    def invoke(self, request: dict[str, Any]) -> dict[str, Any]: ...


class SharedAgent:
    """Serialize GPU work for the prototype; all request state stays outside this resource."""

    def __init__(self, service: Any) -> None:
        self._service = service
        self._lock = Lock()

    def invoke(self, request: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            return deepcopy(dict(self._service.invoke(deepcopy(request))))


def disable_telemetry() -> None:
    for name in ("LANGCHAIN_TRACING", "LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING"):
        os.environ[name] = "false"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["DO_NOT_TRACK"] = "1"


def _load_backend() -> Any:
    # Lazy imports let the UI explain missing backend dependencies/indexes without a traceback.
    from trip_pilot.agent.config import load_agent_config
    from trip_pilot.agent.service import load_travel_agent

    return load_travel_agent(
        load_agent_config(ROOT / "travel_agent.toml"),
        ROOT / "retrieval.toml",
        ROOT / "agentic_rag.toml",
    )


@st.cache_resource(show_spinner=False, max_entries=1)
def get_agent_resource() -> SharedAgent:
    disable_telemetry()
    return SharedAgent(_load_backend())
