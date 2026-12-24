"""The criterion of S-0007 that holds on: punch with no store says so and exits 1.

Through the run of the overview with fakes and the parser, never main(); the data is invented,
so no test reaches Google or opens a browser. The task lists on screen are the criterion of
S-0012, in test_view.
"""

import pytest

from punchlist.cli import build_parser
from punchlist.overview import NOTHING_PULLED, run
from punchlist.store import Store

pytestmark = pytest.mark.functional


class _NoStore:
    """One run of the overview over a store with no task list, every effect a fake."""

    def __init__(self) -> None:
        self.shown: list[Store] = []
        self.said: list[str] = []
        self.status = run(
            lambda: Store(),
            token_is_stored=lambda: False,
            show=lambda store, sync: self.shown.append(store),
            out=self.said.append,
        )


class TestWithNoStore:
    def test_the_line_says_nothing_is_pulled(self) -> None:
        assert _NoStore().said == [NOTHING_PULLED]

    def test_no_view_is_opened(self) -> None:
        assert _NoStore().shown == []

    def test_the_status_is_not_0(self) -> None:
        assert _NoStore().status != 0


class TestTheLoginCommand:
    def test_the_command_is_login(self) -> None:
        assert build_parser(False).parse_args(["login"]).command == "login"

    def test_browser_is_taken_by_login(self) -> None:
        assert build_parser(False).parse_args(["login", "--browser"]).browser is True
