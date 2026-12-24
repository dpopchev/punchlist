"""The criterion of S-0009: Enter on a task shows its detail, a lacking part left out, h returns.

Through OverviewApp with the test driver of Textual, never main(); the data is invented, so no
test reaches Google or opens a browser.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.widgets import Static

from punchlist.overview_app import OverviewApp
from punchlist.store import Store, StoredList
from punchlist.task import Link, Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_FULL = Task(
    "t1",
    "Plan trip",
    "Book the hotel",
    TaskStatus.NEEDS_ACTION,
    "2026-12-31T00:00:00.000Z",
    None,
    "",
    None,
    "1",
    False,
    (Link("email", "Map", "http://x.test/map"),),
)
_BARE = Task("t2", "Pay rent", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "2", False, ())
_OTHER = Task("t3", "Buy milk", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())

_STORE = Store(
    (
        StoredList(TaskList("l1", "Trips", ""), (_FULL, _BARE)),
        StoredList(TaskList("l2", "Errands", ""), (_OTHER,)),
    )
)


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the text of the screen in front, its screens, the return code."""

    text: str
    screens: int
    return_code: int | None


def _scenario(keys: Sequence[str]) -> _Seen:
    """Open the view of the store, press the keys, and return what the screen in front showed."""

    async def drive() -> _Seen:
        app = OverviewApp(_STORE)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            if app.return_code is None:
                text = "".join(str(s.render()) for s in app.screen.query(Static))
            else:
                text = ""
            screens = len(app.screen_stack)
        return _Seen(text, screens, app.return_code)

    return asyncio.run(drive())


class TestTheDetailShowsTheParts:
    def test_a_task_with_every_part_shows_each_of_them(self) -> None:
        assert _scenario(["enter", "enter"]).text == (
            "Title: Plan trip\nNotes:\n  Book the hotel\nDue: 2026-12-31\nStatus: open\n"
            "Links:\n  Map: http://x.test/map"
        )

    def test_a_task_lacking_notes_due_date_and_links_leaves_them_out(self) -> None:
        assert _scenario(["enter", "j", "enter"]).text == "Title: Pay rent\nStatus: open"


class TestHReturns:
    def test_h_returns_to_the_tasks_with_the_selected_task_marked(self) -> None:
        assert _scenario(["enter", "j", "enter", "h"]).text == "  [ ] Plan trip\n> [ ] Pay rent"

    def test_h_again_returns_to_the_task_lists_with_their_selection_kept(self) -> None:
        assert _scenario(["j", "enter", "enter", "h", "h"]).text == "  Trips\n> Errands"


class TestTheKeysOnTheDetail:
    def test_j_leaves_the_selection_of_the_tasks_alone(self) -> None:
        assert _scenario(["enter", "enter", "j", "h"]).text == "> [ ] Plan trip\n  [ ] Pay rent"

    def test_k_leaves_the_selection_of_the_tasks_alone(self) -> None:
        assert _scenario(["enter", "j", "enter", "k", "h"]).text == (
            "  [ ] Plan trip\n> [ ] Pay rent"
        )

    def test_enter_opens_no_further_screen(self) -> None:
        assert _scenario(["enter", "enter", "enter"]).screens == 3

    def test_q_leaves_with_the_return_code_0(self) -> None:
        assert _scenario(["enter", "enter", "q"]).return_code == 0
