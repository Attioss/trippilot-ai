"""Validated ingestion configuration; no host-specific paths."""

import math
import re
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path


@dataclass(frozen=True)
class IngestionConfig:
    destinations: tuple[str, ...] = ("Budapest",)
    language: str = "en"
    district_category: str = "Category:District articles"
    data_dir: Path = Path("data")
    timeout_seconds: float = 30.0
    max_attempts: int = 3
    retry_base_seconds: float = 1.0
    retry_max_seconds: float = 30.0
    request_interval_seconds: float = 5.0
    max_discovery_requests: int = 50
    max_pages: int = 100
    user_agent: str = "TripPilot/0.1 (educational travel document ingestion)"

    def __post_init__(self) -> None:
        if not self.destinations or any(
            not isinstance(title, str) or not title.strip() or "|" in title
            for title in self.destinations
        ):
            raise ValueError("destinations must contain nonempty MediaWiki titles")
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,19}", self.language):
            raise ValueError("language must be a Wikivoyage language code")
        for name in ("max_attempts", "max_discovery_requests", "max_pages"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        for name in (
            "timeout_seconds",
            "retry_base_seconds",
            "retry_max_seconds",
            "request_interval_seconds",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} must be a finite number")
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
        if self.timeout_seconds == 0 or self.retry_max_seconds < self.retry_base_seconds:
            raise ValueError("timeout must be positive and retry bounds must be ordered")
        if not self.user_agent.strip() or not self.district_category.strip():
            raise ValueError("user_agent and district_category must not be empty")

    @property
    def api_url(self) -> str:
        return f"https://{self.language}.wikivoyage.org/w/api.php"


def load_config(path: Path) -> IngestionConfig:
    with path.open("rb") as handle:
        values = tomllib.load(handle)
    unknown = set(values) - {field.name for field in fields(IngestionConfig)}
    if unknown:
        raise ValueError(f"Unknown configuration keys: {sorted(unknown)}")
    if "destinations" in values:
        if not isinstance(values["destinations"], list):
            raise ValueError("destinations must be a TOML array")
        values["destinations"] = tuple(values["destinations"])
    values["data_dir"] = (path.resolve().parent / values.get("data_dir", "data")).resolve()
    return IngestionConfig(**values)
