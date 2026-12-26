"""The removal of a task: it and every task below it, hidden ones too, no other change."""

import pytest

from punchlist.task import Task, TaskStatus, removed_tasks

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ())


# Drawn: a, a1, a11, a2, b, c; ah is a hidden subtask of a, ah1 a hidden subtask of ah, h a hidden
# task. a11 is a subtask of a1.
# The tuple is not in the order of the rows.
_TASKS = (
    _task("c", "3"),
    _task("a11", "1", "a1"),
    _task("h", "9", hidden=True),
    _task("a", "1"),
    _task("ah1", "1", "ah", hidden=True),
    _task("a2", "2", "a"),
    _task("b", "2"),
    _task("a1", "1", "a"),
    _task("ah", "3", "a", hidden=True),
)


def _ids(tasks: tuple[Task, ...]) -> list[str]:
    """The ids in the order of the tuple."""
    return [task.id for task in tasks]


class TestTheRowRemoved:
    def test_a_task_with_subtasks_goes_with_every_one_of_them_hidden_ones_too(self) -> None:
        assert _ids(removed_tasks(_TASKS, 0)) == ["c", "h", "b"]

    def test_a_subtask_goes_with_its_own_subtask(self) -> None:
        assert _ids(removed_tasks(_TASKS, 1)) == ["c", "h", "a", "ah1", "a2", "b", "ah"]

    def test_a_task_with_no_subtask_goes_alone(self) -> None:
        assert _ids(removed_tasks(_TASKS, 3)) == ["c", "a11", "h", "a", "ah1", "b", "a1", "ah"]

    def test_the_row_after_a_subtree_reaches_the_task_drawn_there(self) -> None:
        assert "b" not in _ids(removed_tasks(_TASKS, 4))

    def test_the_other_tasks_keep_their_order(self) -> None:
        assert _ids(removed_tasks(_TASKS, 4)) == ["c", "a11", "h", "a", "ah1", "a2", "a1", "ah"]

    def test_the_tasks_kept_are_not_changed(self) -> None:
        kept = removed_tasks(_TASKS, 4)
        assert kept == tuple(task for task in _TASKS if task.id != "b")

    def test_a_hidden_task_is_never_reached(self) -> None:
        assert all("h" in _ids(removed_tasks(_TASKS, row)) for row in range(6))


class TestARowThatIsNone:
    def test_a_row_past_the_last_gives_the_tasks_as_they_were(self) -> None:
        assert removed_tasks(_TASKS, 6) == _TASKS

    def test_a_negative_row_gives_the_tasks_as_they_were(self) -> None:
        assert removed_tasks(_TASKS, -1) == _TASKS

    def test_no_task_gives_no_task(self) -> None:
        assert removed_tasks((), 0) == ()

    def test_hidden_tasks_alone_give_the_tasks_as_they_were(self) -> None:
        tasks = (_task("h", "1", hidden=True),)
        assert removed_tasks(tasks, 0) == tasks


class TestASubtaskOfAHiddenTask:
    # Drawn at the top level: s, since its parent is hidden; hs is a subtask of s.
    _TASKS = (_task("p", "1", hidden=True), _task("s", "1", "p"), _task("hs", "1", "s"))

    def test_it_goes_with_its_subtask(self) -> None:
        assert _ids(removed_tasks(self._TASKS, 0)) == ["p"]

    def test_its_hidden_parent_stays(self) -> None:
        assert "p" in _ids(removed_tasks(self._TASKS, 0))
