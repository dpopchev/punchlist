"""Tests for gtasks.config -- the first RED of a fresh repository.

Hermetic: every test runs from an empty directory, so no developer's local/.env
or local/config.toml leaks in; only the shipped config.toml and tmp files are read.
"""

from pathlib import Path

import pytest

from gtasks.config import Settings, get_settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GTASKS_CONFIG_FILE", raising=False)
    monkeypatch.delenv("GTASKS_LOG_LEVEL", raising=False)
    get_settings.cache_clear()


def test_shipped_config_toml_provides_program_defaults() -> None:
    assert Settings().log_level == "INFO"


def test_environment_beats_the_config_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GTASKS_LOG_LEVEL", "DEBUG")
    assert get_settings().log_level == "DEBUG"


def test_config_file_variable_relocates_program_configuration(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    deployed = tmp_path / "deploy.toml"
    deployed.write_text('log_level = "WARNING"\n', encoding="utf-8")
    monkeypatch.setenv("GTASKS_CONFIG_FILE", str(deployed))
    assert Settings().log_level == "WARNING"


def test_local_config_toml_overrides_shipped_knobs(tmp_path: Path) -> None:
    (tmp_path / "local").mkdir()
    (tmp_path / "local" / "config.toml").write_text('log_level = "ERROR"\n', encoding="utf-8")
    assert Settings().log_level == "ERROR"


def test_built_artifacts_live_under_build_dir() -> None:
    settings = Settings()
    assert settings.outputs_dir == settings.build_dir / "outputs"


def test_runtime_state_lives_under_local_dir() -> None:
    settings = Settings()
    assert settings.state_dir == settings.local_dir / "state"


def test_inputs_default_under_local_dir_and_never_a_tracked_folder() -> None:
    settings = Settings()
    assert settings.input_dir.parts[0] == settings.local_dir.parts[0]
