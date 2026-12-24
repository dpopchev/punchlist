"""The parser of the gtasks command: the login and its browser option, and the pull command."""

import pytest

from punchlist.cli import build_parser

pytestmark = pytest.mark.command


class TestBrowserOptionWithTheSettingOff:
    def test_the_option_is_off_when_not_given(self) -> None:
        assert build_parser(False).parse_args(["login"]).browser is False

    def test_the_option_is_on_when_given(self) -> None:
        assert build_parser(False).parse_args(["login", "--browser"]).browser is True


class TestBrowserOptionWithTheSettingOn:
    def test_the_option_is_on_when_not_given(self) -> None:
        assert build_parser(True).parse_args(["login"]).browser is True


class TestTheLoginCommand:
    def test_the_command_is_login_when_given(self) -> None:
        assert build_parser(False).parse_args(["login"]).command == "login"

    def test_the_option_at_the_top_level_is_a_usage_error(self) -> None:
        with pytest.raises(SystemExit):
            build_parser(False).parse_args(["--browser"])


class TestThePullCommand:
    def test_the_command_is_pull_when_given(self) -> None:
        assert build_parser(False).parse_args(["pull"]).command == "pull"

    def test_there_is_no_command_when_none_is_given(self) -> None:
        assert build_parser(False).parse_args([]).command is None
