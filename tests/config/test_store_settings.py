"""Tests for the settings of the store and of the Google Tasks address.

Hermetic: every test runs from an empty directory with the variables cleared first.
"""

from pathlib import Path

import pytest

from punchlist.config import Settings, get_settings

pytestmark = pytest.mark.edge


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PUNCHLIST_CONFIG_FILE", raising=False)
    monkeypatch.delenv("PUNCHLIST_STORE_PATH", raising=False)
    monkeypatch.delenv("PUNCHLIST_TASKS_API_URL", raising=False)
    get_settings.cache_clear()


def test_store_path_defaults_to_store_json_in_the_punchlist_state_folder() -> None:
    assert Settings().store_path.parts[-2:] == ("punchlist", "store.json")


def test_tasks_api_url_defaults_to_the_google_tasks_address() -> None:
    assert Settings().tasks_api_url == "https://tasks.googleapis.com/tasks/v1"


def test_store_path_variable_overrides_the_field(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PUNCHLIST_STORE_PATH", str(tmp_path / "other.json"))
    assert Settings().store_path == tmp_path / "other.json"


def test_tasks_api_url_variable_overrides_the_field(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PUNCHLIST_TASKS_API_URL", "http://127.0.0.1:9")
    assert Settings().tasks_api_url == "http://127.0.0.1:9"
