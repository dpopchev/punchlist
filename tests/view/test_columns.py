"""The lines of the three columns of the view, by what the view has selected."""

import pytest

from punchlist.detail import DetailField
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import Column, View, column_lines

pytestmark = pytest.mark.view


def _task(id: str, position: str, *, notes: str = "", parent: str | None = None) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, id, notes, status, None, None, "", parent, position, False, ())


# Three task lists: three tasks (the second a subtask of the first), one task, and none.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Trips", ""),
            (_task("b", "2"), _task("s", "1", parent="a"), _task("a", "1", notes="n1\nn2")),
        ),
        StoredList(TaskList("l2", "Errands", ""), (_task("e", "1"),)),
        StoredList(TaskList("l3", "Nothing", ""), ()),
    )
)


def test_the_task_lists_are_one_line_each_the_selected_one_marked() -> None:
    assert column_lines(View(list_selected=1), _STORE, Column.LISTS) == [
        "  Trips",
        "> Errands",
        "  Nothing",
    ]


def test_the_tasks_stand_in_their_order_the_subtask_under_its_parent() -> None:
    assert column_lines(View(), _STORE, Column.TASKS) == [
        "> [ ] a",
        "    [ ] s",
        "  [ ] b",
    ]


def test_the_tasks_mark_the_selected_task() -> None:
    assert column_lines(View(task_selected=2), _STORE, Column.TASKS) == [
        "  [ ] a",
        "    [ ] s",
        "> [ ] b",
    ]


def test_the_tasks_are_those_of_the_selected_task_list() -> None:
    assert column_lines(View(list_selected=1), _STORE, Column.TASKS) == ["> [ ] e"]


def test_a_task_list_with_no_task_gives_no_line_of_tasks() -> None:
    assert column_lines(View(list_selected=2), _STORE, Column.TASKS) == []


def test_the_detail_is_that_of_the_selected_task() -> None:
    assert column_lines(View(), _STORE, Column.DETAIL) == [
        "Title: a",
        "Notes:",
        "  n1",
        "  n2",
        "Due:",
        "Status: open",
    ]


def test_the_detail_follows_the_selected_task() -> None:
    assert column_lines(View(task_selected=2), _STORE, Column.DETAIL) == [
        "Title: b",
        "Notes:",
        "Due:",
        "Status: open",
    ]


def test_the_detail_gives_every_line_whatever_field_is_selected() -> None:
    view = View(Column.DETAIL, field_selected=DetailField.DUE)
    assert column_lines(view, _STORE, Column.DETAIL) == column_lines(View(), _STORE, Column.DETAIL)


def test_a_task_list_with_no_task_gives_no_line_of_detail() -> None:
    assert column_lines(View(list_selected=2), _STORE, Column.DETAIL) == []
