"""The parser of punch push: the command, its option --dry-run, and the arguments it refuses."""

import pytest

from punchlist.cli import build_parser

pytestmark = pytest.mark.command


class TestThePushCommand:
    def test_the_command_is_push_when_given(self) -> None:
        assert build_parser(False).parse_args(["push"]).command == "push"

    def test_the_dry_run_is_off_when_not_given(self) -> None:
        assert build_parser(False).parse_args(["push"]).dry_run is False

    def test_the_dry_run_is_on_when_given(self) -> None:
        assert build_parser(False).parse_args(["push", "--dry-run"]).dry_run is True

    def test_an_option_of_the_pull_is_a_usage_error(self) -> None:
        with pytest.raises(SystemExit) as stopped:
            build_parser(False).parse_args(["push", "--force"])
        assert stopped.value.code == 2

    def test_the_help_of_the_parser_names_it(self) -> None:
        assert "push" in build_parser(False).format_help()
