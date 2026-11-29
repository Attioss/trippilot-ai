"""Explicit CPU fallback smoke against the isolated production project's real model."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import httpx

from trip_pilot.agent.config import load_agent_config
from trip_pilot.agent.service import load_travel_agent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/production/cpu_smoke.json"))
    args = parser.parse_args()
    started = perf_counter()
    agent = load_travel_agent(load_agent_config(Path("travel_agent.toml")))
    initialization_seconds = perf_counter() - started
    result = agent.invoke(
        {
            "question": "Calculate only these assumed costs for 3 travelers over 2 days: hotel 65 EUR per group per day and meals 12-18 EUR per person per day, against 260 EUR. No sightseeing recommendations.",
            "destination": "Budapest",
            "travelers": 3,
            "days": 2,
            "currency": "EUR",
            "budget": "260",
            "costs": [
                {
                    "id": "hotel",
                    "label": "Hotel",
                    "original_price": "65 EUR",
                    "currency": "EUR",
                    "unit": "per_group_day",
                },
                {
                    "id": "meals",
                    "label": "Meals",
                    "original_price": "12-18 EUR",
                    "currency": "EUR",
                    "unit": "per_person_day",
                },
            ],
        }
    )
    with httpx.Client(trust_env=False) as client:
        residency = client.get("http://ollama:11434/api/ps").json()
        tags = client.get("http://ollama:11434/api/tags").json()
    assert result["status"] == "completed", result["final_answer"]
    budget = result["response"]["budget"]
    assert (budget["known_subtotal_min"], budget["known_subtotal_max"]) == ("202", "238")
    assert {row["task"]["tool"] for row in result["tool_results"]} == {"calculate_budget"}
    assert residency["models"] and all(model["size_vram"] == 0 for model in residency["models"])
    output = {
        "method": "Real local CPU inference, typed budget-only request",
        "initialization_seconds": initialization_seconds,
        "agent_output": result,
        "ollama_residency": residency,
        "ollama_tags": tags,
    }
    target = args.output
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": result["status"],
                "latency_seconds": result["duration_seconds"],
                "llm_calls": result["llm_calls"],
                "budget": budget,
                "residency": residency,
            }
        )
    )


if __name__ == "__main__":
    main()
