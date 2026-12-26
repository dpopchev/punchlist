"""J and K move the selected task list or task and the window follows it at the edge of the rows."""

import asyncio
from collections.abc import Sequence

import pytest
from textual.geometry import Region
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view


def _task(number: int) -> Task:
    """An invented task, its number in its title and its place."""
    status = TaskStatus.NEEDS_ACTION
    return Task(
        f"t{number}",
        f"Task {number:02d}",
        "",
        status,
        None,
        None,
        "",
        None,
        f"{number:020d}",
        False,
        (),
    )


def _stored_list(number: int) -> StoredList:
    """An invented task list holding 30 tasks."""
    tasks = tuple(_task(task) for task in range(1, 31))
    return StoredList(TaskList(f"l{number}", f"List {number:02d}", ""), tasks)


_STORE = Store(tuple(_stored_list(number) for number in range(1, 26)))


def _reversed(app: ViewApp, column: str) -> str:
    """The text of the column painted in reverse."""
    widget = app.query_one(f"#{column}", Static)
    outer = widget.outer_size
    strips = widget.render_lines(Region(0, 0, outer.width, outer.height))
    painted = "".join(
        segment.text
        for strip in strips
        for segment in strip
        if segment.style is not None and segment.style.reverse
    )
    return painted.strip()


def _after(keys: Sequence[str], column: str) -> str:
    """Open the view in 80 by 12, 9 rows to a column, press the keys, read the reverse."""

    async def drive() -> str:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "new")
        async with app.run_test(size=(80, 12)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            return _reversed(app, column)

    return asyncio.run(drive())


class TestAMovedRowStaysInSight:
    def test_a_task_list_moved_down_from_the_last_row_shown_is_drawn_in_reverse(self) -> None:
        assert _after(["j"] * 8 + ["J"], "lists") == "> List 09"

    def test_a_task_list_moved_up_from_the_first_row_shown_is_drawn_in_reverse(self) -> None:
        assert _after(["j"] * 15 + ["k"] * 8 + ["K"], "lists") == "> List 08"

    def test_a_task_moved_down_from_the_last_row_shown_is_drawn_in_reverse(self) -> None:
        assert _after(["l", *["j"] * 8, "J"], "tasks") == "> [ ] Task 09"

    def test_a_task_moved_up_from_the_first_row_shown_is_drawn_in_reverse(self) -> None:
        assert _after(["l", *["j"] * 15, *["k"] * 8, "K"], "tasks") == "> [ ] Task 08"
