"""The log level of the settings: a name logging knows, in capitals, and no other word.

Hermetic: the working folder, HOME and XDG_CONFIG_HOME are all under tmp_path, so no file of a
real user is read; every file and every value is invented.
"""

from pathlib import Path

import pytest

from punchlist.config import ConfigError, LogLevel, get_settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment

_VARIABLES = (
    "PUNCHLIST_CONFIG_FILE",
    "PUNCHLIST_LOG_LEVEL",
    "PUNCHLIST_OPEN_BROWSER",
    "PUNCHLIST_LOGIN_WAIT_SECONDS",
)
_BAD_LEVEL = "the setting log_level cannot be read: "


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


def _user(tmp_path: Path, text: str) -> Path:
    """Write the config.toml of the user and return its path."""
    path = tmp_path / "xdg" / "punchlist" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    return path


def _local(tmp_path: Path, name: str, text: str) -> None:
    """Write local/NAME under the working folder."""
    (tmp_path / "work" / "local").mkdir(exist_ok=True)
    (tmp_path / "work" / "local" / name).write_text(text, encoding="utf-8")


def _failure() -> ConfigError:
    with pytest.raises(ConfigError) as caught:
        get_settings()
    return caught.value


class TestTheNamesOfTheLevels:
    @pytest.mark.parametrize("name", list(LogLevel))
    def test_a_name_logging_knows_is_accepted(
        self, name: LogLevel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PUNCHLIST_LOG_LEVEL", name)
        assert get_settings().log_level == name


class TestAWordThatIsNoLevelInTheVariable:
    @pytest.fixture(autouse=True)
    def _variable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PUNCHLIST_LOG_LEVEL", "nonsense")

    def test_the_variable_is_named(self) -> None:
        assert _failure().where == "PUNCHLIST_LOG_LEVEL"

    def test_the_line_names_the_setting_and_says_it_cannot_be_read(self) -> None:
        assert str(_failure()).startswith(f"PUNCHLIST_LOG_LEVEL: {_BAD_LEVEL}")

    def test_the_line_is_one_line(self) -> None:
        assert "\n" not in str(_failure())

    def test_the_line_holds_no_value(self) -> None:
        assert "nonsense" not in str(_failure())


class TestALowercaseNameIsNoLevel:
    def test_the_variable_is_named(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PUNCHLIST_LOG_LEVEL", "debug")
        assert _failure().where == "PUNCHLIST_LOG_LEVEL"


class TestAWordThatIsNoLevelInAFile:
    def test_in_the_file_of_the_user_its_path_is_named(self, tmp_path: Path) -> None:
        path = _user(tmp_path, 'log_level = "nonsense"\n')
        assert _failure().where == str(path)

    def test_in_the_file_of_the_user_the_line_names_the_setting(self, tmp_path: Path) -> None:
        path = _user(tmp_path, 'log_level = "nonsense"\n')
        assert str(_failure()).startswith(f"{path}: {_BAD_LEVEL}")

    def test_in_the_local_file_it_is_named_local(self, tmp_path: Path) -> None:
        _local(tmp_path, "config.toml", 'log_level = "nonsense"\n')
        assert _failure().where == "local/config.toml"

    def test_in_the_local_env_file_it_is_named_local(self, tmp_path: Path) -> None:
        _local(tmp_path, ".env", "PUNCHLIST_LOG_LEVEL=nonsense\n")
        assert _failure().where == "local/.env"


class TestTheHighestSourceHoldingTheLevelIsNamed:
    def test_a_word_in_the_variable_is_named_above_a_good_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _user(tmp_path, 'log_level = "DEBUG"\n')
        monkeypatch.setenv("PUNCHLIST_LOG_LEVEL", "nonsense")
        assert _failure().where == "PUNCHLIST_LOG_LEVEL"

    def test_a_good_variable_over_a_word_in_a_file_is_no_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _user(tmp_path, 'log_level = "nonsense"\n')
        monkeypatch.setenv("PUNCHLIST_LOG_LEVEL", "ERROR")
        assert get_settings().log_level == "ERROR"


class TestAFailureIsNotCached:
    def test_the_fixed_variable_is_read_by_the_next_call(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PUNCHLIST_LOG_LEVEL", "nonsense")
        _failure()
        monkeypatch.setenv("PUNCHLIST_LOG_LEVEL", "DEBUG")
        assert get_settings().log_level == "DEBUG"
