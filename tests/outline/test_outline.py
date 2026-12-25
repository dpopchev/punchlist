"""The pure model of the outline: the tasks of one task list as the middle column shows them."""

import pytest

from punchlist.outline import (
    Outline,
    Row,
    moved_down_outline,
    moved_up_outline,
    outline_lines,
    outline_of,
)
from punchlist.task import Task, TaskStatus

pytestmark = pytest.mark.view


def _task(
    id: str,
    position: str,
    *,
    parent: str | None = None,
    status: TaskStatus = TaskStatus.NEEDS_ACTION,
    hidden: bool = False,
) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", status, None, None, "", parent, position, hidden, ())


def _titles(tasks: list[Task]) -> tuple[str, ...]:
    return tuple(row.title for row in outline_of(tasks).rows)


def _depths(tasks: list[Task]) -> tuple[int, ...]:
    return tuple(row.depth for row in outline_of(tasks).rows)


def test_no_task_gives_no_row() -> None:
    assert outline_of([]).rows == ()


def test_one_task_gives_one_row() -> None:
    assert outline_of([_task("a", "1")]).rows == (Row("a", 0, False),)


def test_the_top_level_is_ordered_by_position() -> None:
    assert _titles([_task("b", "2"), _task("a", "1"), _task("c", "3")]) == ("a", "b", "c")


def test_positions_are_compared_as_text_so_10_stands_before_9() -> None:
    assert _titles([_task("nine", "9"), _task("ten", "10")]) == ("ten", "nine")


def test_one_position_is_settled_by_id() -> None:
    assert _titles([_task("b", "1"), _task("a", "1")]) == ("a", "b")


def test_a_subtask_follows_its_parent() -> None:
    tasks = [_task("p", "1"), _task("q", "2"), _task("s", "1", parent="p")]
    assert _titles(tasks) == ("p", "s", "q")


def test_a_subtask_given_before_its_parent_follows_it_all_the_same() -> None:
    tasks = [_task("s", "1", parent="p"), _task("p", "1")]
    assert _titles(tasks) == ("p", "s")


def test_a_subtask_is_one_level_deeper() -> None:
    assert _depths([_task("p", "1"), _task("s", "1", parent="p")]) == (0, 1)


def test_the_subtasks_of_one_parent_are_ordered_by_position() -> None:
    tasks = [_task("p", "1"), _task("y", "2", parent="p"), _task("x", "1", parent="p")]
    assert _titles(tasks) == ("p", "x", "y")


def test_a_task_whose_parent_is_not_in_the_list_stands_at_the_top_level() -> None:
    assert _depths([_task("o", "1", parent="gone")]) == (0,)


def test_a_completed_task_is_done() -> None:
    assert outline_of([_task("a", "1", status=TaskStatus.COMPLETED)]).rows[0].done


def test_a_hidden_task_is_not_shown() -> None:
    assert _titles([_task("a", "1", hidden=True)]) == ()


def test_a_hidden_task_between_two_leaves_the_others_in_their_order() -> None:
    tasks = [_task("a", "1"), _task("b", "2", hidden=True), _task("c", "3")]
    assert _titles(tasks) == ("a", "c")


def test_a_hidden_subtask_is_not_shown() -> None:
    tasks = [_task("p", "1"), _task("s", "1", parent="p", hidden=True)]
    assert _titles(tasks) == ("p",)


def test_a_task_whose_parent_is_hidden_stands_at_the_top_level() -> None:
    tasks = [_task("p", "1", hidden=True), _task("s", "1", parent="p")]
    assert _depths(tasks) == (0,)


def test_a_task_whose_parent_is_hidden_is_shown() -> None:
    tasks = [_task("p", "1", hidden=True), _task("s", "1", parent="p")]
    assert _titles(tasks) == ("s",)


def test_the_first_row_is_selected() -> None:
    assert outline_of([_task("a", "1"), _task("b", "2")]).selected == 0


def test_down_moves_the_selection_by_one() -> None:
    assert moved_down_outline(Outline((Row("a", 0, False), Row("b", 0, False)), 0)).selected == 1


def test_down_stays_on_the_last_row() -> None:
    assert moved_down_outline(Outline((Row("a", 0, False), Row("b", 0, False)), 1)).selected == 1


def test_down_on_an_empty_outline_stays_at_zero() -> None:
    assert moved_down_outline(Outline()).selected == 0


def test_up_moves_the_selection_by_one() -> None:
    assert moved_up_outline(Outline((Row("a", 0, False), Row("b", 0, False)), 1)).selected == 0


def test_up_stays_on_the_first_row() -> None:
    assert moved_up_outline(Outline((Row("a", 0, False), Row("b", 0, False)), 0)).selected == 0


def test_the_lines_hold_the_selection_the_depth_and_the_done_mark() -> None:
    outline = Outline((Row("a", 0, True), Row("b", 1, False), Row("c", 0, False)), 1)
    assert outline_lines(outline) == ["  [x] a", ">   [ ] b", "  [ ] c"]


def test_an_empty_outline_gives_no_line() -> None:
    assert outline_lines(Outline()) == []
