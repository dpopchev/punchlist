"""The pure selection of the outline: the tasks in the order of the rows and the selected task."""

from dataclasses import replace

import pytest

from punchlist.outline import Outline, moved_down_outline, outline_of, outline_tasks, selected_task
from punchlist.task import Task, TaskStatus

pytestmark = pytest.mark.view


def _task(id: str, position: str, *, parent: str | None = None) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_TASKS = [_task("b", "2"), _task("s", "1", parent="a"), _task("a", "1")]


def _ids(tasks: tuple[Task, ...]) -> tuple[str, ...]:
    return tuple(task.id for task in tasks)


def test_the_tasks_stand_in_the_order_of_the_rows() -> None:
    assert _ids(outline_tasks(_TASKS)) == ("a", "s", "b")


def test_there_is_one_task_for_each_row() -> None:
    assert len(outline_tasks(_TASKS)) == len(outline_of(_TASKS).rows)


def test_no_task_gives_no_task() -> None:
    assert outline_tasks([]) == ()


def _selected_id(outline: Outline) -> str | None:
    """The id of the task the outline selects among the invented tasks, None when none."""
    selected = selected_task(outline, outline_tasks(_TASKS))
    return None if selected is None else selected.id


def test_the_first_row_selects_the_first_task() -> None:
    assert _selected_id(outline_of(_TASKS)) == "a"


def test_an_outline_moved_down_selects_the_next_task() -> None:
    assert _selected_id(moved_down_outline(outline_of(_TASKS))) == "s"


def test_an_outline_with_no_row_selects_no_task() -> None:
    assert selected_task(outline_of([]), outline_tasks(_TASKS)) is None


def test_an_outline_with_rows_and_no_task_given_selects_no_task() -> None:
    assert selected_task(outline_of(_TASKS), ()) is None


def _hid(task: Task) -> Task:
    """The task as Google marks it hidden."""
    return replace(task, hidden=True)


_WITH_HIDDEN = [_task("a", "1"), _hid(_task("h", "2")), _task("c", "3")]


def test_a_hidden_task_stands_in_no_row() -> None:
    assert _ids(outline_tasks(_WITH_HIDDEN)) == ("a", "c")


def test_the_second_row_selects_the_task_after_a_hidden_one() -> None:
    shown = outline_tasks(_WITH_HIDDEN)
    selected = selected_task(Outline(outline_of(_WITH_HIDDEN).rows, 1), shown)
    assert (selected.id if selected else None) == "c"
