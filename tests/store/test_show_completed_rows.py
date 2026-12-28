"""The rows of a task list of a store with the setting show_completed: false or true.

The row of a change is a row of the shown tasks; with false the completed tasks hold no row.
"""

import pytest

from punchlist.store import (
    Store,
    StoredList,
    with_added_task,
    with_removed_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, position: str, *, done: bool = False, hidden: bool = False) -> Task:
    """An invented task whose title is its id; a completed one holds a completed time."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = "2026-01-02T10:00:00.000Z" if done else None
    return Task(id, id, "", status, None, completed, "", None, position, hidden, ())


# The rows with the setting true are a, b, c, d; with false a and b alone: c is completed and
# hidden, d is completed, f is open and hidden and never a row.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "One", ""),
            (
                _task("a", "1"),
                _task("c", "2", done=True, hidden=True),
                _task("b", "3"),
                _task("d", "4", done=True),
                _task("f", "5", hidden=True),
            ),
        ),
    )
)


def _status(store: Store, id: str) -> TaskStatus:
    """The status of the task with that id in the task list."""
    return next(task.status for task in store.lists[0].tasks if task.id == id)


class TestTheSettingTrue:
    def test_the_third_row_is_a_completed_task_google_marks_hidden(self) -> None:
        opened = with_toggled_task(_STORE, 0, 2, show_completed=True)
        assert _status(opened, "c") is TaskStatus.NEEDS_ACTION

    def test_the_opened_task_is_no_longer_hidden(self) -> None:
        opened = with_toggled_task(_STORE, 0, 2, show_completed=True)
        assert not next(task for task in opened.lists[0].tasks if task.id == "c").hidden


class TestTheSettingFalse:
    def test_the_third_row_is_no_row(self) -> None:
        assert with_toggled_task(_STORE, 0, 2, show_completed=False) is _STORE

    def test_the_second_row_is_the_second_open_task(self) -> None:
        done = with_toggled_task(_STORE, 0, 1, show_completed=False)
        assert _status(done, "b") is TaskStatus.COMPLETED

    def test_deleting_the_second_row_keeps_every_completed_task(self) -> None:
        left = with_removed_task(_STORE, 0, 1, show_completed=False)
        assert [task.id for task in left.lists[0].tasks] == ["a", "c", "d", "f"]

    def test_a_task_added_below_the_second_row_is_the_last_of_the_tuple(self) -> None:
        added = with_added_task(
            _STORE, 0, 1, title="n", task_id="n", below=True, show_completed=False
        )
        assert [task.id for task in added.lists[0].tasks][-1] == "n"
