"""Small reusable MediaWiki client with archived responses and bounded retries."""

import gzip
import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from trip_pilot.config import IngestionConfig
from trip_pilot.storage import atomic_write, digest, read_json, utc_now, write_json

LOGGER = logging.getLogger(__name__)


class IngestionError(RuntimeError):
    """An actionable download, source-validation or preprocessing failure."""


class RateLimitError(IngestionError):
    """The source requires a cooldown longer than the configured retry budget."""

    def __init__(self, retry_after_seconds: float) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"Retry-After requires {retry_after_seconds:.1f}s, exceeding retry_max_seconds; "
            "stopping network access until the source cooldown expires"
        )


@dataclass(frozen=True)
class APIResponse:
    payload: dict[str, Any]
    raw_path: Path
    retrieved_at: str
    sha256: str
    request_url: str


@dataclass(frozen=True)
class HTTPResponse:
    content: bytes
    status_code: int
    headers: dict[str, str]
    url: str


def fetch(url: str, headers: dict[str, str], timeout: float) -> HTTPResponse:
    """Use the container's standard HTTPS/proxy configuration without impersonation."""
    try:
        response = urlopen(Request(url, headers=headers), timeout=timeout)
    except HTTPError as exc:
        response = exc
    with response:
        content = response.read()
        response_headers = {key.lower(): value for key, value in response.headers.items()}
        if response_headers.get("content-encoding", "").lower() == "gzip":
            content = gzip.decompress(content)
        return HTTPResponse(content, response.status, response_headers, url)


class MediaWikiClient:
    def __init__(
        self,
        config: IngestionConfig,
        *,
        transport: Callable[[str, dict[str, str], float], HTTPResponse] = fetch,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.config = config
        self.sleep = sleep
        self.transport = transport
        self.next_interval = config.request_interval_seconds
        self.blocked_until = 0.0

    def __enter__(self) -> "MediaWikiClient":
        return self

    def __exit__(self, *args: object) -> None:
        pass

    def _archive(self, response: HTTPResponse, payload: dict[str, Any]) -> APIResponse:
        checksum = digest(response.content)
        request_url = response.url
        name = f"{digest(request_url.encode())[:16]}-{checksum}"
        path = self.config.data_dir / "raw" / "api" / f"{name}.json"
        atomic_write(path, response.content)
        metadata_path = path.with_suffix(".metadata.json")
        if not metadata_path.exists():
            write_json(
                metadata_path,
                {
                    "request_url": request_url,
                    "retrieved_at": utc_now(),
                    "sha256": checksum,
                    "status_code": response.status_code,
                },
            )
        metadata = read_json(metadata_path)
        return APIResponse(payload, path, metadata["retrieved_at"], checksum, request_url)

    def _delay(self, attempt: int, response: HTTPResponse | None) -> float:
        delay = min(
            self.config.retry_base_seconds * 2 ** min(attempt, 16), self.config.retry_max_seconds
        )
        if response is not None and (header := response.headers.get("retry-after")):
            try:
                delay = max(delay, float(header))
            except ValueError:
                try:
                    delay = max(
                        delay, (parsedate_to_datetime(header) - datetime.now(UTC)).total_seconds()
                    )
                except (TypeError, ValueError, OverflowError):
                    pass
            if delay > self.config.retry_max_seconds:
                self.blocked_until = time.monotonic() + delay
                raise RateLimitError(delay)
        return min(max(delay, 0.0), self.config.retry_max_seconds)

    def request(self, **params: str | int) -> APIResponse:
        if (remaining := self.blocked_until - time.monotonic()) > 0:
            raise RateLimitError(remaining)
        query = {
            "action": params.get("action", "query"),
            "format": "json",
            "formatversion": 2,
            **params,
            "maxlag": 5,
        }
        url = self.config.api_url + "?" + urlencode(query)
        last_error = "unknown error"
        for attempt in range(self.config.max_attempts):
            response = None
            self.sleep(self.next_interval)
            try:
                started = time.monotonic()
                response = self.transport(
                    url,
                    {
                        "User-Agent": self.config.user_agent,
                        "Accept": "application/json",
                        "Accept-Encoding": "gzip",
                    },
                    self.config.timeout_seconds,
                )
                self.next_interval = max(
                    self.config.request_interval_seconds,
                    5.0 if time.monotonic() - started > 1.0 else 0.0,
                )
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = f"HTTP {response.status_code}"
                else:
                    if response.status_code >= 400:
                        raise IngestionError(f"Permanent HTTP error: {response.status_code}")
                    try:
                        payload = json.loads(response.content)
                    except (ValueError, json.JSONDecodeError) as exc:
                        raise IngestionError("MediaWiki returned invalid JSON") from exc
                    if not isinstance(payload, dict):
                        raise IngestionError("MediaWiki response is not an object")
                    archived = self._archive(response, payload)
                    if error := payload.get("error"):
                        last_error = f"{error.get('code')}: {error.get('info')}"
                        if error.get("code") not in {"maxlag", "ratelimited", "readonly"}:
                            raise IngestionError(f"MediaWiki API error: {last_error}")
                    else:
                        if payload.get("warnings"):
                            LOGGER.warning("MediaWiki warnings: %s", payload["warnings"])
                        return archived
            except (URLError, TimeoutError, OSError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < self.config.max_attempts:
                delay = self._delay(attempt, response)
                LOGGER.warning("Retrying MediaWiki in %.1fs: %s", delay, last_error)
                self.sleep(delay)
        raise IngestionError(
            f"MediaWiki request failed after {self.config.max_attempts} attempts: {last_error}"
        )
