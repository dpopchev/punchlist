"""A setting that cannot be read, said as one ConfigError naming where it is written.

Hermetic: the working folder, HOME and XDG_CONFIG_HOME are all under tmp_path, so no file of a
real user is read; every file and every value is invented.
"""

from pathlib import Path

import pytest

from punchlist.config import ConfigError, get_settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment

_VARIABLES = (
    "PUNCHLIST_CONFIG_FILE",
    "PUNCHLIST_LOG_LEVEL",
    "PUNCHLIST_OPEN_BROWSER",
    "PUNCHLIST_LOGIN_WAIT_SECONDS",
)
_BAD_BOOLEAN = "the setting open_browser cannot be read: "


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


class TestAFileOfTheUserThatIsNoToml:
    @pytest.fixture
    def path(self, tmp_path: Path) -> Path:
        return _user(tmp_path, "log_level = \n")

    def test_the_path_of_the_file_is_named(self, path: Path) -> None:
        assert _failure().where == str(path)

    def test_the_reason_says_it_is_no_toml(self, path: Path) -> None:
        assert _failure().what.startswith("not valid TOML: ")

    def test_the_line_is_one_line(self, path: Path) -> None:
        assert "\n" not in str(_failure())


class TestAFileOfTheUserThatIsNoText:
    def test_the_path_of_the_file_is_named(self, tmp_path: Path) -> None:
        path = tmp_path / "xdg" / "punchlist" / "config.toml"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"\xff\xfe\x00")
        assert _failure().where == str(path)


class TestTheLocalFileThatIsNoToml:
    def test_the_local_path_is_named(self, tmp_path: Path) -> None:
        _local(tmp_path, "config.toml", "log_level = \n")
        assert _failure().where == "local/config.toml"


class TestAValueOfTheWrongTypeInTheFileOfTheUser:
    @pytest.fixture
    def path(self, tmp_path: Path) -> Path:
        return _user(tmp_path, 'open_browser = "maybe"\n')

    def test_the_path_of_the_file_is_named(self, path: Path) -> None:
        assert _failure().where == str(path)

    def test_the_line_names_the_file_and_the_setting(self, path: Path) -> None:
        assert str(_failure()).startswith(f"{path}: {_BAD_BOOLEAN}")


class TestAValueOfTheWrongTypeElsewhere:
    def test_in_a_variable_the_variable_is_named(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PUNCHLIST_OPEN_BROWSER", "perhaps")
        assert _failure().where == "PUNCHLIST_OPEN_BROWSER"

    def test_in_the_local_file_the_local_path_is_named(self, tmp_path: Path) -> None:
        _local(tmp_path, "config.toml", 'login_wait_seconds = "soon"\n')
        assert _failure().where == "local/config.toml"

    def test_in_the_local_env_file_that_file_is_named(self, tmp_path: Path) -> None:
        _local(tmp_path, ".env", "PUNCHLIST_OPEN_BROWSER=perhaps\n")
        assert _failure().where == "local/.env"

    def test_in_the_file_of_the_variable_that_file_is_named(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        deployed = tmp_path / "deploy.toml"
        deployed.write_text('open_browser = "maybe"\n', encoding="utf-8")
        monkeypatch.setenv("PUNCHLIST_CONFIG_FILE", str(deployed))
        assert _failure().where == str(deployed)


class TestTwoSourcesHoldTheSameSetting:
    def test_the_higher_one_is_named_when_it_is_wrong(self, tmp_path: Path) -> None:
        _user(tmp_path, "open_browser = true\n")
        _local(tmp_path, "config.toml", 'open_browser = "maybe"\n')
        assert _failure().where == "local/config.toml"

    def test_the_higher_one_is_named_when_both_are_wrong(self, tmp_path: Path) -> None:
        _user(tmp_path, 'open_browser = "maybe"\n')
        _local(tmp_path, "config.toml", 'open_browser = "perhaps"\n')
        assert _failure().where == "local/config.toml"

    def test_a_wrong_value_below_a_good_variable_is_no_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _user(tmp_path, 'open_browser = "maybe"\n')
        monkeypatch.setenv("PUNCHLIST_OPEN_BROWSER", "true")
        assert get_settings().open_browser is True

    def test_a_wrong_value_in_a_lower_file_is_not_blamed_on_the_higher_one(
        self, tmp_path: Path
    ) -> None:
        _user(tmp_path, 'open_browser = "maybe"\n')
        _local(tmp_path, "config.toml", 'log_level = "DEBUG"\n')
        assert _failure().where == str(tmp_path / "xdg" / "punchlist" / "config.toml")


class TestSeveralWrongSettings:
    def test_the_first_in_the_order_of_the_settings_is_named(self, tmp_path: Path) -> None:
        _user(tmp_path, 'login_wait_seconds = "soon"\nopen_browser = "maybe"\n')
        assert _failure().what.startswith(_BAD_BOOLEAN)


class TestAFailureIsNotCached:
    def test_the_fixed_file_is_read_by_the_next_call(self, tmp_path: Path) -> None:
        path = _user(tmp_path, 'open_browser = "maybe"\n')
        _failure()
        path.write_text("open_browser = true\n", encoding="utf-8")
        assert get_settings().open_browser is True
