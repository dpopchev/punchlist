"""The options --mine and --theirs of punch pull: the parser alone, which side each gives and which
options do not go together."""

import pytest

from punchlist.cli import build_parser
from punchlist.side import Side

pytestmark = pytest.mark.command


class TestTheSideOfTheParser:
    def test_there_is_none_when_no_option_is_given(self) -> None:
        assert build_parser(False).parse_args(["pull"]).side is None

    def test_the_option_mine_is_the_side_of_this_machine(self) -> None:
        assert build_parser(False).parse_args(["pull", "--mine"]).side is Side.HERE

    def test_the_option_theirs_is_the_side_of_google(self) -> None:
        assert build_parser(False).parse_args(["pull", "--theirs"]).side is Side.GOOGLE

    def test_the_option_force_gives_no_side(self) -> None:
        assert build_parser(False).parse_args(["pull", "--force"]).side is None


class TestOptionsThatDoNotGoTogether:
    @pytest.mark.parametrize(
        "options",
        [
            ["--mine", "--theirs"],
            ["--theirs", "--mine"],
            ["--mine", "--force"],
            ["--force", "--theirs"],
        ],
        ids=" ".join,
    )
    def test_two_of_them_are_a_usage_error_that_says_so(
        self, options: list[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit):
            build_parser(False).parse_args(["pull", *options])
        assert f"argument {options[1]}: not allowed with argument {options[0]}" in (
            capsys.readouterr().err
        )


class TestTheHelpOfThePull:
    @pytest.fixture
    def shown(self, capsys: pytest.CaptureFixture[str]) -> str:
        """The help of punch pull as one line of words."""
        with pytest.raises(SystemExit):
            build_parser(False).parse_args(["pull", "--help"])
        return " ".join(capsys.readouterr().out.split())

    def test_it_says_what_the_option_mine_keeps(self, shown: str) -> None:
        assert (
            "keep the version of this machine of every task and task list changed on both sides"
        ) in shown

    def test_it_says_what_the_option_theirs_takes(self, shown: str) -> None:
        assert (
            "take the version of Google of every task and task list changed on both sides"
        ) in shown
