"""The setting after_done: stay or follow, shipped as stay, and no other word.

Hermetic: the working folder, HOME and XDG_CONFIG_HOME are all under tmp_path, so no file of a
real user is read; every file and every value is invented.
"""

from pathlib import Path

import pytest

from punchlist.after_done import AfterDone
from punchlist.config import ConfigError, get_settings

pytestmark = pytest.mark.edge  # config is an adapter over local files and the environment

_BAD = "the setting after_done cannot be read: "


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    for variable in ("PUNCHLIST_CONFIG_FILE", "PUNCHLIST_AFTER_DONE"):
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
    def test_the_shipped_default_is_stay(self) -> None:
        assert get_settings().after_done is AfterDone.STAY

    def test_the_two_words_are_the_two_values(self) -> None:
        assert [member.value for member in AfterDone] == ["stay", "follow"]

    def test_the_file_of_the_user_gives_follow(self, tmp_path: Path) -> None:
        _user(tmp_path, 'after_done = "follow"\n')
        assert get_settings().after_done is AfterDone.FOLLOW

    def test_the_variable_gives_follow(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PUNCHLIST_AFTER_DONE", "follow")
        assert get_settings().after_done is AfterDone.FOLLOW

    def test_the_variable_beats_the_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _user(tmp_path, 'after_done = "follow"\n')
        monkeypatch.setenv("PUNCHLIST_AFTER_DONE", "stay")
        assert get_settings().after_done is AfterDone.STAY


class TestAWordThatIsNoValueInTheVariable:
    @pytest.fixture(autouse=True)
    def _variable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PUNCHLIST_AFTER_DONE", "nonsense")

    def test_the_variable_is_named(self) -> None:
        assert _failure().where == "PUNCHLIST_AFTER_DONE"

    def test_the_line_names_the_setting_and_says_it_cannot_be_read(self) -> None:
        assert str(_failure()).startswith(f"PUNCHLIST_AFTER_DONE: {_BAD}")

    def test_the_line_is_one_line(self) -> None:
        assert "\n" not in str(_failure())

    def test_the_line_holds_no_value(self) -> None:
        assert "nonsense" not in str(_failure())


class TestAWordThatIsNoValueInAFile:
    def test_in_the_file_of_the_user_its_path_is_named(self, tmp_path: Path) -> None:
        path = _user(tmp_path, 'after_done = "nonsense"\n')
        assert str(_failure()).startswith(f"{path}: {_BAD}")

    def test_a_capital_is_no_value(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PUNCHLIST_AFTER_DONE", "STAY")
        assert _failure().where == "PUNCHLIST_AFTER_DONE"

    def test_a_good_variable_over_a_word_in_a_file_is_no_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _user(tmp_path, 'after_done = "nonsense"\n')
        monkeypatch.setenv("PUNCHLIST_AFTER_DONE", "follow")
        assert get_settings().after_done is AfterDone.FOLLOW
