"""The merge of two nestings that are each one level alone: a task that would be a subtask and
hold a subtask is a conflict."""

from collections.abc import Sequence

import pytest

from punchlist.task import (
    Conflict,
    Task,
    TaskConflict,
    TaskStatus,
    based_tasks,
    merged_tasks,
)

pytestmark = pytest.mark.model


def _task(task_id: str, position: str, parent: str | None = None, title: str = "") -> Task:
    """An invented open task, its title its id unless one is given."""
    return Task(
        task_id,
        title or task_id,
        "",
        TaskStatus.NEEDS_ACTION,
        None,
        None,
        "",
        parent,
        position,
        False,
        (),
    )


_A, _B, _C = _task("a", "00000010"), _task("b", "00000020"), _task("c", "00000030")
_NESTED = _task("b", "5", "a")
_SUB = _task("x", "00000001", "b")


def _conflicts(held: Sequence[Task], listed: Sequence[Task]) -> tuple[TaskConflict, ...]:
    """The conflicts of the merge against the base of the three top-level tasks."""
    return merged_tasks(held, based_tasks((_A, _B, _C)), listed).conflicts


def test_a_task_nested_here_that_google_gave_a_subtask_is_a_conflict() -> None:
    conflicts = _conflicts((_A, _NESTED, _C), (_A, _B, _C, _SUB))
    assert conflicts == (TaskConflict(Conflict.NESTED_WITH_SUBTASK, "b", "b", ("x",)),)


def test_a_task_nested_at_google_that_was_given_a_subtask_here_is_a_conflict() -> None:
    nested = _task("b", "00000020", "a")
    conflicts = _conflicts((_A, _B, _C, _SUB), (_A, nested, _C))
    assert conflicts == (TaskConflict(Conflict.NESTED_WITH_SUBTASK, "b", "b", ("x",)),)


def test_a_task_changed_on_both_sides_names_the_subtasks_below_it() -> None:
    retitled = _task("b", "00000020", title="other")
    conflicts = _conflicts((_A, _NESTED, _C), (_A, retitled, _C, _SUB))
    assert conflicts == (TaskConflict(Conflict.CHANGED_ON_BOTH_SIDES, "b", "b", ("x",)),)


def test_two_levels_that_google_alone_holds_are_no_conflict() -> None:
    listed = (_A, _task("b", "00000020", "a"), _C, _SUB)
    assert _conflicts((_A, _B, _C), listed) == ()
