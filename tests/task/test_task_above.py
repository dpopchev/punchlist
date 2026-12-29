"""The sibling drawn right above a task in its column, none for the first."""

from dataclasses import replace

import pytest

from punchlist.task import Task, TaskStatus, task_above

pytestmark = pytest.mark.view


def _task(
    key: str, position: str, parent: str | None = None, *, done: bool = False, hidden: bool = False
) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(key, key, "", status, None, None, "", parent, position, hidden, ())


_ALPHA = _task("a", "10")
_ALPHA_SUB = _task("a1", "10", "a")
_ALPHA_LAST = _task("a2", "20", "a")
_BRAVO = _task("b", "20")
_CHARLIE = _task("c", "30")
_TASKS = (_CHARLIE, _ALPHA_LAST, _ALPHA, _ALPHA_SUB, _BRAVO)


def _above(tasks: tuple[Task, ...], task: Task) -> str | None:
    """The id of the task above, None for none."""
    above = task_above(tasks, task)
    return None if above is None else above.id


class TestATopLevelTask:
    def test_the_first_one_has_none_above_it(self) -> None:
        assert _above(_TASKS, _ALPHA) is None

    def test_one_below_a_task_with_subtasks_has_that_task_above_it(self) -> None:
        assert _above(_TASKS, _BRAVO) == "a"


class TestASubtask:
    def test_the_first_one_of_its_parent_has_none_above_it(self) -> None:
        assert _above(_TASKS, _ALPHA_SUB) is None

    def test_another_one_has_the_subtask_before_it_above_it(self) -> None:
        assert _above(_TASKS, _ALPHA_LAST) == "a1"


class TestACompletedTask:
    def test_it_has_the_last_open_task_above_it_whatever_its_position(self) -> None:
        done = replace(_ALPHA, status=TaskStatus.COMPLETED)
        assert _above((done, _BRAVO, _CHARLIE), done) == "c"

    def test_an_open_task_is_never_below_it(self) -> None:
        done = replace(_ALPHA, status=TaskStatus.COMPLETED)
        assert _above((done, _BRAVO, _CHARLIE), _BRAVO) is None


class TestATaskTheViewHides:
    def test_it_is_placed_among_the_shown_ones(self) -> None:
        hidden = _task("h", "25", hidden=True)
        assert _above((*_TASKS, hidden), hidden) == "b"

    def test_it_is_never_the_task_above_another(self) -> None:
        assert _above((*_TASKS, _task("h", "25", hidden=True)), _CHARLIE) == "b"
