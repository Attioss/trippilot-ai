"""Explicit live UI smoke test; run inside the isolated production app as vscode."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import httpx
from streamlit.testing.v1 import AppTest

from trip_pilot.ui.state import HISTORY


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/production/gpu_ui_smoke.json"))
    args = parser.parse_args()
    started = perf_counter()
    app = AppTest.from_file(str(Path("streamlit_app.py").resolve()), default_timeout=180).run()
    assert not app.exception, [item.message for item in app.exception]
    app.chat_input[0].set_value(
        "What can I learn about Hungarian twentieth-century history at the House of Terror museum?"
    ).run(timeout=180)
    assert not app.exception, [item.message for item in app.exception]
    history = app.session_state[HISTORY]
    assert len(history) == 1 and history[0]["state"] == "done", history
    result = history[0]["result"]
    assert result["status"] in {"completed", "partial"}, result["final_answer"]
    assert result["response"]["citations"], result["final_answer"]
    assert any(row["task"]["tool"] == "travel_knowledge" for row in result["tool_results"])
    before = json.dumps(result, sort_keys=True)
    app.run()
    assert len(app.session_state[HISTORY]) == 1
    assert json.dumps(app.session_state[HISTORY][0]["result"], sort_keys=True) == before
    with httpx.Client(trust_env=False) as client:
        health = client.get("http://127.0.0.1:8501/_stcore/health")
        health.raise_for_status()
    output = {
        "method": "Streamlit AppTest with real agent, model and index; not browser validation",
        "health_status": health.status_code,
        "health_body": health.text,
        "rerender_result_unchanged": True,
        "total_smoke_seconds": perf_counter() - started,
        "agent_output": result,
    }
    target = args.output
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in output.items() if key != "agent_output"}))
    print(
        json.dumps(
            {
                key: result[key]
                for key in ("status", "duration_seconds", "llm_calls", "final_answer")
            }
        )
    )


if __name__ == "__main__":
    main()
