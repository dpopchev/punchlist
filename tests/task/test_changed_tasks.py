"""The base of a pull and the count of the tasks changed since it, one per task."""

import pytest

from punchlist.task import (
    BaseTask,
    Task,
    TaskStatus,
    based_tasks,
    changed_task_count,
    moved_down_tasks,
    toggled_tasks,
)

pytestmark = pytest.mark.model

_DONE_AT = "2026-01-02T10:00:00.000Z"


def _task(id: str, position: str, parent: str | None = None, *, done: bool = False) -> Task:
    """An invented task whose title is its id; a completed one holds a completed time."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = _DONE_AT if done else None
    return Task(id, id, "notes", status, None, completed, "u", parent, position, False, ())


_TASKS = (_task("a", "10"), _task("b", "20", done=True), _task("c", "30"), _task("d", "5", "c"))


class TestBasedTasks:
    def test_each_task_gives_its_id_status_parent_position_title_notes_and_due_date(self) -> None:
        assert based_tasks((_task("d", "5", "c", done=True),)) == (
            BaseTask("d", TaskStatus.COMPLETED, "c", "5", "d", "notes", None),
        )

    def test_the_entries_keep_the_order_of_the_tasks(self) -> None:
        assert [entry.id for entry in based_tasks(_TASKS)] == ["a", "b", "c", "d"]

    def test_no_task_gives_no_entry(self) -> None:
        assert based_tasks(()) == ()


class TestChangedTaskCount:
    def test_no_base_counts_none(self) -> None:
        assert changed_task_count(toggled_tasks(_TASKS, 0), None) == 0

    def test_tasks_as_they_were_count_none(self) -> None:
        assert changed_task_count(_TASKS, based_tasks(_TASKS)) == 0

    def test_a_task_marked_done_counts_one(self) -> None:
        assert changed_task_count(toggled_tasks(_TASKS, 0), based_tasks(_TASKS)) == 1

    def test_a_task_made_open_counts_one(self) -> None:
        assert changed_task_count(toggled_tasks(_TASKS, 1), based_tasks(_TASKS)) == 1

    def test_a_task_marked_and_unmarked_again_counts_none(self) -> None:
        tasks = toggled_tasks(toggled_tasks(_TASKS, 0), 0)
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 0

    def test_a_completed_task_made_open_and_done_again_counts_none(self) -> None:
        tasks = toggled_tasks(toggled_tasks(_TASKS, 1), 1)
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 0

    def test_a_moved_pair_counts_two(self) -> None:
        assert changed_task_count(moved_down_tasks(_TASKS, 0), based_tasks(_TASKS)) == 2

    def test_a_task_moved_and_moved_back_counts_none(self) -> None:
        tasks = moved_down_tasks(moved_down_tasks(_TASKS, 0), 0)
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 0

    def test_two_marked_tasks_count_two(self) -> None:
        tasks = toggled_tasks(toggled_tasks(_TASKS, 0), 2)
        assert changed_task_count(tasks, based_tasks(_TASKS)) == 2

    def test_a_task_with_no_entry_counts_one(self) -> None:
        assert changed_task_count((*_TASKS, _task("z", "99")), based_tasks(_TASKS)) == 1

    def test_a_base_with_no_task_counts_every_task(self) -> None:
        assert changed_task_count(_TASKS, ()) == 4
