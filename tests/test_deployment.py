"""Offline production readiness tests; no real model, network or Docker required."""

import json
from pathlib import Path

import httpx
import pytest

from trip_pilot.deployment import (
    MODEL_DIGEST,
    DeploymentError,
    ensure_model,
    seed_data,
    verify_model,
)


def test_seed_is_non_destructive(tmp_path: Path) -> None:
    seed, data = tmp_path / "seed", tmp_path / "data"
    for name in ("raw", "processed", "index"):
        (seed / name).mkdir(parents=True)
        (seed / name / "test.json").write_text("original")
    (seed / "LICENSE.md").write_text("attribution")
    assert seed_data(data, seed)
    (data / "index" / "test.json").write_text("owner data")
    assert not seed_data(data, seed)
    assert (data / "index" / "test.json").read_text() == "owner data"
    assert (data / "LICENSE.md").read_text() == "attribution"


def test_partial_data_or_absent_seed_fails_without_overwrite(tmp_path: Path) -> None:
    with pytest.raises(DeploymentError, match="seed is missing"):
        seed_data(tmp_path / "empty", tmp_path / "missing")
    (tmp_path / "raw").mkdir()
    with pytest.raises(DeploymentError, match="will not overwrite"):
        seed_data(tmp_path)
    assert not (tmp_path / "processed").exists()


@pytest.mark.parametrize("digest", [MODEL_DIGEST, "changed"])
def test_existing_model_is_verified_without_pull(digest: str) -> None:
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.path)
        return httpx.Response(200, json={"models": [{"name": "qwen3:8b", "digest": digest}]})

    with httpx.Client(
        base_url="http://ollama:11434", transport=httpx.MockTransport(handler)
    ) as client:
        if digest == MODEL_DIGEST:
            ensure_model(client, "qwen3:8b")
        else:
            with pytest.raises(DeploymentError, match="digest differs"):
                ensure_model(client, "qwen3:8b")
    assert "/api/pull" not in requests


def test_missing_model_download_then_digest_verification() -> None:
    pulled = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal pulled
        if request.url.path == "/api/pull":
            assert json.loads(request.content)["model"] == "qwen3:8b"
            pulled = True
            return httpx.Response(200, text='{"status":"success"}\n')
        return httpx.Response(
            200, json={"models": [{"name": "qwen3:8b", "digest": MODEL_DIGEST}] if pulled else []}
        )

    with httpx.Client(
        base_url="http://ollama:11434", transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(DeploymentError, match="missing"):
            verify_model(client, "qwen3:8b")
        ensure_model(client, "qwen3:8b")
    assert pulled


def test_failed_pull_is_explicit() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(200, text='{"error":"offline"}\n')
        return httpx.Response(200, json={"models": []})

    with httpx.Client(
        base_url="http://ollama:11434", transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(DeploymentError, match="download failed: offline"):
            ensure_model(client, "qwen3:8b")
