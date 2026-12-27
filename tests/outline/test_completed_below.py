"""The outline draws the open tasks first, the completed ones below them with their subtasks."""

import pytest

from punchlist.outline import Row, outline_lines, outline_of, outline_tasks
from punchlist.task import Task, TaskStatus

pytestmark = pytest.mark.view


def _task(id: str, position: str, parent: str | None = None, *, done: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", parent, position, False, ())


_TASKS = (
    _task("a", "1", done=True),
    _task("a1", "1", "a"),
    _task("b", "2"),
    _task("b1", "1", "b", done=True),
    _task("b2", "2", "b"),
)


def test_the_rows_stand_open_first_and_a_completed_parent_with_its_subtasks_below() -> None:
    assert [row.title for row in outline_of(_TASKS).rows] == ["b", "b2", "b1", "a", "a1"]


def test_the_rows_carry_their_depth_and_their_done_mark() -> None:
    assert outline_of(_TASKS).rows[2] == Row("b1", 1, True)


def test_the_task_at_a_row_is_the_task_that_row_draws() -> None:
    assert [task.id for task in outline_tasks(_TASKS)] == ["b", "b2", "b1", "a", "a1"]


def test_the_lines_mark_each_row_by_its_status() -> None:
    assert outline_lines(outline_of(_TASKS)) == [
        "> [ ] b",
        "    [ ] b2",
        "    [x] b1",
        "  [x] a",
        "    [ ] a1",
    ]
