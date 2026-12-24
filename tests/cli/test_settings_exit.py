"""The command-line module meeting a setting that cannot be read: one line, exit 1, no Traceback.

Through the function that loads the settings, with a fake loader and a fake console line; main()
is never run.
"""

import pytest

from punchlist.cli import load_settings_or_exit
from punchlist.config import ConfigError, Settings

pytestmark = pytest.mark.command

_SETTINGS = Settings.model_construct()


def _unreadable() -> Settings:
    raise ConfigError("/invented/config.toml", "the setting open_browser cannot be read: no")


class TestASettingThatCannotBeRead:
    def test_the_line_of_the_error_is_given_to_the_console(self) -> None:
        lines: list[str] = []
        with pytest.raises(SystemExit):
            load_settings_or_exit(_unreadable, lines.append)
        assert lines == ["/invented/config.toml: the setting open_browser cannot be read: no"]

    def test_the_exit_status_is_one(self) -> None:
        with pytest.raises(SystemExit) as caught:
            load_settings_or_exit(_unreadable, lambda line: None)
        assert caught.value.code == 1


class TestSettingsThatCanBeRead:
    def test_they_are_returned(self) -> None:
        assert load_settings_or_exit(lambda: _SETTINGS, lambda line: None) is _SETTINGS

    def test_nothing_is_given_to_the_console(self) -> None:
        lines: list[str] = []
        load_settings_or_exit(lambda: _SETTINGS, lines.append)
        assert lines == []
