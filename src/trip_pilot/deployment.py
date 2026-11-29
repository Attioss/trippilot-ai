"""Explicit production initialization and readiness, separate from agent behavior."""

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from time import monotonic
from typing import Any

import httpx

from trip_pilot.agent.config import load_agent_config
from trip_pilot.rag.config import RetrievalError, load_retrieval_config
from trip_pilot.storage import utc_now, write_json

MODEL_DIGEST = "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41"
SEED = Path("/opt/trip-pilot-seed")


class DeploymentError(RuntimeError):
    """Actionable failure before serving an unready application."""


def seed_data(data: Path, seed: Path = SEED) -> bool:
    """Seed a fresh data volume only; never overwrite an existing corpus or index."""
    names = ("raw", "processed", "index")
    present = [name for name in names if (data / name).exists()]
    if present:
        if len(present) != len(names):
            raise DeploymentError(
                "Incomplete existing data volume. Restore its corpus/index or run the documented "
                "ingest/build-index commands; initialization will not overwrite it."
            )
        return False
    if not all((seed / name).is_dir() for name in names):
        raise DeploymentError("Packaged corpus/index seed is missing; rebuild the delivery image.")
    data.mkdir(parents=True, exist_ok=True)
    for name in names:
        shutil.copytree(seed / name, data / name)
    if not (data / "LICENSE.md").exists():
        shutil.copyfile(seed / "LICENSE.md", data / "LICENSE.md")
    return True


def verify_model(client: httpx.Client, model: str) -> dict[str, Any]:
    response = client.get("/api/tags")
    response.raise_for_status()
    for item in response.json()["models"]:
        if item.get("name") == model:
            if item.get("digest") != MODEL_DIGEST:
                raise DeploymentError(
                    f"{model} digest differs from the assessed model; refusing silent replacement. "
                    "See docs/DEPLOYMENT.md for the expected digest."
                )
            return dict(item)
    raise DeploymentError(f"{model} is missing. Run the initialize service first.")


def ensure_model(client: httpx.Client, model: str, deadline_seconds: float = 3600) -> None:
    response = client.get("/api/tags")
    response.raise_for_status()
    if not any(row.get("name") == model for row in response.json()["models"]):
        print(f"Downloading {model} into the production Ollama volume (about 5.2 GB).", flush=True)
        started = monotonic()
        last_status = ""
        with client.stream("POST", "/api/pull", json={"model": model, "stream": True}) as stream:
            stream.raise_for_status()
            for line in stream.iter_lines():
                if monotonic() - started > deadline_seconds:
                    raise DeploymentError("Model initialization exceeded its one-hour deadline.")
                if not line:
                    continue
                progress = json.loads(line)
                if progress.get("error"):
                    raise DeploymentError("Ollama model download failed: " + str(progress["error"]))
                status = str(progress.get("status", ""))
                if status != last_status:
                    print(status, flush=True)
                    last_status = status
    verify_model(client, model)


def verify_retrieval(*, download: bool) -> dict[str, Any]:
    # Lazy imports keep regular HTTP health probes small and avoid model reloads.
    from trip_pilot.rag.corpus import load_corpus
    from trip_pilot.rag.embeddings import SentenceTransformerEmbedder
    from trip_pilot.rag.index import index_configuration, load_index

    config = load_retrieval_config(Path("retrieval.toml"))
    corpus = load_corpus(config.data_dir, config.destinations)
    if not (config.index_dir / "manifest.json").is_file():
        raise DeploymentError("Index missing. Run uv run python -m trip_pilot build-index.")
    embedder = SentenceTransformerEmbedder(config, offline=not download)
    _, _, manifest = load_index(
        config.index_dir, index_configuration(corpus, embedder, config.max_chunk_tokens)
    )
    return {"index_fingerprint": manifest["fingerprint"], "chunks": manifest["chunk_count"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("initialize", "serve", "health"))
    args = parser.parse_args()
    try:
        config = load_agent_config(Path("travel_agent.toml"))
        if config.model != "qwen3:8b":
            raise DeploymentError("Production packaging expects the assessed qwen3:8b model.")
        with httpx.Client(base_url=config.endpoint, timeout=120, trust_env=False) as client:
            if args.command == "initialize":
                retrieval = load_retrieval_config(Path("retrieval.toml"))
                seeded = seed_data(retrieval.data_dir)
                ensure_model(client, config.model)
                resources = verify_retrieval(download=True)
                write_json(
                    retrieval.data_dir / "production_readiness.json",
                    {
                        "checked_at": utc_now(),
                        "seeded": seeded,
                        "model_digest": MODEL_DIGEST,
                        **resources,
                    },
                )
                print(json.dumps({"ready": True, **resources}))
            elif args.command == "health":
                response = client.get("http://127.0.0.1:8501/_stcore/health", timeout=3)
                response.raise_for_status()
                verify_model(client, config.model)
            else:
                verify_model(client, config.model)
                verify_retrieval(download=False)
                os.execv(
                    sys.executable,
                    [
                        sys.executable,
                        "-m",
                        "streamlit",
                        "run",
                        "streamlit_app.py",
                        "--server.address=0.0.0.0",
                        "--server.port=8501",
                        "--server.headless=true",
                        "--browser.gatherUsageStats=false",
                    ],
                )
        return 0
    except (
        DeploymentError,
        RetrievalError,
        httpx.HTTPError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        print(f"Production readiness failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
