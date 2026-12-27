"""A task made the last subtask of the top-level task above it, or a top-level task again."""

import pytest

from punchlist.task import Task, TaskStatus, arranged_tasks, indented_tasks, outdented_tasks

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ())


# The rows: a, b, b1, b2, c, d; the hidden bh is a subtask of b after b2, the hidden h stands
# between c and d, and e is a subtask of the hidden g, so it is drawn at the top level.
_TASKS = (
    _task("a", "10"),
    _task("b", "20"),
    _task("b1", "10", "b"),
    _task("b2", "20", "b"),
    _task("bh", "30", "b", hidden=True),
    _task("c", "30"),
    _task("h", "35", hidden=True),
    _task("d", "40"),
    _task("g", "50", hidden=True),
    _task("e", "60", "g"),
)
_A, _B, _B1, _B2, _C, _D, _E = 0, 1, 2, 3, 4, 5, 6


def _rows(tasks: tuple[Task, ...]) -> list[tuple[str, int]]:
    """The ids of the rows with their depths, as the column of the tasks draws them."""
    return [(task.id, depth) for task, depth in arranged_tasks(tasks)]


def _by_id(tasks: tuple[Task, ...], id: str) -> Task:
    """The task of that id."""
    return next(task for task in tasks if task.id == id)


class TestIndentedTasks:
    def test_the_task_is_the_last_subtask_in_the_rows(self) -> None:
        assert _rows(indented_tasks(_TASKS, _C))[:5] == [
            ("a", 0),
            ("b", 0),
            ("b1", 1),
            ("b2", 1),
            ("c", 1),
        ]

    def test_the_parent_is_the_top_level_task_above_though_a_subtask_is_drawn_between(self) -> None:
        assert _by_id(indented_tasks(_TASKS, _C), "c").parent == "b"

    def test_the_position_is_after_the_hidden_subtask_too(self) -> None:
        assert _by_id(indented_tasks(_TASKS, _C), "c").position > "30"

    def test_a_task_below_a_hidden_task_goes_under_the_shown_one_above_the_hidden(self) -> None:
        assert _by_id(indented_tasks(_TASKS, _D), "d").parent == "c"

    def test_a_task_under_a_task_with_no_subtask_takes_a_position(self) -> None:
        assert _by_id(indented_tasks(_TASKS, _D), "d").position == "5"

    def test_no_other_task_changes(self) -> None:
        changed = [t for t, was in zip(indented_tasks(_TASKS, _C), _TASKS, strict=True) if t != was]
        assert [task.id for task in changed] == ["c"]

    def test_the_order_of_the_tuple_stays(self) -> None:
        assert [t.id for t in indented_tasks(_TASKS, _C)] == [t.id for t in _TASKS]

    def test_the_first_task_stays(self) -> None:
        assert indented_tasks(_TASKS, _A) == _TASKS

    def test_a_task_with_a_subtask_stays(self) -> None:
        assert indented_tasks(_TASKS, _B) == _TASKS

    def test_a_task_whose_only_subtask_is_hidden_stays(self) -> None:
        tasks = (_task("a", "10"), _task("b", "20"), _task("b1", "10", "b", hidden=True))
        assert indented_tasks(tasks, 1) == tuple(tasks)

    def test_a_subtask_stays(self) -> None:
        assert indented_tasks(_TASKS, _B1) == _TASKS

    def test_a_task_drawn_at_the_top_level_under_a_hidden_parent_stays(self) -> None:
        assert indented_tasks(_TASKS, _E) == _TASKS

    def test_a_task_under_one_drawn_at_the_top_level_under_a_hidden_parent_stays(self) -> None:
        tasks = (_task("g", "10", hidden=True), _task("e", "20", "g"), _task("f", "30"))
        assert indented_tasks(tasks, 1) == tasks

    def test_a_row_past_the_last_stays(self) -> None:
        assert indented_tasks(_TASKS, 7) == _TASKS

    def test_a_negative_row_stays(self) -> None:
        assert indented_tasks(_TASKS, -1) == _TASKS

    def test_a_task_beside_one_of_the_same_position_stays(self) -> None:
        tasks = (_task("a", "10", "x"), _task("b", "20"))
        assert indented_tasks(tasks, 1) == tasks

    def test_no_tasks_stay(self) -> None:
        assert indented_tasks((), 0) == ()


class TestOutdentedTasks:
    def test_the_subtask_is_drawn_at_the_top_level_after_its_former_parent(self) -> None:
        assert _rows(outdented_tasks(_TASKS, _B1))[1:4] == [("b", 0), ("b2", 1), ("b1", 0)]

    def test_the_task_has_no_parent(self) -> None:
        assert _by_id(outdented_tasks(_TASKS, _B1), "b1").parent is None

    def test_the_position_is_between_its_former_parent_and_the_next_task(self) -> None:
        assert "20" < _by_id(outdented_tasks(_TASKS, _B1), "b1").position < "30"

    def test_the_last_task_takes_a_position_after_its_former_parent(self) -> None:
        tasks = (_task("a", "10"), _task("a1", "10", "a"))
        assert _by_id(outdented_tasks(tasks, 1), "a1").position > "10"

    def test_no_other_task_changes(self) -> None:
        changed = [
            t for t, was in zip(outdented_tasks(_TASKS, _B1), _TASKS, strict=True) if t != was
        ]
        assert [task.id for task in changed] == ["b1"]

    def test_a_top_level_task_stays(self) -> None:
        assert outdented_tasks(_TASKS, _C) == _TASKS

    def test_a_task_drawn_at_the_top_level_under_a_hidden_parent_stays(self) -> None:
        assert outdented_tasks(_TASKS, _E) == _TASKS

    def test_a_row_past_the_last_stays(self) -> None:
        assert outdented_tasks(_TASKS, 7) == _TASKS

    def test_a_negative_row_stays(self) -> None:
        assert outdented_tasks(_TASKS, -1) == _TASKS

    def test_a_parent_beside_a_task_of_the_same_position_stays(self) -> None:
        tasks = (_task("a", "10"), _task("a1", "10", "a"), _task("b", "10"))
        assert outdented_tasks(tasks, 1) == tasks


class TestOneThenTheOther:
    def test_the_task_is_drawn_in_its_row_again(self) -> None:
        indented = indented_tasks(_TASKS, _C)
        assert _rows(outdented_tasks(indented, _C)) == _rows(_TASKS)
