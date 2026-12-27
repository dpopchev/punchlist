"""The criterion of B-0014: x pressed twice on a completed task keeps the completed time it had.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, pressing keys, with a
fake save that keeps what was saved. The data is invented: the one task list holds one completed
task, which carries a completed time as Google gives it.
"""

import asyncio
from collections.abc import Sequence

import pytest

from punchlist.store import Store, StoredList
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_DONE_AT = "2026-01-02T10:00:00.000Z"
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Errands", ""),
            (
                Task(
                    "b",
                    "Bravo done",
                    "",
                    TaskStatus.COMPLETED,
                    None,
                    _DONE_AT,
                    "",
                    None,
                    "20",
                    False,
                    (),
                ),
            ),
        ),
    )
)

# Strict: the fault of B-0014 holds until its fix; the Task that makes the fix removes this mark.
_NOT_YET = pytest.mark.xfail(strict=True, reason="B-0014: a second x gives no completed time back")


def _last_saved(keys: Sequence[str]) -> Store:
    """The last store the keys saved, the empty store when they saved none."""
    saved: list[Store] = []

    async def drive() -> None:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, saved.append, lambda: "new")
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()

    asyncio.run(drive())
    return saved[-1] if saved else Store()


@_NOT_YET
def test_the_task_saved_twice_marked_holds_the_completed_time_it_had() -> None:
    assert _last_saved(["l", "x", "x"]).lists[0].tasks[0].completed == _DONE_AT
