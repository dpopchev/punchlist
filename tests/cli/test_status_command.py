"""The parser of punch status: the command, and the arguments it refuses."""

import pytest

from punchlist.cli import build_parser

pytestmark = pytest.mark.command


class TestTheStatusCommand:
    def test_the_command_is_status_when_given(self) -> None:
        assert build_parser(False).parse_args(["status"]).command == "status"

    def test_an_option_of_the_pull_is_a_usage_error(self) -> None:
        with pytest.raises(SystemExit) as stopped:
            build_parser(False).parse_args(["status", "--force"])
        assert stopped.value.code == 2

    def test_the_help_of_the_parser_names_it(self) -> None:
        assert "status" in build_parser(False).format_help()
