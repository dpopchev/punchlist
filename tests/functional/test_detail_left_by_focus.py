"""The criterion of B-0030: a detail the focus has left is drawn from its first row, its title.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save, never main(); the data is invented. The task list Errands holds Golf, with 60 lines of
notes and a due date (64 rows in its detail, longer than the 21 rows the frame leaves it), and
Bravo, with one line of notes. The tests that fail today are strict xfail marks, which the Task
that draws the detail from its first row removes.
"""

import asyncio

import pytest
from textual.geometry import Region
from textual.widgets import Static

from punchlist.store import Store, StoredList, pulled_store
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_FAILS_TODAY = pytest.mark.xfail(
    strict=True, reason="B-0030: the detail the focus has left starts at the field selected"
)


def _task(id: str, title: str, notes: str, due: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, notes, TaskStatus.NEEDS_ACTION, due, None, "", None, position, False, ())


def _notes(name: str, lines: int) -> str:
    """The notes of `lines` lines, each its name and its number: `Golf note row 01`."""
    return "\n".join(f"{name} note row {number:02d}" for number in range(1, lines + 1))


_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(
                TaskList("l1", "Errands", ""),
                (
                    _task("g", "Golf", _notes("Golf", 60), "2027-03-01T00:00:00.000Z", "10"),
                    _task("b", "Bravo", "Short note", "2027-02-01T00:00:00.000Z", "20"),
                ),
            ),
        )
    ),
)
_TO_GOLF = ["l", "l"]
_TO_BRAVO = ["l", "j", "l"]
_HALF_DOWN = "ctrl+d"


def _painted(widget: Static) -> list[str]:
    """The rows the column paints inside its padding, the empty ones left out."""
    outer = widget.outer_size
    strips = widget.render_lines(Region(0, 0, outer.width, outer.height))
    start = 1 + bool(widget.styles.border_left[0])
    rows = [strip.text[start:-1].rstrip() for strip in strips]
    return [row for row in rows if row]


def _detail_rows(keys: list[str]) -> list[str]:
    """Open the view of the store in 80 by 24, press the keys, and read the rows of the detail."""

    async def drive() -> list[str]:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "new")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            return _painted(app.query_one("#detail", Static))

    return asyncio.run(drive())


class TestTheDetailTheFocusHasLeft:
    @_FAILS_TODAY
    def test_h_after_j_j_k_draws_the_title_as_the_first_row(self) -> None:
        assert _detail_rows([*_TO_GOLF, "j", "j", "k", "h"])[0] == "Title: Golf"

    @_FAILS_TODAY
    def test_h_after_a_scroll_draws_the_title_as_the_first_row(self) -> None:
        assert _detail_rows([*_TO_GOLF, "j", "k", _HALF_DOWN, "h"])[0] == "Title: Golf"

    def test_h_after_j_alone_draws_the_title_as_the_first_row(self) -> None:
        assert _detail_rows([*_TO_GOLF, "j", "h"])[0] == "Title: Golf"

    def test_a_detail_that_fits_its_column_is_drawn_from_its_title_after_h(self) -> None:
        assert _detail_rows([*_TO_BRAVO, "j", "j", "k", "h"])[0] == "Title: Bravo"

    def test_with_the_focus_on_the_detail_j_j_k_still_draws_the_notes_first(self) -> None:
        assert _detail_rows([*_TO_GOLF, "j", "j", "k"])[0] == "Notes:"
