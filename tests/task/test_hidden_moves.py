"""The moves of a task past a hidden sibling: the two shown tasks exchange, the hidden one stays."""

from collections.abc import Sequence

import pytest

from punchlist.outline import outline_tasks
from punchlist.task import Task, TaskStatus, moved_down_tasks, moved_up_tasks

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", parent, position, hidden, ())


# Shown, in rows: a, c, d. The hidden b stands between a and c, and the hidden z after d.
_TASKS = (
    _task("d", "4"),
    _task("b", "2", hidden=True),
    _task("a", "1"),
    _task("z", "5", hidden=True),
    _task("c", "3"),
)


def _drawn(tasks: Sequence[Task]) -> list[str]:
    """The ids of the tasks in the order of the rows of the outline."""
    return [task.id for task in outline_tasks(tasks)]


def _position(tasks: Sequence[Task], id: str) -> str:
    """The position of the task with that id."""
    return next(task.position for task in tasks if task.id == id)


def _changed(before: Sequence[Task], after: Sequence[Task]) -> set[str]:
    """The ids of the tasks whose position is not the one they had."""
    return {task.id for task in before if _position(after, task.id) != task.position}


class TestADownMovePastAHiddenTask:
    def test_a_task_goes_below_the_next_shown_one_in_one_move(self) -> None:
        assert _drawn(moved_down_tasks(_TASKS, 0)) == ["c", "a", "d"]

    def test_it_takes_the_position_of_the_next_shown_task(self) -> None:
        assert _position(moved_down_tasks(_TASKS, 0), "a") == "3"

    def test_the_next_shown_task_takes_its_position(self) -> None:
        assert _position(moved_down_tasks(_TASKS, 0), "c") == "1"

    def test_the_hidden_task_between_keeps_its_position(self) -> None:
        assert _position(moved_down_tasks(_TASKS, 0), "b") == "2"

    def test_only_the_two_exchanged_tasks_change(self) -> None:
        assert _changed(_TASKS, moved_down_tasks(_TASKS, 0)) == {"a", "c"}

    def test_the_hidden_tasks_are_as_they_were(self) -> None:
        moved = moved_down_tasks(_TASKS, 0)
        assert [task for task in moved if task.hidden] == [task for task in _TASKS if task.hidden]

    def test_no_task_is_lost(self) -> None:
        assert [task.id for task in moved_down_tasks(_TASKS, 0)] == [t.id for t in _TASKS]

    def test_the_last_shown_task_stays_with_a_hidden_one_below_it(self) -> None:
        assert moved_down_tasks(_TASKS, 2) == _TASKS


class TestAnUpMovePastAHiddenTask:
    def test_a_task_goes_above_the_previous_shown_one_in_one_move(self) -> None:
        assert _drawn(moved_up_tasks(_TASKS, 1)) == ["c", "a", "d"]

    def test_the_hidden_task_between_keeps_its_position(self) -> None:
        assert _position(moved_up_tasks(_TASKS, 1), "b") == "2"

    def test_only_the_two_exchanged_tasks_change(self) -> None:
        assert _changed(_TASKS, moved_up_tasks(_TASKS, 1)) == {"a", "c"}

    def test_the_first_shown_task_stays_with_a_hidden_one_above_it(self) -> None:
        tasks = (_task("h", "0", hidden=True), _task("a", "1"), _task("c", "3"))
        assert moved_up_tasks(tasks, 0) == tasks


class TestASubtaskAmongHiddenSubtasks:
    _SUBTASKS = (
        _task("p", "1"),
        _task("s1", "1", "p"),
        _task("s2", "2", "p", hidden=True),
        _task("s3", "3", "p"),
    )

    def test_a_subtask_goes_below_the_next_shown_subtask(self) -> None:
        assert _drawn(moved_down_tasks(self._SUBTASKS, 1)) == ["p", "s3", "s1"]

    def test_the_hidden_subtask_keeps_its_position(self) -> None:
        assert _position(moved_down_tasks(self._SUBTASKS, 1), "s2") == "2"


class TestASubtaskOfAHiddenTask:
    # Shown, at the top level: a, hc, c; the hidden parent h is not shown.
    _TASKS = (
        _task("a", "1"),
        _task("h", "2", hidden=True),
        _task("hc", "3", "h"),
        _task("c", "4"),
    )

    def test_it_is_no_sibling_of_the_top_level_tasks(self) -> None:
        assert _drawn(moved_down_tasks(self._TASKS, 0)) == ["c", "hc", "a"]

    def test_its_hidden_parent_keeps_its_position(self) -> None:
        assert _position(moved_down_tasks(self._TASKS, 0), "h") == "2"
