"""A conflict that names subtasks below its task: where the side chosen makes the task a subtask,
they are taken out from under it, so the store holds one level of subtasks."""

from dataclasses import replace

import pytest

from punchlist.side import Side, settled_conflict
from punchlist.store import MergeConflict, Store, StoredList, pulled_store
from punchlist.task import Conflict, Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model

_ERRANDS = TaskList("l1", "Errands", "")


def _task(task_id: str, position: str, parent: str | None = None) -> Task:
    """An invented open task, its title its id."""
    return Task(
        task_id, task_id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ()
    )


_A, _B, _C = _task("a", "00000010"), _task("b", "00000020"), _task("c", "00000030")
_NESTED = _task("b", "5", "a")
_SUB = _task("x", "00000001", "b")


def _store(*tasks: Task) -> Store:
    return Store((StoredList(_ERRANDS, tasks),))


def _held(*tasks: Task) -> Store:
    """The tasks held here against the base of the three top-level tasks."""
    base = pulled_store(Store(), _store(_A, _B, _C)).lists[0].base
    return Store((StoredList(_ERRANDS, tasks, base),))


def _settled(held: Store, read: Store, side: Side, *below: str) -> dict[str, str | None]:
    """The parent of each task after the conflict of the task b is settled."""
    conflict = MergeConflict(Conflict.CHANGED_ON_BOTH_SIDES, "b", "Errands", "l1", "b", below)
    stored = settled_conflict(held, read, conflict, side).lists[0]
    return {task.id: task.parent for task in stored.tasks}


def test_a_subtask_the_side_does_not_hold_becomes_a_top_level_task() -> None:
    held = _held(_A, _NESTED, _C)
    parents = _settled(held, _store(_A, _B, _C, _SUB), Side.HERE, "x")
    assert parents == {"a": None, "b": "a", "c": None, "x": None}


def test_it_is_placed_after_the_new_parent_and_before_the_next_top_level_task() -> None:
    held = _held(_A, _NESTED, _C)
    conflict = MergeConflict(Conflict.CHANGED_ON_BOTH_SIDES, "b", "Errands", "l1", "b", ("x",))
    settled = settled_conflict(held, _store(_A, _B, _C, _SUB), conflict, Side.HERE)
    placed = sorted(
        (task for task in settled.lists[0].tasks if task.parent is None),
        key=lambda task: task.position,
    )
    assert [task.id for task in placed] == ["a", "x", "c"]


def test_a_subtask_the_side_holds_elsewhere_takes_the_place_the_side_gives_it() -> None:
    held = _held(_A, _B, replace(_C, parent="b", position="1"))
    conflict = MergeConflict(Conflict.CHANGED_ON_BOTH_SIDES, "b", "Errands", "l1", "b", ("c",))
    settled = settled_conflict(held, _store(_A, _NESTED, _C), conflict, Side.GOOGLE)
    places = {task.id: (task.parent, task.position) for task in settled.lists[0].tasks}
    assert places["c"] == (None, _C.position)


def test_a_subtask_stays_where_the_side_keeps_the_task_at_the_top_level() -> None:
    held = _held(_A, _NESTED, _C)
    parents = _settled(held, _store(_A, _B, _C, _SUB), Side.GOOGLE, "x")
    assert parents == {"a": None, "b": None, "c": None}
