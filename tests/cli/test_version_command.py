"""The version of punch: --version prints the version of the installed package and exits 0.

The metadata of the installed package is read through a fake reader; the real reader, the one
of importlib.metadata, is wired in main() and met by the functional tests of make install.
"""

import pytest

from punchlist.cli import build_parser, installed_version

pytestmark = pytest.mark.command


class TestTheVersionLine:
    def test_it_names_the_command_and_the_version_the_metadata_gives(self) -> None:
        assert installed_version(lambda name: "1.2.3") == "punch 1.2.3"

    def test_it_asks_the_metadata_for_the_distribution_of_the_package(self) -> None:
        asked: list[str] = []

        def read(name: str) -> str:
            asked.append(name)
            return "1.2.3"

        installed_version(read)
        assert asked == ["punchlist"]


class TestTheVersionOption:
    def test_it_prints_the_line_given(self, capsys: pytest.CaptureFixture[str]) -> None:
        with pytest.raises(SystemExit):
            build_parser(False, "punch 1.2.3").parse_args(["--version"])
        assert capsys.readouterr().out == "punch 1.2.3\n"

    def test_it_exits_with_status_0(self) -> None:
        with pytest.raises(SystemExit) as caught:
            build_parser(False, "punch 1.2.3").parse_args(["--version"])
        assert caught.value.code == 0
