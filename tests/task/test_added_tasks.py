"""A task added below or above the one in a row, among the siblings under the same parent."""

import pytest

from punchlist.task import Task, TaskStatus, added_tasks, arranged_tasks

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ())


# The rows: a, b, b1, c; h is hidden and stands between b and c by its position.
_TASKS = (
    _task("a", "10"),
    _task("b", "20"),
    _task("b1", "10", "b"),
    _task("h", "25", hidden=True),
    _task("c", "30"),
)
_A, _B, _B1, _C = 0, 1, 2, 3


def _below(tasks: tuple[Task, ...], index: int, title: str = "New") -> tuple[Task, ...]:
    """The tasks with a task titled `title` added below the one in the row, its id `n`."""
    return added_tasks(tasks, index, title=title, task_id="n", below=True)


def _above(tasks: tuple[Task, ...], index: int, title: str = "New") -> tuple[Task, ...]:
    """The tasks with a task titled `title` added above the one in the row, its id `n`."""
    return added_tasks(tasks, index, title=title, task_id="n", below=False)


def _rows(tasks: tuple[Task, ...]) -> list[tuple[str, int]]:
    """The ids of the rows with their depths, as the column of the tasks draws them."""
    return [(task.id, depth) for task, depth in arranged_tasks(tasks)]


def _new(tasks: tuple[Task, ...]) -> Task:
    """The task of the id `n`; the one made for the case that there is none differs everywhere."""
    found = [task for task in tasks if task.id == "n"]
    return found[0] if found else _task("none", "", "none", hidden=True)


class TestBelow:
    def test_a_top_level_task_gets_it_right_after_it(self) -> None:
        assert _rows(_below(_TASKS, _A)) == [("a", 0), ("n", 0), ("b", 0), ("b1", 1), ("c", 0)]

    def test_a_task_with_a_subtask_gets_it_after_its_subtree(self) -> None:
        assert _rows(_below(_TASKS, _B)) == [("a", 0), ("b", 0), ("b1", 1), ("n", 0), ("c", 0)]

    def test_a_subtask_gets_a_sibling_subtask_after_it(self) -> None:
        assert _rows(_below(_TASKS, _B1)) == [("a", 0), ("b", 0), ("b1", 1), ("n", 1), ("c", 0)]

    def test_the_last_task_gets_it_last(self) -> None:
        assert _rows(_below(_TASKS, _C))[-1] == ("n", 0)

    def test_a_hidden_task_between_the_two_siblings_does_not_count(self) -> None:
        assert _rows(_below(_TASKS, _B)) == _rows(_below(_TASKS[:3] + _TASKS[4:], _B))

    def test_it_stays_after_the_selected_one_where_a_hidden_task_follows_it(self) -> None:
        assert _new(_below(_TASKS, _B)).position > "20"

    def test_it_stays_before_the_next_sibling_where_a_hidden_task_is_between(self) -> None:
        assert _new(_below(_TASKS, _B)).position < "30"


class TestAbove:
    def test_the_first_task_gets_it_first(self) -> None:
        assert _rows(_above(_TASKS, _A)) == [("n", 0), ("a", 0), ("b", 0), ("b1", 1), ("c", 0)]

    def test_a_task_gets_it_between_it_and_the_sibling_before(self) -> None:
        assert _rows(_above(_TASKS, _B)) == [("a", 0), ("n", 0), ("b", 0), ("b1", 1), ("c", 0)]

    def test_a_task_after_a_subtree_gets_it_after_that_subtree(self) -> None:
        assert _rows(_above(_TASKS, _C)) == [("a", 0), ("b", 0), ("b1", 1), ("n", 0), ("c", 0)]

    def test_the_first_subtask_gets_a_sibling_subtask_above_it(self) -> None:
        assert _rows(_above(_TASKS, _B1)) == [("a", 0), ("b", 0), ("n", 1), ("b1", 1), ("c", 0)]


class TestTheNewTask:
    def test_it_is_open(self) -> None:
        assert _new(_below(_TASKS, _A)).status is TaskStatus.NEEDS_ACTION

    def test_it_has_the_title_given(self) -> None:
        assert _new(_below(_TASKS, _A, "Buy milk")).title == "Buy milk"

    def test_it_has_the_id_given(self) -> None:
        assert _new(_below(_TASKS, _A)).id == "n"

    def test_it_has_no_parent_beside_a_top_level_task(self) -> None:
        assert _new(_below(_TASKS, _A)).parent is None

    def test_it_has_the_parent_of_the_subtask_it_is_beside(self) -> None:
        assert _new(_below(_TASKS, _B1)).parent == "b"

    def test_it_has_the_parent_of_a_task_above_which_it_is_added(self) -> None:
        assert _new(_above(_TASKS, _B1)).parent == "b"

    def test_it_holds_no_notes_no_due_time_no_completed_time_no_link(self) -> None:
        added = _new(_below(_TASKS, _A))
        assert (added.notes, added.due, added.completed, added.links) == ("", None, None, ())

    def test_it_holds_no_update_time_since_the_clock_is_not_read(self) -> None:
        assert _new(_below(_TASKS, _A)).updated == ""

    def test_it_is_not_hidden(self) -> None:
        assert _new(_below(_TASKS, _A)).hidden is False

    def test_it_is_the_last_of_the_tuple(self) -> None:
        assert _below(_TASKS, _A)[-1].id == "n"

    def test_a_task_whose_parent_is_hidden_gets_a_sibling_at_the_top_level(self) -> None:
        tasks = (*_TASKS, _task("o", "40", "h"))
        assert _rows(_below(tasks, 4))[-2:] == [("o", 0), ("n", 0)]

    def test_it_has_the_parent_of_that_task(self) -> None:
        tasks = (*_TASKS, _task("o", "40", "h"))
        assert _new(_below(tasks, 4)).parent == "h"


class TestWhatStaysAsItWas:
    def test_every_task_keeps_its_place_in_the_tuple(self) -> None:
        assert _below(_TASKS, _B)[:-1] == _TASKS

    def test_every_position_is_the_same(self) -> None:
        assert [task.position for task in _above(_TASKS, _A)[:-1]] == [
            task.position for task in _TASKS
        ]


class TestAListWithNoTaskToShow:
    def test_a_list_with_no_task_gets_its_first_task_below(self) -> None:
        assert _rows(_below((), 0)) == [("n", 0)]

    def test_a_list_with_no_task_gets_its_first_task_above(self) -> None:
        assert _rows(_above((), 0)) == [("n", 0)]

    def test_the_first_task_has_a_position(self) -> None:
        assert _new(_below((), 0)).position == "5"

    def test_the_first_task_has_no_parent(self) -> None:
        assert _new(_below((), 0)).parent is None

    def test_a_list_of_hidden_tasks_alone_gets_its_first_shown_task(self) -> None:
        tasks = (_task("h", "10", hidden=True),)
        assert _rows(_below(tasks, 0)) == [("n", 0)]

    def test_the_hidden_task_is_kept(self) -> None:
        tasks = (_task("h", "10", hidden=True),)
        assert _below(tasks, 0)[0] == tasks[0]


class TestNothingIsAdded:
    def test_a_row_past_the_last_gives_the_tasks_as_they_were(self) -> None:
        assert _below(_TASKS, 4) == _TASKS

    def test_a_negative_row_gives_the_tasks_as_they_were(self) -> None:
        assert _below(_TASKS, -1) == _TASKS

    def test_an_id_the_tasks_hold_gives_the_tasks_as_they_were(self) -> None:
        assert added_tasks(_TASKS, _A, title="New", task_id="c", below=True) == _TASKS

    def test_a_next_sibling_of_the_same_position_gives_the_tasks_as_they_were(self) -> None:
        tasks = (_task("a", "10"), _task("b", "10"))
        assert _below(tasks, 0) == tasks

    def test_a_position_that_is_no_digit_text_gives_the_tasks_as_they_were(self) -> None:
        tasks = (_task("a", "x"),)
        assert _below(tasks, 0) == tasks
