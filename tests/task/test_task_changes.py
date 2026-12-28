"""The changes of the tasks against the base: each with its mark and its title, and their count."""

import pytest

from punchlist.task import (
    Mark,
    Task,
    TaskChange,
    TaskStatus,
    based_tasks,
    changed_task_count,
    moved_down_tasks,
    removed_tasks,
    retitled_tasks,
    task_changes,
    toggled_tasks,
)

pytestmark = pytest.mark.model


def _task(id: str, position: str, title: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_TASKS = (_task("a", "10", "Alpha"), _task("b", "20", "Bravo"), _task("c", "30", "Charlie"))
_BASE = based_tasks(_TASKS)
_NEW = _task("n", "40", "Delta")


class TestTheMarks:
    def test_added_is_a_plus(self) -> None:
        assert Mark.ADDED == "+"

    def test_changed_is_a_tilde(self) -> None:
        assert Mark.CHANGED == "~"

    def test_deleted_is_a_minus(self) -> None:
        assert Mark.DELETED == "-"


class TestTheChangesOfOneKind:
    def test_a_task_with_no_entry_is_added_with_its_title(self) -> None:
        assert task_changes((*_TASKS, _NEW), _BASE) == (TaskChange(Mark.ADDED, "Delta"),)

    def test_a_task_marked_done_is_changed_with_its_title(self) -> None:
        assert task_changes(toggled_tasks(_TASKS, 1), _BASE) == (TaskChange(Mark.CHANGED, "Bravo"),)

    def test_a_task_retitled_is_changed_with_its_new_title(self) -> None:
        tasks = retitled_tasks(_TASKS, 0, title="Alpha now")
        assert task_changes(tasks, _BASE) == (TaskChange(Mark.CHANGED, "Alpha now"),)

    def test_a_task_with_no_entry_is_added_whatever_is_done_to_it_after(self) -> None:
        tasks = retitled_tasks((*_TASKS, _NEW), 3, title="Delta now")
        assert task_changes(tasks, _BASE) == (TaskChange(Mark.ADDED, "Delta now"),)

    def test_an_entry_with_no_task_is_deleted_with_the_title_of_the_entry(self) -> None:
        assert task_changes(removed_tasks(_TASKS, 2), _BASE) == (
            TaskChange(Mark.DELETED, "Charlie"),
        )

    def test_a_moved_task_is_two_changes_since_two_positions_changed(self) -> None:
        tasks = moved_down_tasks(_TASKS, 0)
        assert task_changes(tasks, _BASE) == (
            TaskChange(Mark.CHANGED, "Alpha"),
            TaskChange(Mark.CHANGED, "Bravo"),
        )


class TestTheOrderOfTheChanges:
    def test_the_added_come_first_then_the_changed_then_the_deleted(self) -> None:
        tasks = removed_tasks(toggled_tasks((*_TASKS, _NEW), 0), 1)
        assert [change.mark for change in task_changes(tasks, _BASE)] == [
            Mark.ADDED,
            Mark.CHANGED,
            Mark.DELETED,
        ]

    def test_the_changed_keep_the_order_of_the_tasks(self) -> None:
        tasks = toggled_tasks(toggled_tasks(_TASKS, 2), 0)
        assert [change.title for change in task_changes(tasks, _BASE)] == ["Alpha", "Charlie"]

    def test_the_deleted_keep_the_order_of_the_base(self) -> None:
        tasks = removed_tasks(removed_tasks(_TASKS, 2), 0)
        assert [change.title for change in task_changes(tasks, _BASE)] == ["Alpha", "Charlie"]


class TestNoChange:
    def test_tasks_as_they_were_hold_none(self) -> None:
        assert task_changes(_TASKS, _BASE) == ()

    def test_no_base_holds_none(self) -> None:
        assert task_changes((*_TASKS, _NEW), None) == ()

    def test_a_task_marked_and_marked_back_holds_none(self) -> None:
        assert task_changes(toggled_tasks(toggled_tasks(_TASKS, 1), 2), _BASE) == ()

    def test_a_task_added_and_deleted_holds_none(self) -> None:
        assert task_changes(removed_tasks((*_TASKS, _NEW), 3), _BASE) == ()


class TestTheCount:
    def test_it_is_the_number_of_the_changes(self) -> None:
        tasks = removed_tasks(toggled_tasks((*_TASKS, _NEW), 0), 1)
        assert changed_task_count(tasks, _BASE) == len(task_changes(tasks, _BASE))
