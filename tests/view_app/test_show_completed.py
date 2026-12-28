"""The shell of the view gives the view the setting show_completed: the completed tasks are shown
or not, and x on an open task takes it out of the column when they are not."""

import asyncio
from collections.abc import Sequence

import pytest
from textual.widgets import Static

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view


def _task(id: str, position: str, *, done: bool = False, hidden: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, position, hidden, ())


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Trips", ""),
            (
                _task("a", "1"),
                _task("b", "2"),
                _task("c", "3", done=True, hidden=True),
                _task("f", "4", hidden=True),
            ),
        ),
    )
)


def _tasks(keys: Sequence[str], show_completed: bool | None) -> str:
    """The column of the tasks after the keys; the app is given the setting when one is named."""

    async def drive() -> str:
        if show_completed is None:
            app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "new")
        else:
            app = ViewApp(
                _STORE,
                Sync.LOCAL_ONLY,
                lambda store: None,
                lambda: "new",
                show_completed=show_completed,
            )
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            return str(app.query_one("#tasks", Static).render())

    return asyncio.run(drive())


class TestWithTrue:
    def test_the_completed_task_google_marks_hidden_is_drawn_below_the_open_ones(self) -> None:
        assert _tasks(["l"], True) == "> [ ] a\n  [ ] b\n  [x] c"


class TestWithFalse:
    def test_no_completed_task_is_drawn(self) -> None:
        assert _tasks(["l"], False) == "> [ ] a\n  [ ] b"

    def test_x_takes_the_task_out_of_the_column(self) -> None:
        assert _tasks(["l", "x"], False) == "> [ ] b"

    def test_u_brings_the_task_back(self) -> None:
        assert _tasks(["l", "x", "u"], False) == "> [ ] a\n  [ ] b"


class TestWithNoSetting:
    def test_the_completed_task_google_marks_hidden_is_drawn(self) -> None:
        assert _tasks(["l"], None) == "> [ ] a\n  [ ] b\n  [x] c"
