"""The config file of the user among the files the settings read.

Hermetic: the working folder, HOME and XDG_CONFIG_HOME are all under tmp_path, so no file of a
real user is read.
"""

from pathlib import Path

import pytest

from punchlist.config import LogLevel, Settings, get_settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment

_VARIABLES = (
    "PUNCHLIST_CONFIG_FILE",
    "PUNCHLIST_LOG_LEVEL",
    "PUNCHLIST_OPEN_BROWSER",
    "PUNCHLIST_LOGIN_WAIT_SECONDS",
)


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    for variable in _VARIABLES:
        monkeypatch.delenv(variable, raising=False)
    get_settings.cache_clear()


def _write(folder: Path, text: str) -> None:
    """Write the config.toml of the user under the punchlist folder of folder."""
    (folder / "punchlist").mkdir(parents=True, exist_ok=True)
    (folder / "punchlist" / "config.toml").write_text(text, encoding="utf-8")


def _user(tmp_path: Path, text: str) -> None:
    _write(tmp_path / "xdg", text)


class TestAKeyOfTheFileReplacesTheDefault:
    def test_log_level(self, tmp_path: Path) -> None:
        _user(tmp_path, 'log_level = "DEBUG"\n')
        assert Settings().log_level == "DEBUG"

    def test_open_browser(self, tmp_path: Path) -> None:
        _user(tmp_path, "open_browser = true\n")
        assert Settings().open_browser is True

    def test_login_wait_seconds(self, tmp_path: Path) -> None:
        _user(tmp_path, "login_wait_seconds = 12.5\n")
        assert Settings().login_wait_seconds == 12.5

    def test_a_key_left_out_keeps_its_default(self, tmp_path: Path) -> None:
        _user(tmp_path, "open_browser = true\n")
        assert Settings().log_level == "INFO"

    def test_get_settings_reads_the_file(self, tmp_path: Path) -> None:
        _user(tmp_path, 'log_level = "DEBUG"\n')
        assert get_settings().log_level == "DEBUG"

    def test_a_key_that_is_no_setting_is_ignored(self, tmp_path: Path) -> None:
        _user(tmp_path, 'colour = "red"\nlog_level = "DEBUG"\n')
        assert Settings().log_level == "DEBUG"


class TestWhatBeatsTheFile:
    def test_an_environment_variable(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        _user(tmp_path, 'log_level = "DEBUG"\n')
        monkeypatch.setenv("PUNCHLIST_LOG_LEVEL", "ERROR")
        assert Settings().log_level == "ERROR"

    def test_a_number_of_the_environment(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _user(tmp_path, "login_wait_seconds = 600\n")
        monkeypatch.setenv("PUNCHLIST_LOGIN_WAIT_SECONDS", "2")
        assert Settings().login_wait_seconds == 2.0

    def test_the_local_env_file(self, tmp_path: Path) -> None:
        _user(tmp_path, 'log_level = "DEBUG"\n')
        (tmp_path / "work" / "local").mkdir()
        (tmp_path / "work" / "local" / ".env").write_text("PUNCHLIST_LOG_LEVEL=ERROR\n")
        assert Settings().log_level == "ERROR"

    def test_an_explicit_argument(self, tmp_path: Path) -> None:
        _user(tmp_path, 'log_level = "DEBUG"\n')
        assert Settings(log_level=LogLevel.CRITICAL).log_level == "CRITICAL"

    def test_the_local_config_file(self, tmp_path: Path) -> None:
        _user(tmp_path, 'log_level = "DEBUG"\n')
        (tmp_path / "work" / "local").mkdir()
        (tmp_path / "work" / "local" / "config.toml").write_text('log_level = "ERROR"\n')
        assert Settings().log_level == "ERROR"

    def test_the_file_of_the_user_still_sets_what_the_local_one_leaves_out(
        self, tmp_path: Path
    ) -> None:
        _user(tmp_path, "open_browser = true\n")
        (tmp_path / "work" / "local").mkdir()
        (tmp_path / "work" / "local" / "config.toml").write_text('log_level = "ERROR"\n')
        assert Settings().open_browser is True


class TestWhatTheFileBeats:
    def test_the_shipped_file(self, tmp_path: Path) -> None:
        _user(tmp_path, 'log_level = "DEBUG"\n')
        assert Settings().log_level == "DEBUG"

    def test_the_file_the_variable_names(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        deployed = tmp_path / "deploy.toml"
        deployed.write_text('log_level = "WARNING"\n', encoding="utf-8")
        monkeypatch.setenv("PUNCHLIST_CONFIG_FILE", str(deployed))
        _user(tmp_path, 'log_level = "DEBUG"\n')
        assert Settings().log_level == "DEBUG"

    def test_the_file_the_variable_names_still_sets_what_the_user_leaves_out(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        deployed = tmp_path / "deploy.toml"
        deployed.write_text("open_browser = true\n", encoding="utf-8")
        monkeypatch.setenv("PUNCHLIST_CONFIG_FILE", str(deployed))
        _user(tmp_path, 'log_level = "DEBUG"\n')
        assert Settings().open_browser is True


class TestWithNoFile:
    def test_the_three_defaults_hold(self) -> None:
        settings = Settings()
        assert (settings.log_level, settings.open_browser, settings.login_wait_seconds) == (
            "INFO",
            False,
            300.0,
        )

    def test_the_three_defaults_hold_with_an_empty_punchlist_folder(self, tmp_path: Path) -> None:
        (tmp_path / "xdg" / "punchlist").mkdir(parents=True)
        settings = Settings()
        assert (settings.log_level, settings.open_browser, settings.login_wait_seconds) == (
            "INFO",
            False,
            300.0,
        )


class TestWhereTheFileIsFound:
    def test_under_the_home_folder_when_the_variable_is_unset(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("XDG_CONFIG_HOME")
        _write(tmp_path / "home" / ".config", 'log_level = "DEBUG"\n')
        assert Settings().log_level == "DEBUG"

    def test_under_the_home_folder_when_the_variable_is_empty(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("XDG_CONFIG_HOME", "")
        _write(tmp_path / "home" / ".config", 'log_level = "DEBUG"\n')
        assert Settings().log_level == "DEBUG"

    def test_not_under_the_home_folder_when_the_variable_is_set(self, tmp_path: Path) -> None:
        _write(tmp_path / "home" / ".config", 'log_level = "DEBUG"\n')
        assert Settings().log_level == "INFO"

    def test_read_again_when_the_variable_moves(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _user(tmp_path, 'log_level = "DEBUG"\n')
        Settings()
        _write(tmp_path / "other", 'log_level = "ERROR"\n')
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "other"))
        assert Settings().log_level == "ERROR"
