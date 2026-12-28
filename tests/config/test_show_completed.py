"""The setting show_completed: true or false, shipped as true, and no other word.

Hermetic: the working folder, HOME and XDG_CONFIG_HOME are all under tmp_path, so no file of a
real user is read; every file and every value is invented.
"""

from pathlib import Path

import pytest

from punchlist.config import ConfigError, get_settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment

_BAD = "the setting show_completed cannot be read: "


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    for variable in ("PUNCHLIST_CONFIG_FILE", "PUNCHLIST_SHOW_COMPLETED"):
        monkeypatch.delenv(variable, raising=False)
    get_settings.cache_clear()


def _user(tmp_path: Path, text: str) -> Path:
    """Write the config.toml of the user and return its path."""
    path = tmp_path / "xdg" / "punchlist" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    return path


def _failure() -> ConfigError:
    with pytest.raises(ConfigError) as caught:
        get_settings()
    return caught.value


class TestTheValues:
    def test_the_shipped_default_is_true(self) -> None:
        assert get_settings().show_completed is True

    def test_the_file_of_the_user_gives_false(self, tmp_path: Path) -> None:
        _user(tmp_path, "show_completed = false\n")
        assert get_settings().show_completed is False

    def test_the_variable_gives_false(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PUNCHLIST_SHOW_COMPLETED", "false")
        assert get_settings().show_completed is False

    def test_the_variable_gives_true(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PUNCHLIST_SHOW_COMPLETED", "true")
        assert get_settings().show_completed is True

    def test_the_variable_beats_the_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _user(tmp_path, "show_completed = false\n")
        monkeypatch.setenv("PUNCHLIST_SHOW_COMPLETED", "true")
        assert get_settings().show_completed is True


class TestAWordThatIsNoValueInTheVariable:
    @pytest.fixture(autouse=True)
    def _variable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PUNCHLIST_SHOW_COMPLETED", "maybe")

    def test_the_variable_is_named(self) -> None:
        assert _failure().where == "PUNCHLIST_SHOW_COMPLETED"

    def test_the_line_names_the_setting_and_says_it_cannot_be_read(self) -> None:
        assert str(_failure()).startswith(f"PUNCHLIST_SHOW_COMPLETED: {_BAD}")

    def test_the_line_is_one_line(self) -> None:
        assert "\n" not in str(_failure())

    def test_the_line_holds_no_value(self) -> None:
        assert "maybe" not in str(_failure())


class TestAWordThatIsNoValueInAFile:
    def test_in_the_file_of_the_user_its_path_is_named(self, tmp_path: Path) -> None:
        path = _user(tmp_path, 'show_completed = "maybe"\n')
        assert str(_failure()).startswith(f"{path}: {_BAD}")

    def test_a_number_that_is_no_truth_value_is_no_value(self, tmp_path: Path) -> None:
        path = _user(tmp_path, "show_completed = 2\n")
        assert str(_failure()).startswith(f"{path}: {_BAD}")

    def test_a_good_variable_over_a_word_in_a_file_is_no_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _user(tmp_path, 'show_completed = "maybe"\n')
        monkeypatch.setenv("PUNCHLIST_SHOW_COMPLETED", "false")
        assert get_settings().show_completed is False
