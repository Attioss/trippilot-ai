"""Construct local dependencies once, ready for multiple application requests."""

import os
from dataclasses import replace
from pathlib import Path

from trip_pilot.agent.config import AgentConfig
from trip_pilot.agent.graph import TravelAgent
from trip_pilot.agent.tools import TravelKnowledgeTool
from trip_pilot.agentic_rag.config import load_agentic_config
from trip_pilot.agentic_rag.llm import OllamaDecisionClient
from trip_pilot.agentic_rag.service import load_rag_subgraph
from trip_pilot.rag.config import load_retrieval_config


def disable_external_telemetry() -> None:
    for name in ("LANGCHAIN_TRACING", "LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING"):
        os.environ[name] = "false"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["DO_NOT_TRACK"] = "1"


def load_travel_agent(
    config: AgentConfig,
    retrieval_path: Path = Path("retrieval.toml"),
    rag_path: Path = Path("agentic_rag.toml"),
) -> TravelAgent:
    disable_external_telemetry()
    # Same Ollama context for both adapters avoids context-size switching between graph calls.
    rag_config = replace(
        load_agentic_config(rag_path),
        model=config.model,
        endpoint=config.endpoint,
        context_size=config.context_size,
        temperature=config.temperature,
        timeout_seconds=config.timeout_seconds,
        thinking=config.thinking,
        early_termination=config.early_termination,
    )
    rag = load_rag_subgraph(rag_config, retrieval_path)
    return TravelAgent(
        OllamaDecisionClient(config.llm_config()),
        TravelKnowledgeTool(rag),
        config,
        destinations=load_retrieval_config(retrieval_path).destinations,
        verification_client=(
            OllamaDecisionClient(replace(config.llm_config(), thinking=True, output_tokens=3072))
            if config.verification_thinking
            else None
        ),
    )
