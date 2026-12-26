"""The count of the changed tasks holds the tasks deleted: one for each entry of the base left."""

import pytest

from punchlist.task import Task, TaskStatus, based_tasks, changed_task_count, removed_tasks

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ())


_TASKS = (
    _task("a", "1"),
    _task("a1", "1", "a"),
    _task("a2", "2", "a", hidden=True),
    _task("b", "2"),
)
_BASE = based_tasks(_TASKS)


class TestADeletedTask:
    def test_a_task_with_no_subtask_counts_one(self) -> None:
        assert changed_task_count(removed_tasks(_TASKS, 2), _BASE) == 1

    def test_a_task_with_subtasks_counts_one_for_each_of_them_and_one_for_itself(self) -> None:
        assert changed_task_count(removed_tasks(_TASKS, 0), _BASE) == 3

    def test_a_subtask_counts_one(self) -> None:
        assert changed_task_count(removed_tasks(_TASKS, 1), _BASE) == 1

    def test_every_task_deleted_counts_every_entry(self) -> None:
        assert changed_task_count((), _BASE) == 4

    def test_no_base_counts_none(self) -> None:
        assert changed_task_count(removed_tasks(_TASKS, 0), None) == 0

    def test_a_task_changed_and_a_task_deleted_count_two(self) -> None:
        moved = tuple(
            task if task.id != "b" else _task("b", "9") for task in removed_tasks(_TASKS, 1)
        )
        assert changed_task_count(moved, _BASE) == 2


class TestATaskAddedHereAndDeleted:
    def test_it_counts_none(self) -> None:
        added = (*_TASKS, _task("n1", "5"))
        assert changed_task_count(removed_tasks(added, 3), _BASE) == 0

    def test_a_task_deleted_that_the_base_holds_still_counts_one_beside_it(self) -> None:
        added = (*_TASKS, _task("n1", "5"))
        assert changed_task_count(removed_tasks(removed_tasks(added, 3), 2), _BASE) == 1
