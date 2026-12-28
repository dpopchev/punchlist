"""The change of status of a task: open and completed swap, nothing else changes, no clock."""

import pytest

from punchlist.task import Link, Task, TaskStatus, toggled_task, toggled_tasks

pytestmark = pytest.mark.model

_DONE_AT = "2026-01-02T10:00:00.000Z"


def _task(
    id: str,
    position: str,
    parent: str | None = None,
    *,
    done: bool = False,
    hidden: bool = False,
) -> Task:
    """An invented task whose title is its id; a completed one holds a completed time."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = _DONE_AT if done else None
    link = Link("email", "mail", "https://example.invalid/mail")
    due = "2026-02-01T00:00:00.000Z"
    return Task(id, id, "notes", status, due, completed, "u", parent, position, hidden, (link,))


class TestToggledTask:
    def test_an_open_task_becomes_completed(self) -> None:
        assert toggled_task(_task("a", "1")).status is TaskStatus.COMPLETED

    def test_an_open_task_keeps_its_completed_time_as_it_is(self) -> None:
        assert toggled_task(_task("a", "1")).completed is None

    def test_a_completed_task_becomes_open(self) -> None:
        assert toggled_task(_task("a", "1", done=True)).status is TaskStatus.NEEDS_ACTION

    def test_a_completed_task_made_open_keeps_its_completed_time(self) -> None:
        assert toggled_task(_task("a", "1", done=True)).completed == _DONE_AT

    def test_nothing_else_of_an_open_task_changes(self) -> None:
        task = _task("a", "1")
        assert toggled_task(task) == Task(
            task.id,
            task.title,
            task.notes,
            TaskStatus.COMPLETED,
            task.due,
            None,
            task.updated,
            task.parent,
            task.position,
            task.hidden,
            task.links,
        )

    def test_nothing_else_of_a_completed_task_changes_but_it_is_no_longer_hidden(self) -> None:
        task = _task("a", "1", "p", done=True, hidden=True)
        assert toggled_task(task) == Task(
            task.id,
            task.title,
            task.notes,
            TaskStatus.NEEDS_ACTION,
            task.due,
            task.completed,
            task.updated,
            task.parent,
            task.position,
            False,
            task.links,
        )

    def test_the_task_given_is_not_changed(self) -> None:
        task = _task("a", "1")
        toggled_task(task)
        assert task.status is TaskStatus.NEEDS_ACTION

    def test_twice_gives_an_open_task_as_it_was(self) -> None:
        task = _task("a", "1")
        assert toggled_task(toggled_task(task)) == task

    def test_twice_gives_a_completed_task_as_it_was(self) -> None:
        task = _task("a", "1", done=True)
        assert toggled_task(toggled_task(task)) == task

    def test_twice_gives_a_completed_task_its_completed_time(self) -> None:
        assert toggled_task(toggled_task(_task("a", "1", done=True))).completed == _DONE_AT


# Drawn: a, a1, c, b -- a holds a subtask, b is completed; h is hidden and is never a row.
_TASKS = (
    _task("c", "4"),
    _task("h", "2", hidden=True),
    _task("a1", "1", "a"),
    _task("b", "3", done=True),
    _task("a", "1"),
)


def _statuses(tasks: tuple[Task, ...]) -> dict[str, TaskStatus]:
    """The status of each task, by id."""
    return {task.id: task.status for task in tasks}


class TestToggledTasks:
    def test_the_task_in_the_row_becomes_completed(self) -> None:
        assert _statuses(toggled_tasks(_TASKS, 0))["a"] is TaskStatus.COMPLETED

    def test_the_task_in_the_row_of_a_subtask_is_the_subtask(self) -> None:
        assert _statuses(toggled_tasks(_TASKS, 1))["a1"] is TaskStatus.COMPLETED

    def test_a_completed_task_in_its_row_becomes_open(self) -> None:
        assert _statuses(toggled_tasks(_TASKS, 3))["b"] is TaskStatus.NEEDS_ACTION

    def test_the_parent_keeps_its_status(self) -> None:
        assert _statuses(toggled_tasks(_TASKS, 1))["a"] is TaskStatus.NEEDS_ACTION

    def test_the_subtask_keeps_its_status(self) -> None:
        assert _statuses(toggled_tasks(_TASKS, 0))["a1"] is TaskStatus.NEEDS_ACTION

    def test_the_other_tasks_are_as_they_were(self) -> None:
        assert [task for task in toggled_tasks(_TASKS, 2) if task.id != "c"] == [
            task for task in _TASKS if task.id != "c"
        ]

    def test_the_tuple_keeps_its_order(self) -> None:
        assert [task.id for task in toggled_tasks(_TASKS, 0)] == ["c", "h", "a1", "b", "a"]

    def test_a_hidden_task_is_no_row(self) -> None:
        assert _statuses(toggled_tasks(_TASKS, 2))["c"] is TaskStatus.COMPLETED

    def test_a_row_past_the_last_gives_the_tasks_as_they_were(self) -> None:
        assert toggled_tasks(_TASKS, 4) == _TASKS

    def test_a_negative_row_gives_the_tasks_as_they_were(self) -> None:
        assert toggled_tasks(_TASKS, -1) == _TASKS

    def test_no_task_gives_no_task(self) -> None:
        assert toggled_tasks((), 0) == ()
