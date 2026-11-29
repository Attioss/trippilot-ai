"""Local runtime identity and sampled observations without cloud telemetry."""

import importlib.metadata
import json
import os
import platform
import resource
import shutil
import subprocess
from pathlib import Path
from typing import Any

import httpx

from trip_pilot.storage import digest, read_json, utc_now


def ollama(path: str) -> Any:
    try:
        return httpx.get("http://ollama:11434" + path, timeout=5, trust_env=False).json()
    except (httpx.HTTPError, ValueError) as exc:
        return {"observation_error": type(exc).__name__}


def observation() -> dict[str, Any]:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result: dict[str, Any] = {
        "at": utc_now(),
        "process_cpu_seconds": usage.ru_utime + usage.ru_stime,
        "process_peak_rss_kib": usage.ru_maxrss,
        "ollama_ps": ollama("/api/ps"),
    }
    for name in ("memory.current", "memory.max", "cpu.stat", "cpu.max"):
        path = Path("/sys/fs/cgroup") / name
        if path.exists():
            result["cgroup_" + name] = path.read_text().strip()
    if shutil.which("nvidia-smi"):
        try:
            result["gpu"] = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw",
                    "--format=csv,noheader",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=True,
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError) as exc:
            result["gpu_observation_error"] = type(exc).__name__
    return result


def environment() -> dict[str, Any]:
    manifest = read_json(Path("data/index/manifest.json"))
    verified = {}
    for key, artifact in manifest["artifacts"].items():
        actual = digest((Path("data/index") / artifact["path"]).read_bytes())
        if actual != artifact["sha256"]:
            raise ValueError("Index checksum mismatch")
        verified[key] = actual
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "uid": os.getuid(),
        "cpu_count": os.cpu_count(),
        "cpu_model": next(
            (
                line.split(":", 1)[1].strip()
                for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")
            ),
            None,
        ),
        "memory": [
            line
            for line in Path("/proc/meminfo").read_text().splitlines()
            if line.startswith(("MemTotal:", "MemAvailable:"))
        ],
        "versions": {
            name: importlib.metadata.version(name)
            for name in (
                "langgraph",
                "langchain-ollama",
                "langchain-core",
                "ollama",
                "torch",
                "sentence-transformers",
                "faiss-cpu",
                "numpy",
                "pydantic",
                "streamlit",
            )
        },
        "ollama_version": ollama("/api/version"),
        "ollama_tags": ollama("/api/tags"),
        "index_fingerprint": manifest["fingerprint"],
        "chunk_count": manifest["chunk_count"],
        "verified_artifact_hashes": verified,
        "source_sha256": {
            str(path): digest(path.read_bytes())
            for path in sorted(Path("src/trip_pilot").rglob("*.py"))
        },
        "configuration_sha256": {
            str(path): digest(path.read_bytes())
            for path in map(
                Path, ("uv.lock", "travel_agent.toml", "agentic_rag.toml", "retrieval.toml")
            )
        },
        "initial_observation": observation(),
    }


def load_chunks() -> dict[str, dict[str, Any]]:
    manifest = read_json(Path("data/index/manifest.json"))
    path = Path("data/index") / manifest["artifacts"]["chunks"]["path"]
    return {
        item["chunk_id"]: item
        for item in (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
    }
