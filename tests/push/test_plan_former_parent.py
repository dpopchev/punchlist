"""The plan of a push for a task made a subtask whose own subtask went under another task (B-0049):
the subtask is moved out before the move that makes its former task a subtask."""

from collections.abc import Callable

import pytest

from punchlist.push import InsertTask, MoveTask, push_plan
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_added_task,
    with_indented_task,
    with_moved_up_task,
    with_outdented_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_ONE_PARENT = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("s", "Sub", "10", "b"))
_CROSSED = (
    _task("q", "Quebec", "10"),
    _task("r", "Romeo", "20"),
    _task("x", "Xray", "30"),
    _task("x1", "Xray Sub", "10", "x"),
    _task("y", "Yankee", "40"),
    _task("y1", "Yankee Sub", "10", "y"),
)

_Change = Callable[[Store, int, int], Store]
_IN, _OUT, _UP = with_indented_task, with_outdented_task, with_moved_up_task


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _changed(tasks: tuple[Task, ...], *steps: tuple[_Change, str]) -> Store:
    """The task list as a pull leaves it, then each step made on the task of its id."""
    store = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))
    for change, task_id in steps:
        store = change(store, 0, _row(store, task_id))
    return store


def _placed(store: Store) -> list[tuple[str, str | None, str | None]]:
    """The id, the parent and the previous sibling of each insert and move of the plan."""
    return [
        (each.task.id, each.task.parent, each.previous)
        for each in push_plan(store).operations
        if isinstance(each, InsertTask | MoveTask)
    ]


def test_a_subtask_that_stands_below_its_former_task_goes_first_with_no_previous() -> None:
    store = _changed(_ONE_PARENT, (_OUT, "s"), (_UP, "s"), (_IN, "s"), (_IN, "b"), (_UP, "b"))
    assert _placed(store) == [("s", "a", None), ("b", "a", None)]


def test_a_subtask_that_stands_above_its_former_task_goes_first_as_before() -> None:
    store = _changed(_ONE_PARENT, (_OUT, "s"), (_UP, "s"), (_IN, "s"), (_IN, "b"))
    assert _placed(store) == [("s", "a", None), ("b", "a", "s")]


def test_two_tasks_whose_subtasks_wait_for_each_other_are_all_sent_in_an_order() -> None:
    store = _changed(
        _CROSSED,
        (_OUT, "y1"),
        (_UP, "y"),
        (_UP, "y"),
        (_IN, "y"),
        (_OUT, "x1"),
        (_UP, "x1"),
        (_UP, "x1"),
        (_IN, "x1"),
        (_IN, "x"),
        (_IN, "y1"),
    )
    assert _placed(store) == [
        ("x1", "q", None),
        ("x", "r", None),
        ("y1", "r", "x"),
        ("y", "q", None),
    ]


def test_a_task_added_after_a_task_that_waits_is_sent_after_it() -> None:
    store = _changed(_ONE_PARENT, (_OUT, "s"), (_UP, "s"), (_IN, "s"), (_IN, "b"))
    store = with_added_task(
        store, 0, _row(store, "b"), title="Golf", task_id="local-golf", below=True
    )
    assert _placed(store) == [("s", "a", None), ("b", "a", "s"), ("local-golf", "a", "b")]
