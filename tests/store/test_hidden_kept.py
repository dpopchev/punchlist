"""The store keeps a hidden task as it was: read, written and past the move of a task."""

import pytest

from punchlist.store import (
    Store,
    StoredList,
    store_from_text,
    store_to_text,
    with_moved_down_task,
    with_moved_up_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, position: str, *, hidden: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, position, hidden, ())


# Shown in the first task list: a, c; the hidden b stands between them. The second holds b alone.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "One", ""),
            (_task("a", "1"), _task("b", "2", hidden=True), _task("c", "3")),
        ),
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1", hidden=True),)),
    )
)


def _hidden(store: Store, list_index: int) -> list[Task]:
    """The hidden tasks of one task list of the store."""
    return [task for task in store.lists[list_index].tasks if task.hidden]


def test_a_hidden_task_is_read_back_as_it_was_written() -> None:
    assert store_from_text(store_to_text(_STORE)) == _STORE


def test_a_hidden_task_is_still_hidden_after_the_text_is_read() -> None:
    assert _hidden(store_from_text(store_to_text(_STORE)), 1)[0].hidden is True


def test_a_down_move_leaves_every_hidden_task_as_it_was() -> None:
    assert _hidden(with_moved_down_task(_STORE, 0, 0), 0) == _hidden(_STORE, 0)


def test_an_up_move_leaves_every_hidden_task_as_it_was() -> None:
    assert _hidden(with_moved_up_task(_STORE, 0, 1), 0) == _hidden(_STORE, 0)


def test_a_move_keeps_the_tasks_of_the_task_list_in_the_same_number() -> None:
    assert len(with_moved_down_task(_STORE, 0, 0).lists[0].tasks) == 3


def test_a_move_leaves_the_other_task_list_with_its_hidden_task_as_it_was() -> None:
    assert with_moved_down_task(_STORE, 0, 0).lists[1] == _STORE.lists[1]


def test_a_move_in_a_task_list_of_hidden_tasks_alone_changes_nothing() -> None:
    assert with_moved_down_task(_STORE, 1, 0) == _STORE


def test_the_moved_store_is_written_with_its_hidden_task() -> None:
    moved = store_from_text(store_to_text(with_moved_down_task(_STORE, 0, 0)))
    assert _hidden(moved, 0) == _hidden(_STORE, 0)
