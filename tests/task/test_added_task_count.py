"""The count of the changes made here: a task added counts one, however it is changed after."""

import pytest

from punchlist.task import (
    Task,
    TaskStatus,
    added_tasks,
    based_tasks,
    changed_task_count,
    toggled_tasks,
)

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None, *, done: bool = False) -> Task:
    """An invented task whose title is its id; a completed one holds a completed time."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = "2026-01-02T10:00:00.000Z" if done else None
    return Task(id, id, "notes", status, None, completed, "u", parent, position, False, ())


_TASKS = (_task("a", "10"), _task("b", "20", done=True), _task("c", "30"), _task("d", "5", "c"))


class TestATaskAddedHere:
    def test_two_tasks_with_no_entry_count_two(self) -> None:
        tasks = (*_TASKS, _task("y", "98"), _task("z", "99"))
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 2

    def test_a_task_with_no_entry_marked_done_counts_one(self) -> None:
        tasks = toggled_tasks((*_TASKS, _task("z", "99")), 3)
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 1

    def test_a_task_with_no_entry_marked_and_unmarked_again_counts_one(self) -> None:
        tasks = toggled_tasks(toggled_tasks((*_TASKS, _task("z", "99")), 3), 4)
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 1

    def test_a_task_with_no_entry_and_a_task_marked_count_two(self) -> None:
        tasks = toggled_tasks((*_TASKS, _task("z", "99")), 0)
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 2

    def test_a_task_added_beside_another_counts_one(self) -> None:
        tasks = added_tasks(_TASKS, 0, title="New", task_id="n", below=True)
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 1

    def test_a_task_added_beside_another_moves_no_other_one(self) -> None:
        tasks = added_tasks(_TASKS, 0, title="New", task_id="n", below=False)
        assert changed_task_count(tasks[:-1], based_tasks(_TASKS)) == 0

    def test_a_task_added_in_a_task_list_with_no_base_counts_none(self) -> None:
        tasks = added_tasks(_TASKS, 0, title="New", task_id="n", below=True)
        assert changed_task_count(tasks, None) == 0

    def test_a_task_added_in_a_task_list_that_held_none_counts_one(self) -> None:
        tasks = added_tasks((), 0, title="New", task_id="n", below=True)
        assert changed_task_count(tasks, ()) == 1
