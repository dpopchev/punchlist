"""The subtasks of a task that is not shown: where they stand, and the moves among them.

Invented tasks whose title is their id; the positions are text, as Google gives them. The
subtasks of a parent a, b or c are positions among the subtasks of that parent, which say nothing
against the position of a top-level task.
"""

from collections.abc import Sequence

import pytest

from punchlist.task import (
    Task,
    TaskStatus,
    added_tasks,
    arranged_tasks,
    indented_tasks,
    moved_down_tasks,
    moved_up_tasks,
    outdented_tasks,
    removed_tasks,
)

pytestmark = pytest.mark.model


def _task(
    id: str,
    position: str,
    parent: str | None = None,
    *,
    done: bool = False,
    hidden: bool = False,
) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", parent, position, hidden, ())


# Top level by position: a 10, the parent p 20, b 30; the subtasks of p by their own: s1 15, s2 35.
def _with_parent(parent: Task) -> tuple[Task, ...]:
    """The tasks a, b, the subtasks s1 and s2 and that parent, which is p."""
    return (
        _task("a", "10"),
        parent,
        _task("b", "30"),
        _task("s1", "15", "p"),
        _task("s2", "35", "p"),
    )


_HIDDEN = _with_parent(_task("p", "20", hidden=True))
_DONE = _with_parent(_task("p", "20", done=True))
_OPEN = _with_parent(_task("p", "20"))


def _ids(tasks: Sequence[Task], *, show_completed: bool = True) -> list[str]:
    """The ids of the tasks in the order of the rows."""
    return [task.id for task, _ in arranged_tasks(tasks, show_completed=show_completed)]


def _depths(tasks: Sequence[Task], *, show_completed: bool = True) -> list[int]:
    """The depths of the rows."""
    return [depth for _, depth in arranged_tasks(tasks, show_completed=show_completed)]


def _position(tasks: Sequence[Task], id: str) -> str:
    """The position of the task with that id."""
    return next(task.position for task in tasks if task.id == id)


def _row(tasks: Sequence[Task], id: str, *, show_completed: bool = True) -> int:
    """The row of the task with that id."""
    return _ids(tasks, show_completed=show_completed).index(id)


class TestWhereTheSubtasksOfATaskNotShownStand:
    def test_those_of_an_open_hidden_task_stand_at_its_place(self) -> None:
        assert _ids(_HIDDEN) == ["a", "s1", "s2", "b"]

    def test_those_of_a_completed_task_not_shown_stand_at_its_place(self) -> None:
        assert _ids(_DONE, show_completed=False) == ["a", "s1", "s2", "b"]

    def test_they_are_not_indented(self) -> None:
        assert _depths(_HIDDEN) == [0, 0, 0, 0]

    def test_they_stand_in_their_own_order_whatever_the_top_level_positions(self) -> None:
        tasks = (*_HIDDEN[:3], _task("s1", "35", "p"), _task("s2", "15", "p"))
        assert _ids(tasks) == ["a", "s2", "s1", "b"]

    def test_those_of_two_such_parents_each_stand_together(self) -> None:
        tasks = (
            *_HIDDEN,
            _task("q", "40", hidden=True),
            _task("t1", "5", "q"),
            _task("t2", "9", "q"),
        )
        assert _ids(tasks) == ["a", "s1", "s2", "b", "t1", "t2"]

    def test_a_completed_one_among_them_stands_below_the_open_one(self) -> None:
        tasks = (*_HIDDEN[:3], _task("s1", "10", "p", done=True), _task("s2", "35", "p"))
        assert _ids(tasks) == ["a", "s2", "s1", "b"]

    def test_they_stand_among_the_open_tasks_above_the_completed_ones(self) -> None:
        tasks = (*_HIDDEN, _task("d", "5", done=True))
        assert _ids(tasks) == ["a", "s1", "s2", "b", "d"]

    def test_they_stand_at_the_place_of_the_parent_whatever_its_status(self) -> None:
        assert _ids(_DONE, show_completed=False) == _ids(_HIDDEN)

    def test_a_task_whose_parent_the_store_does_not_hold_stands_by_its_own_place(self) -> None:
        tasks = (_task("a", "10"), _task("z", "15", "gone"), _task("b", "30"))
        assert _ids(tasks) == ["a", "z", "b"]

    def test_the_subtasks_of_a_parent_that_is_shown_stand_under_it(self) -> None:
        assert _ids(_OPEN) == ["a", "p", "s1", "s2", "b"]

    def test_the_subtasks_of_a_parent_that_is_shown_are_indented(self) -> None:
        assert _depths(_OPEN) == [0, 0, 1, 1, 0]

    def test_a_completed_parent_that_is_shown_stands_below_with_them(self) -> None:
        assert _ids(_DONE) == ["a", "b", "p", "s1", "s2"]


class TestTheMovesAmongTheSubtasksOfATaskNotShown:
    def test_j_on_the_first_exchanges_its_position_with_the_second(self) -> None:
        assert _position(moved_down_tasks(_HIDDEN, _row(_HIDDEN, "s1")), "s1") == "35"

    def test_j_on_the_first_leaves_the_top_level_positions_alone(self) -> None:
        moved = moved_down_tasks(_HIDDEN, _row(_HIDDEN, "s1"))
        assert [_position(moved, id) for id in ("a", "b", "p")] == ["10", "30", "20"]

    def test_j_on_the_last_changes_nothing(self) -> None:
        assert moved_down_tasks(_HIDDEN, _row(_HIDDEN, "s2")) == _HIDDEN

    def test_k_on_the_first_changes_nothing(self) -> None:
        assert moved_up_tasks(_HIDDEN, _row(_HIDDEN, "s1")) == _HIDDEN

    def test_k_on_the_last_moves_it_above_the_first(self) -> None:
        assert _ids(moved_up_tasks(_HIDDEN, _row(_HIDDEN, "s2"))) == ["a", "s2", "s1", "b"]

    def test_j_on_the_top_level_task_above_leaves_the_subtask_positions_alone(self) -> None:
        moved = moved_down_tasks(_HIDDEN, _row(_HIDDEN, "a"))
        assert [_position(moved, id) for id in ("s1", "s2")] == ["15", "35"]

    def test_j_on_the_top_level_task_above_exchanges_it_with_the_one_below_them(self) -> None:
        moved = moved_down_tasks(_HIDDEN, _row(_HIDDEN, "a"))
        assert [_position(moved, id) for id in ("a", "b")] == ["30", "10"]


class TestTheOtherChangesBesideASubtaskOfATaskNotShown:
    def test_the_angle_key_greater_leaves_a_subtask_as_it_was(self) -> None:
        assert indented_tasks(_HIDDEN, _row(_HIDDEN, "s2")) == _HIDDEN

    def test_the_angle_key_less_leaves_a_subtask_as_it_was(self) -> None:
        assert outdented_tasks(_HIDDEN, _row(_HIDDEN, "s2")) == _HIDDEN

    def test_the_angle_key_greater_on_the_task_below_goes_under_the_one_above_them(self) -> None:
        indented = indented_tasks(_HIDDEN, _row(_HIDDEN, "b"))
        assert next(task.parent for task in indented if task.id == "b") == "a"

    def test_a_task_added_below_one_stands_right_after_it(self) -> None:
        added = added_tasks(_HIDDEN, _row(_HIDDEN, "s1"), title="n", task_id="n", below=True)
        assert _ids(added) == ["a", "s1", "n", "s2", "b"]

    def test_a_task_added_below_one_has_the_parent_of_it(self) -> None:
        added = added_tasks(_HIDDEN, _row(_HIDDEN, "s1"), title="n", task_id="n", below=True)
        assert next(task.parent for task in added if task.id == "n") == "p"

    def test_a_task_added_above_one_stands_right_before_it(self) -> None:
        added = added_tasks(_HIDDEN, _row(_HIDDEN, "s2"), title="n", task_id="n", below=False)
        assert _ids(added) == ["a", "s1", "n", "s2", "b"]

    def test_a_removed_one_takes_no_other_task_with_it(self) -> None:
        removed = removed_tasks(_HIDDEN, _row(_HIDDEN, "s1"))
        assert [task.id for task in removed] == ["a", "p", "b", "s2"]
