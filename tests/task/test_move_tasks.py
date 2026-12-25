"""The moves of a task among its siblings: the two exchange positions, nothing else changes."""

from collections.abc import Sequence

import pytest

from punchlist.outline import outline_tasks
from punchlist.task import Task, TaskStatus, moved_down_tasks, moved_up_tasks

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


# Drawn: a, a1, a2, b, c -- the task a holds two subtasks. Stored in no drawn order.
_TASKS = (
    _task("c", "3"),
    _task("a2", "2", "a"),
    _task("a", "1"),
    _task("b", "2"),
    _task("a1", "1", "a"),
)


def _drawn(tasks: Sequence[Task]) -> list[str]:
    """The ids of the tasks in the order of the rows of the outline."""
    return [task.id for task in outline_tasks(tasks)]


def _position(tasks: Sequence[Task], id: str) -> str:
    """The position of the task with that id."""
    return next(task.position for task in tasks if task.id == id)


class TestADownMove:
    def test_a_task_goes_below_the_next_sibling_with_its_subtasks(self) -> None:
        assert _drawn(moved_down_tasks(_TASKS, 0)) == ["b", "a", "a1", "a2", "c"]

    def test_the_two_siblings_exchange_their_positions(self) -> None:
        assert _position(moved_down_tasks(_TASKS, 0), "a") == "2"

    def test_the_next_sibling_takes_the_position_of_the_task(self) -> None:
        assert _position(moved_down_tasks(_TASKS, 0), "b") == "1"

    def test_the_subtasks_keep_their_positions(self) -> None:
        assert _position(moved_down_tasks(_TASKS, 0), "a1") == "1"

    def test_the_tasks_stay_in_the_order_of_the_tuple(self) -> None:
        assert [task.id for task in moved_down_tasks(_TASKS, 0)] == ["c", "a2", "a", "b", "a1"]

    def test_a_task_goes_below_the_next_sibling_and_the_subtasks_of_that_one(self) -> None:
        tasks = (_task("x", "1"), _task("y", "2"), _task("y1", "1", "y"))
        assert _drawn(moved_down_tasks(tasks, 0)) == ["y", "y1", "x"]

    def test_the_last_but_one_task_goes_below_the_last(self) -> None:
        assert _drawn(moved_down_tasks(_TASKS, 3)) == ["a", "a1", "a2", "c", "b"]

    def test_a_subtask_goes_below_the_next_subtask(self) -> None:
        assert _drawn(moved_down_tasks(_TASKS, 1)) == ["a", "a2", "a1", "b", "c"]

    def test_a_subtask_keeps_its_parent(self) -> None:
        moved = moved_down_tasks(_TASKS, 1)
        assert next(task.parent for task in moved if task.id == "a1") == "a"

    def test_a_task_whose_parent_is_not_there_is_moved_among_the_top_level_tasks(self) -> None:
        tasks = (_task("x", "1", "gone"), _task("y", "2"))
        assert _drawn(moved_down_tasks(tasks, 0)) == ["y", "x"]

    def test_two_moves_go_two_places(self) -> None:
        assert _drawn(moved_down_tasks(moved_down_tasks(_TASKS, 0), 1)) == [
            "b",
            "c",
            "a",
            "a1",
            "a2",
        ]


class TestAnUpMove:
    def test_a_task_goes_above_the_previous_sibling_with_its_subtasks(self) -> None:
        assert _drawn(moved_up_tasks(_TASKS, 3)) == ["b", "a", "a1", "a2", "c"]

    def test_the_two_siblings_exchange_their_positions(self) -> None:
        assert _position(moved_up_tasks(_TASKS, 3), "b") == "1"

    def test_a_subtask_goes_above_the_previous_subtask(self) -> None:
        assert _drawn(moved_up_tasks(_TASKS, 2)) == ["a", "a2", "a1", "b", "c"]

    def test_the_last_task_goes_above_the_one_before(self) -> None:
        assert _drawn(moved_up_tasks(_TASKS, 4)) == ["a", "a1", "a2", "c", "b"]

    def test_an_up_move_undoes_a_down_move(self) -> None:
        assert moved_up_tasks(moved_down_tasks(_TASKS, 0), 1) == _TASKS


class TestNothingToMove:
    def test_a_down_move_of_the_last_sibling_gives_the_tasks_as_they_were(self) -> None:
        assert moved_down_tasks(_TASKS, 4) == _TASKS

    def test_an_up_move_of_the_first_sibling_gives_the_tasks_as_they_were(self) -> None:
        assert moved_up_tasks(_TASKS, 0) == _TASKS

    def test_a_down_move_of_the_last_subtask_keeps_it_under_its_parent(self) -> None:
        assert moved_down_tasks(_TASKS, 2) == _TASKS

    def test_an_up_move_of_the_first_subtask_keeps_it_under_its_parent(self) -> None:
        assert moved_up_tasks(_TASKS, 1) == _TASKS

    def test_an_index_past_the_rows_gives_the_tasks_as_they_were(self) -> None:
        assert moved_down_tasks(_TASKS, 5) == _TASKS

    def test_a_negative_index_gives_the_tasks_as_they_were(self) -> None:
        assert moved_up_tasks(_TASKS, -1) == _TASKS

    def test_no_task_gives_no_task(self) -> None:
        assert moved_down_tasks((), 0) == ()

    def test_two_siblings_of_one_position_are_left_as_they_were(self) -> None:
        tasks = (_task("p", "1"), _task("q", "1"))
        assert moved_down_tasks(tasks, 0) == tasks
