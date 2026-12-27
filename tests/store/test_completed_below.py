"""A task marked done or open again in the store changes its status alone, never a position."""

import pytest

from punchlist.store import Store, StoredList, with_toggled_task
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, position: str, *, done: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, position, False, ())


_STORE = Store((StoredList(TaskList("l", "L", ""), (_task("a", "1"), _task("b", "2", done=True))),))


def _places(store: Store) -> list[tuple[str, str | None, str]]:
    """The id, the parent and the position of each task of the first task list, in the tuple."""
    return [(task.id, task.parent, task.position) for task in store.lists[0].tasks]


def test_an_open_task_marked_done_keeps_every_position_and_parent() -> None:
    assert _places(with_toggled_task(_STORE, 0, 0)) == _places(_STORE)


def test_a_completed_task_opened_again_keeps_every_position_and_parent() -> None:
    assert _places(with_toggled_task(_STORE, 0, 1)) == _places(_STORE)


def test_the_tasks_stay_in_the_order_of_the_tuple() -> None:
    marked = with_toggled_task(_STORE, 0, 0)
    assert [task.id for task in marked.lists[0].tasks] == ["a", "b"]
