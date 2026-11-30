"""Explicit real-inference diagnostics; capture public structured output, never reasoning."""

import argparse
from dataclasses import replace
from pathlib import Path
from time import perf_counter
from typing import Any

from trip_pilot.agent.config import load_agent_config
from trip_pilot.agent.graph import TravelAgent
from trip_pilot.agent.schemas import Analysis
from trip_pilot.agent.service import disable_external_telemetry
from trip_pilot.agent.tools import TravelKnowledgeTool
from trip_pilot.agentic_rag.config import load_agentic_config
from trip_pilot.agentic_rag.llm import OllamaDecisionClient
from trip_pilot.agentic_rag.service import load_rag_subgraph
from trip_pilot.assessment.runtime import environment
from trip_pilot.storage import read_json, write_json


class CapturedChat:
    """Inspect only non-thinking analyzer JSON and parser errors from the real adapter."""

    def __init__(self, chat: Any, records: list[dict[str, Any]]) -> None:
        self.chat = chat
        self.records = records

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Any:
        runnable = self.chat.with_structured_output(schema, **kwargs)
        if not issubclass(schema, Analysis):
            return runnable
        records = self.records

        class CapturedInvocation:
            def invoke(self, *args: Any, **kwargs: Any) -> Any:
                result = runnable.invoke(*args, **kwargs)
                raw = result.get("raw")
                error = result.get("parsing_error")
                records.append(
                    {
                        "structured_content": getattr(raw, "content", None),
                        "parsing_error_type": type(error).__name__ if error else None,
                        "parsing_error": str(error) if error else None,
                        "parsed": result["parsed"].model_dump(exclude_computed_fields=True)
                        if result.get("parsed") is not None
                        else None,
                    }
                )
                return result

        return CapturedInvocation()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cases", type=Path, default=Path("data/quality/analyzer_cases.json"))
    parser.add_argument("--case", action="append")
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a new output directory; diagnostic evidence is immutable")
    cases = read_json(args.cases)["cases"]
    selected = [case for case in cases if not args.case or case["id"] in args.case]
    config = load_agent_config(Path("travel_agent.toml"))
    if config.thinking:
        raise ValueError("Public JSON capture requires non-thinking main decisions")
    args.output.mkdir(parents=True)
    write_json(args.output / "environment.json", environment())
    setup_started = perf_counter()
    disable_external_telemetry()
    client = OllamaDecisionClient(config.llm_config())
    captured: list[dict[str, Any]] = []
    client.chat = CapturedChat(client.chat, captured)
    # Build the same graph/dependencies with an observed analyzer client.
    rag = load_rag_subgraph(
        replace(
            load_agentic_config(Path("agentic_rag.toml")),
            model=config.model,
            endpoint=config.endpoint,
            context_size=config.context_size,
            temperature=config.temperature,
            timeout_seconds=config.timeout_seconds,
            thinking=config.thinking,
            early_termination=config.early_termination,
        )
    )
    agent = TravelAgent(
        client,
        TravelKnowledgeTool(rag),
        config,
        verification_client=(
            OllamaDecisionClient(replace(config.llm_config(), thinking=True, output_tokens=3072))
            if config.verification_thinking
            else None
        ),
    )
    write_json(args.output / "initialization.json", {"seconds": perf_counter() - setup_started})
    for case in selected:
        captured.clear()
        started = perf_counter()
        result = agent.invoke(case["request"])
        write_json(
            args.output / f"{case['id']}.json",
            {"case": case, "analyzer_attempts": list(captured), "output": result},
        )
        print(
            f"{case['id']}: {result['status']}; calls={result['llm_calls']}; "
            f"seconds={perf_counter() - started:.3f}; errors={result['errors']}",
            flush=True,
        )


if __name__ == "__main__":
    main()
