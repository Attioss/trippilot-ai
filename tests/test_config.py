from pathlib import Path

import pytest

from trip_pilot.config import IngestionConfig, load_config
from trip_pilot.storage import destination_key


@pytest.mark.parametrize(
    "settings",
    [
        {"destinations": ()},
        {"destinations": ("",)},
        {"destinations": ("A|B",)},
        {"language": "en/../../"},
        {"timeout_seconds": 0},
        {"max_attempts": 0},
        {"max_pages": -1},
        {"request_interval_seconds": -1},
        {"retry_max_seconds": 0},
        {"timeout_seconds": float("inf")},
        {"max_attempts": True},
    ],
)
def test_rejects_invalid_settings(settings: dict) -> None:
    with pytest.raises(ValueError):
        IngestionConfig(**settings)


def test_relative_data_directory_and_destination_configuration(tmp_path: Path) -> None:
    path = tmp_path / "settings.toml"
    path.write_text('destinations = ["Budapest", "Vienna"]\ndata_dir = "corpus"\n')
    config = load_config(path)
    assert config.data_dir == tmp_path / "corpus"
    assert config.destinations == ("Budapest", "Vienna")


def test_unknown_configuration_key_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "bad.toml"
    path.write_text("max_atempts = 3")
    with pytest.raises(ValueError, match="Unknown"):
        load_config(path)


def test_title_keys_are_safe_and_distinct() -> None:
    assert destination_key("en", "Budapest/Budavár") != destination_key("en", "Budapest/Budavar")
    assert "/" not in destination_key("en", "../../escape")
