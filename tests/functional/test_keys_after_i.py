"""The criterion of B-0016: the keys that reach the view in one write after i are typed in the row.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, a fake save that keeps
what was saved; never main(). The driver delivers a key and waits for the app to be idle before the
next one, which no terminal does, so the keys of one write are delivered here by `simulate_key`,
called for each of them with no wait between: all are in the queue of the app before the first is
read, as a read of a terminal that holds the whole burst leaves them. The data is invented: one
task list with one open task. The focus is on the task lists at the start, or on the tasks after l.
"""

import asyncio

import pytest
from textual.widgets import Input

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_TASK = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "10", False, ())
_STORE = Store((StoredList(TaskList("l1", "Errands", ""), (_TASK,), None),))


def _burst(keys: list[str], *, on_tasks: bool = False) -> tuple[Store, str | None]:
    """Focus the task lists, or the tasks, then deliver the keys in one burst; give the last store
    saved and the text of the row of the title at the end, None when the row is closed."""
    saved: list[Store] = []

    async def drive() -> str | None:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "n1")
        async with app.run_test() as pilot:
            if on_tasks:
                await pilot.press("l")
            for key in keys:
                app.simulate_key(key)
            await pilot.pause()
            row = app.query_one("#title", Input)
            return row.value if row.display else None

    text = asyncio.run(drive())
    return (saved[-1] if saved else _STORE, text)


_I_X_ENTER = ["i", "X", "enter"]


class TestKeysOfOneWriteAfterIOnTheTaskLists:
    def test_the_task_list_title_ends_in_the_key_typed(self) -> None:
        assert _burst(_I_X_ENTER)[0].lists[0].task_list.title == "ErrandsX"

    def test_the_row_is_closed_at_the_end(self) -> None:
        assert _burst(_I_X_ENTER)[1] is None

    def test_the_row_holds_the_title_with_the_key_typed_while_no_enter_came(self) -> None:
        assert _burst(["i", "X"])[1] == "ErrandsX"


class TestKeysOfOneWriteAfterIOnTheTasks:
    def test_the_task_title_ends_in_the_key_typed(self) -> None:
        assert _burst(_I_X_ENTER, on_tasks=True)[0].lists[0].tasks[0].title == "AlphaX"

    def test_the_row_is_closed_at_the_end(self) -> None:
        assert _burst(_I_X_ENTER, on_tasks=True)[1] is None

    def test_the_row_holds_the_title_with_the_key_typed_while_no_enter_came(self) -> None:
        assert _burst(["i", "X"], on_tasks=True)[1] == "AlphaX"
