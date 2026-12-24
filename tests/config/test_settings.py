"""Tests for punchlist.config -- the first RED of a fresh repository.

Hermetic: every test runs from an empty directory, so no developer's local/.env
or local/config.toml leaks in; only the shipped config.toml and tmp files are read.
"""

from pathlib import Path

import pytest

from punchlist.config import Settings, get_settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PUNCHLIST_CONFIG_FILE", raising=False)
    monkeypatch.delenv("PUNCHLIST_LOG_LEVEL", raising=False)
    monkeypatch.delenv("PUNCHLIST_CLIENT_PATH", raising=False)
    monkeypatch.delenv("PUNCHLIST_TOKEN_PATH", raising=False)
    monkeypatch.delenv("PUNCHLIST_OPEN_BROWSER", raising=False)
    monkeypatch.delenv("PUNCHLIST_LOGIN_WAIT_SECONDS", raising=False)
    get_settings.cache_clear()


def test_shipped_config_toml_provides_program_defaults() -> None:
    assert Settings().log_level == "INFO"


def test_environment_beats_the_config_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PUNCHLIST_LOG_LEVEL", "DEBUG")
    assert get_settings().log_level == "DEBUG"


def test_config_file_variable_relocates_program_configuration(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    deployed = tmp_path / "deploy.toml"
    deployed.write_text('log_level = "WARNING"\n', encoding="utf-8")
    monkeypatch.setenv("PUNCHLIST_CONFIG_FILE", str(deployed))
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


def test_client_path_defaults_to_client_json_in_the_punchlist_config_folder() -> None:
    assert Settings().client_path.parts[-2:] == ("punchlist", "client.json")


def test_token_path_defaults_to_token_json_in_the_punchlist_state_folder() -> None:
    assert Settings().token_path.parts[-2:] == ("punchlist", "token.json")


def test_client_path_variable_overrides_the_field(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PUNCHLIST_CLIENT_PATH", str(tmp_path / "other.json"))
    assert Settings().client_path == tmp_path / "other.json"


def test_token_path_variable_overrides_the_field(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PUNCHLIST_TOKEN_PATH", str(tmp_path / "other.json"))
    assert Settings().token_path == tmp_path / "other.json"


def test_inputs_default_under_local_dir_and_never_a_tracked_folder() -> None:
    settings = Settings()
    assert settings.input_dir.parts[0] == settings.local_dir.parts[0]


def test_open_browser_defaults_to_false() -> None:
    assert Settings().open_browser is False


def test_open_browser_variable_turns_the_browser_opening_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PUNCHLIST_OPEN_BROWSER", "true")
    assert Settings().open_browser is True


def test_login_wait_defaults_to_300_seconds() -> None:
    assert Settings().login_wait_seconds == 300.0


def test_login_wait_variable_overrides_the_field(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PUNCHLIST_LOGIN_WAIT_SECONDS", "120")
    assert Settings().login_wait_seconds == 120.0
