"""The tasks that are shown: those Google does not mark hidden, the rest left in the store."""

import pytest

from punchlist.task import Task, TaskStatus, shown_tasks

pytestmark = pytest.mark.model


def _task(id: str, *, parent: str | None = None, hidden: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", parent, "1", hidden, ())


def _ids(tasks: list[Task]) -> list[str]:
    """The ids of the tasks, in order."""
    return [task.id for task in tasks]


def test_no_task_gives_no_task() -> None:
    assert shown_tasks([]) == []


def test_a_task_that_is_not_hidden_is_shown() -> None:
    assert _ids(shown_tasks([_task("a")])) == ["a"]


def test_a_hidden_task_is_left_out() -> None:
    assert shown_tasks([_task("a", hidden=True)]) == []


def test_the_tasks_keep_the_order_given() -> None:
    tasks = [_task("c"), _task("h", hidden=True), _task("a"), _task("b")]
    assert _ids(shown_tasks(tasks)) == ["c", "a", "b"]


def test_a_subtask_of_a_hidden_task_is_shown() -> None:
    tasks = [_task("p", hidden=True), _task("s", parent="p")]
    assert _ids(shown_tasks(tasks)) == ["s"]


def test_a_hidden_subtask_of_a_task_is_left_out() -> None:
    tasks = [_task("p"), _task("s", parent="p", hidden=True)]
    assert _ids(shown_tasks(tasks)) == ["p"]


def test_a_task_shown_is_the_task_given_with_nothing_changed() -> None:
    task = _task("a")
    assert shown_tasks([task])[0] is task
