"""The line under the columns is cut to the row's width at each paint, with the mark of a cut."""

import asyncio
import errno

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import ELLIPSIS, cut_row
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view

_ROW_CELLS = 78
_FULL_LINE = (
    "The change could not be saved: [Errno 21] Is a directory: "
    "'/invented/store.json.tmp'. The store is as it was."
)


def _task(id: str, position: str) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store((StoredList(TaskList("l1", "Trips", ""), (_task("a", "1"), _task("b", "2"))),))


def _line_after_x(failure: OSError) -> str:
    """The line under the columns at 80 wide after x, with a save that raises `failure`."""

    def save(store: Store) -> None:
        raise failure

    async def drive() -> str:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, save, lambda: "new")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press("l", "x")
            await pilot.pause()
            return str(app.query_one("#sync", Static).render())

    return asyncio.run(drive())


def _long_failure() -> OSError:
    """The error a save gives when the file it stages is a folder: its text is the long one."""
    return OSError(errno.EISDIR, "Is a directory", "/invented/store.json.tmp")


class TestALineLongerThanTheRow:
    def test_the_row_holds_at_most_78_cells(self) -> None:
        assert len(_line_after_x(_long_failure())) <= _ROW_CELLS

    def test_the_row_starts_with_the_words_of_the_change(self) -> None:
        assert _line_after_x(_long_failure()).startswith(
            "The change could not be saved: [Errno 21]"
        )

    def test_the_row_ends_with_the_mark_of_a_cut(self) -> None:
        assert _line_after_x(_long_failure()).endswith(ELLIPSIS)

    def test_the_row_is_the_line_cut_to_78_cells(self) -> None:
        assert _line_after_x(_long_failure()) == cut_row(_FULL_LINE, _ROW_CELLS)


def _line_at_start() -> str:
    """The line under the columns at 80 wide when the app starts, with no key pressed."""

    async def drive() -> str:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "new")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            return str(app.query_one("#sync", Static).render())

    return asyncio.run(drive())


class TestALineThatFitsTheRow:
    def test_it_is_shown_whole(self) -> None:
        assert _line_at_start() == "Local only: no sync is set up."
