"""The browser option of the gtasks command: it overrides the setting for one run only."""

import pytest

from gtasks.login import build_parser

pytestmark = pytest.mark.command


class TestBrowserOptionWithTheSettingOff:
    def test_the_option_is_off_when_not_given(self) -> None:
        assert build_parser(False).parse_args([]).browser is False

    def test_the_option_is_on_when_given(self) -> None:
        assert build_parser(False).parse_args(["--browser"]).browser is True


class TestBrowserOptionWithTheSettingOn:
    def test_the_option_is_on_when_not_given(self) -> None:
        assert build_parser(True).parse_args([]).browser is True
