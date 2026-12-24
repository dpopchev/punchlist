"""The criterion of S-0007 that holds on: the login command and its option --browser.

Through the parser, never main(); the data is invented, so no test reaches Google or opens a
browser. The view with no store is the criterion of S-0013, in test_local_first.
"""

import pytest

from punchlist.cli import build_parser

pytestmark = pytest.mark.functional


class TestTheLoginCommand:
    def test_the_command_is_login(self) -> None:
        assert build_parser(False).parse_args(["login"]).command == "login"

    def test_browser_is_taken_by_login(self) -> None:
        assert build_parser(False).parse_args(["login", "--browser"]).browser is True
