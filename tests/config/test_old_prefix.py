"""A variable with the prefix GTASKS_ is read by no setting; the prefix PUNCHLIST_ is.

Hermetic: every test runs from an empty directory, so no local/.env or local/config.toml leaks in.
"""

from pathlib import Path

import pytest

from punchlist.config import Settings, get_settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    for name in ("CONFIG_FILE", "LOG_LEVEL", "STORE_PATH"):
        monkeypatch.delenv(f"PUNCHLIST_{name}", raising=False)
    get_settings.cache_clear()


def test_a_setting_is_read_from_the_variable_with_the_new_prefix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PUNCHLIST_LOG_LEVEL", "DEBUG")
    assert Settings().log_level == "DEBUG"


def test_a_setting_is_not_read_from_the_variable_with_the_old_prefix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GTASKS_LOG_LEVEL", "DEBUG")
    assert Settings().log_level == "INFO"


def test_the_config_file_is_not_the_one_the_old_variable_names(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    deployed = tmp_path / "deploy.toml"
    deployed.write_text('log_level = "WARNING"\n', encoding="utf-8")
    monkeypatch.setenv("GTASKS_CONFIG_FILE", str(deployed))
    assert Settings().log_level == "INFO"


def test_the_store_path_is_not_the_one_the_old_variable_names(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("GTASKS_STORE_PATH", str(tmp_path / "other.json"))
    assert Settings().store_path != tmp_path / "other.json"
