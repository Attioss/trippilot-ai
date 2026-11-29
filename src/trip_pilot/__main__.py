"""Commands for ingestion, semantic retrieval and local travel workflows."""

import argparse
import json
import logging
import tomllib
from dataclasses import asdict, replace
from pathlib import Path

from trip_pilot.api import IngestionError, MediaWikiClient
from trip_pilot.config import load_config
from trip_pilot.discovery import discover
from trip_pilot.ingestion import ingest


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run TripPilot ingestion, retrieval and local travel workflows"
    )
    parser.add_argument(
        "command",
        choices=("discover", "ingest", "build-index", "search", "evaluate", "rag", "agent"),
        nargs="?",
        default="ingest",
    )
    parser.add_argument("--config", type=Path, default=Path("ingestion.toml"))
    parser.add_argument(
        "--destination", action="append", help="Override configured destinations; repeatable"
    )
    parser.add_argument("--rag-config", type=Path, default=Path("retrieval.toml"))
    parser.add_argument("--query")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--offline", action="store_true", help="Require a previously cached model")
    parser.add_argument(
        "--force", action="store_true", help="Rebuild even when the index is current"
    )
    parser.add_argument("--queries", type=Path, default=Path("data/search_queries.json"))
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--agent-config", type=Path, default=Path("agentic_rag.toml"))
    parser.add_argument("--workflow-config", type=Path, default=Path("travel_agent.toml"))
    parser.add_argument("--constraint", action="append", default=[])
    parser.add_argument("--requests", type=Path, help="Explicit sequential validation requests")
    parser.add_argument("--output", type=Path, help="Save structured workflow output as JSON")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.command == "agent":
        from trip_pilot.agent.cli import run_agent

        return run_agent(
            args.workflow_config,
            args.rag_config,
            args.agent_config,
            question=args.query,
            destination=(args.destination or [None])[0],
            constraints=args.constraint,
            requests_path=args.requests,
            output_path=args.output,
        )
    if args.command == "rag":
        from trip_pilot.agentic_rag.cli import run_agentic

        return run_agentic(
            args.agent_config,
            args.rag_config,
            question=args.query,
            destination=(args.destination or ["Budapest"])[0],
            constraints=args.constraint,
            requests_path=args.requests,
            output_path=args.output,
        )
    if args.command in {"build-index", "search", "evaluate"}:
        from trip_pilot.rag.cli import run_retrieval

        return run_retrieval(
            args.command,
            args.rag_config,
            query=args.query,
            top_k=args.top_k,
            offline=args.offline,
            force=args.force,
            queries_path=args.queries,
            repeats=args.repeats,
        )
    try:
        config = load_config(args.config)
        if args.destination:
            config = replace(config, destinations=tuple(args.destination))
        failed = False
        with MediaWikiClient(config) as client:
            for destination in dict.fromkeys(config.destinations):
                try:
                    if args.command == "discover":
                        result = asdict(discover(client, destination))
                    else:
                        result = ingest(client, destination)
                        failed = failed or bool(result["errors"])
                    print(json.dumps(result, ensure_ascii=False, indent=2))
                except (IngestionError, OSError, ValueError) as exc:
                    logging.error("%s: %s", destination, exc)
                    failed = True
        return 1 if failed else 0
    except (OSError, ValueError, TypeError, tomllib.TOMLDecodeError) as exc:
        logging.error("Configuration error: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
