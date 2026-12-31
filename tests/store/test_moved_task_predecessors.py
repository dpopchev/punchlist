"""The store after a task is moved or made at Google while tasks that stand above it here are still
to send (B-0049): those that would sort after the position Google answered take positions before
it, after the sibling above them, and are drawn above it still."""

from dataclasses import replace

import pytest

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_indented_task,
    with_inserted_task,
    with_moved_task,
    with_moved_up_task,
    with_outdented_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_TASKS = (
    _task("a", "Alpha", "00000010"),
    _task("b", "Bravo", "00000020"),
    _task("s", "Bravo Sub", "00000010", "b"),
)


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _both_under_alpha() -> Store:
    """Bravo Sub and then Bravo made subtasks of Alpha, Bravo above, the way the view does."""
    store = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), _TASKS),)))
    for change, task_id in (
        (with_outdented_task, "s"),
        (with_moved_up_task, "s"),
        (with_indented_task, "s"),
        (with_indented_task, "b"),
        (with_moved_up_task, "b"),
    ):
        store = change(store, 0, _row(store, task_id))
    return store


def _drawn(store: Store) -> list[str]:
    return [task.title for task, _ in arranged_tasks(store.lists[0].tasks)]


def test_the_task_above_a_task_moved_is_drawn_above_it_still() -> None:
    answered = replace(_TASKS[2], parent="a", position="00000500")
    store = with_moved_task(_both_under_alpha(), "l1", answered)
    assert _drawn(store) == ["Alpha", "Bravo", "Bravo Sub"]


def test_the_task_above_a_task_made_is_drawn_above_it_still() -> None:
    held = _both_under_alpha()
    stored = held.lists[0]
    golf = _task("local-golf", "Golf", "z", "a")
    store = replace(held, lists=(replace(stored, tasks=(*stored.tasks, golf)),))
    made = replace(golf, id="made-1", position="00000001")
    store = with_inserted_task(store, "l1", "local-golf", made)
    assert _drawn(store) == ["Alpha", "Bravo", "Bravo Sub", "Golf"]
