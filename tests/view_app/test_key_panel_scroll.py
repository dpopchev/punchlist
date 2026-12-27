"""The shell of the view over j and k in the panel of the keys: they scroll it, nothing else does.

Through ViewApp with the test driver of Textual in a terminal of 80 by 12, which the list of keys
does not fit, so the box of the panel, the container with the id `keys-scroll`, has rows to scroll;
the panel is pushed here as the key that opens it will push it.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.containers import VerticalScroll
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import KeysScreen, ViewApp

pytestmark = pytest.mark.view

_TASK = Task("a", "a", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "10", False, ())
_STORE = Store((StoredList(TaskList("l1", "Trips", ""), (_TASK,)),))


@dataclass(frozen=True)
class _Seen:
    """How far the box of the panel is scrolled and the most it can be, and the view behind it."""

    scrolled: float
    most: float
    tasks: str
    saved: tuple[Store, ...]


def _seen(keys: Sequence[str], before: Sequence[str] = ()) -> _Seen:
    """Run the app in 80 by 12 with a fake save, press `before`, push the panel, press the keys one
    at a time, and read the box."""
    saved: list[Store] = []

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n1")
        async with app.run_test(size=(80, 12)) as pilot:
            await pilot.pause()
            for key in before:
                await pilot.press(key)
            await app.push_screen(KeysScreen())
            await pilot.pause()
            for key in keys:
                await pilot.press(key)
                await pilot.pause()
            box = app.screen.query_one("#keys-scroll", VerticalScroll)
            tasks = str(app.screen_stack[0].query_one("#tasks", Static).render())
            return _Seen(box.scroll_y, box.max_scroll_y, tasks, tuple(saved))

    return asyncio.run(drive())


class TestJScrollsDown:
    def test_the_list_does_not_fit_the_terminal(self) -> None:
        assert _seen([]).most > 0

    def test_one_j_scrolls_one_row(self) -> None:
        assert _seen(["j"]).scrolled == 1

    def test_two_j_scroll_two_rows(self) -> None:
        assert _seen(["j", "j"]).scrolled == 2

    def test_j_stops_at_the_last_row(self) -> None:
        seen = _seen(["j"] * 60)
        assert seen.scrolled == seen.most


class TestKScrollsUp:
    def test_k_goes_back_one_row(self) -> None:
        assert _seen(["j", "j", "k"]).scrolled == 1

    def test_k_at_the_top_stays_there(self) -> None:
        assert _seen(["k"]).scrolled == 0

    def test_k_leaves_the_last_row_one_row_up(self) -> None:
        seen = _seen([*(["j"] * 60), "k"])
        assert seen.scrolled == seen.most - 1


class TestNothingElseScrollsOrActs:
    def test_an_arrow_key_scrolls_nothing(self) -> None:
        assert _seen(["down"]).scrolled == 0

    def test_j_moves_nothing_behind_the_panel(self) -> None:
        assert _seen(["j"], ["l"]).tasks == "> [ ] a"

    def test_j_and_k_save_nothing(self) -> None:
        assert _seen(["j", "k"]).saved == ()
