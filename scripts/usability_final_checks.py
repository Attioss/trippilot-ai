"""Run the final offline validation in the existing app container as vscode."""

import argparse
import subprocess
from pathlib import Path

from trip_pilot.storage import utc_now, write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output
    if output.exists():
        raise ValueError("Use a new check record; prior validation evidence is immutable")
    checks = []
    for command in (
        ["uv", "run", "pytest", "-q"],
        ["uv", "run", "ruff", "check", "."],
        ["uv", "run", "ruff", "format", "--check", "src", "tests", "scripts", "streamlit_app.py"],
        ["uv", "run", "mypy", "src", "streamlit_app.py"],
    ):
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        checks.append(
            {
                "command": command,
                "exit_code": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        )
        print(result.stdout, result.stderr, flush=True)
    passed = all(row["exit_code"] == 0 for row in checks)
    write_json(
        output,
        {"at": utc_now(), "checks": checks, "all_passed": passed},
    )
    if not passed:
        raise ValueError("Final offline checks failed")


if __name__ == "__main__":
    main()
