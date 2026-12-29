"""The shell of the view gives x the setting after_done: the selection stays on the row or goes."""

import asyncio
from collections.abc import Sequence

import pytest
from textual.widgets import Static

from punchlist.after_done import AfterDone
from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.view


def _task(id: str, position: str) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store(
    (StoredList(TaskList("l1", "Trips", ""), (_task("a", "1"), _task("b", "2"), _task("c", "3"))),)
)


def _tasks(keys: Sequence[str], after_done: AfterDone | None) -> str:
    """The column of the tasks after the keys; the app is given the setting when one is named."""

    async def drive() -> str:
        if after_done is None:
            app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "new")
        else:
            app = ViewApp(
                _STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "new", after_done=after_done
            )
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            return str(app.query_one("#tasks", Static).render())

    return asyncio.run(drive())


class TestXWithStay:
    def test_the_task_that_takes_the_row_is_selected(self) -> None:
        assert _tasks(["l", "j", "x"], AfterDone.STAY) == "  [ ] a\n> [ ] c\n  [x] b"

    def test_a_second_x_marks_the_next_task(self) -> None:
        assert _tasks(["l", "x", "j", "x"], AfterDone.STAY) == "  [ ] b\n> [x] a\n  [x] c"


class TestXWithFollow:
    def test_the_selection_goes_with_the_task(self) -> None:
        assert _tasks(["l", "x"], AfterDone.FOLLOW) == "  [ ] b\n  [ ] c\n> [x] a"

    def test_a_second_x_opens_the_same_task_again(self) -> None:
        assert _tasks(["l", "x", "x"], AfterDone.FOLLOW) == "> [ ] a\n  [ ] b\n  [ ] c"


class TestXWithNoSetting:
    def test_the_selection_stays_on_the_row(self) -> None:
        assert _tasks(["l", "j", "x"], None) == "  [ ] a\n> [ ] c\n  [x] b"


class TestUAfterX:
    @pytest.mark.parametrize("after_done", list(AfterDone))
    def test_the_column_comes_back_as_it_was_with_its_selection(
        self, after_done: AfterDone
    ) -> None:
        assert _tasks(["l", "j", "x", "k", "u"], after_done) == "  [ ] a\n> [ ] b\n  [ ] c"
