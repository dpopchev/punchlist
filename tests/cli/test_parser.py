"""The parser of the gtasks command: the browser option and the pull command."""

import pytest

from gtasks.cli import build_parser

pytestmark = pytest.mark.command


class TestBrowserOptionWithTheSettingOff:
    def test_the_option_is_off_when_not_given(self) -> None:
        assert build_parser(False).parse_args([]).browser is False

    def test_the_option_is_on_when_given(self) -> None:
        assert build_parser(False).parse_args(["--browser"]).browser is True


class TestBrowserOptionWithTheSettingOn:
    def test_the_option_is_on_when_not_given(self) -> None:
        assert build_parser(True).parse_args([]).browser is True


class TestThePullCommand:
    def test_the_command_is_pull_when_given(self) -> None:
        assert build_parser(False).parse_args(["pull"]).command == "pull"

    def test_there_is_no_command_when_none_is_given(self) -> None:
        assert build_parser(False).parse_args([]).command is None
