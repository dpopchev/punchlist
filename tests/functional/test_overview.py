"""The criterion of S-0007: gtasks opens the task lists from the store in the terminal.

Through OverviewApp with the test driver of Textual, the run of the overview with fakes and the
parser, never main(); the data is invented, so no test reaches Google or opens a browser.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.cli import build_parser
from punchlist.overview import NOTHING_PULLED, run
from punchlist.overview_app import OverviewApp
from punchlist.store import Store, StoredList
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_STORE = Store(
    (
        StoredList(TaskList("l1", "Home", ""), ()),
        StoredList(TaskList("l2", "Work", ""), ()),
    )
)


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the text of the Static and the return code of the app."""

    text: str
    return_code: int | None


def _scenario(keys: Sequence[str]) -> _Seen:
    """Open the view of the store, press the keys, and return what it showed."""

    async def drive() -> _Seen:
        app = OverviewApp(_STORE)
        async with app.run_test() as pilot:
            await pilot.pause()
            if keys:
                await pilot.press(*keys)
            await pilot.pause()
            text = str(app.query_one("#lists", Static).render())
        return _Seen(text, app.return_code)

    return asyncio.run(drive())


class TestTheViewOfAStoreWrittenByAPull:
    def test_the_titles_of_the_task_lists_are_shown(self) -> None:
        assert _scenario([]).text == "> Home\n  Work"

    def test_j_moves_the_selection_down(self) -> None:
        assert _scenario(["j"]).text == "  Home\n> Work"

    def test_k_moves_the_selection_up(self) -> None:
        assert _scenario(["j", "k"]).text == "> Home\n  Work"

    def test_q_leaves_with_0(self) -> None:
        assert _scenario(["q"]).return_code == 0


class _NoStore:
    """One run of the overview over a store with no task list, every effect a fake."""

    def __init__(self) -> None:
        self.shown: list[Store] = []
        self.said: list[str] = []
        self.status = run(lambda: Store(), show=self.shown.append, out=self.said.append)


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
