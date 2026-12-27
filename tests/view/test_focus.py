"""The moves of the view between its columns: l and Enter to the right, h to the left."""

import pytest

from punchlist.detail import DetailField
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import Column, View, moved_left_view, moved_right_view

pytestmark = pytest.mark.model

_TASK = Task("a", "a", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())

_STORE = Store(
    (
        StoredList(TaskList("l1", "Trips", ""), (_TASK,)),
        StoredList(TaskList("l2", "Nothing", ""), ()),
    )
)


def test_l_on_the_task_lists_focuses_the_tasks() -> None:
    assert moved_right_view(View(), _STORE) == View(Column.TASKS)


def test_l_on_the_tasks_focuses_the_detail() -> None:
    assert moved_right_view(View(Column.TASKS), _STORE) == View(Column.DETAIL)


def test_l_on_the_detail_does_nothing() -> None:
    assert moved_right_view(View(Column.DETAIL), _STORE) == View(Column.DETAIL)


def test_h_on_the_detail_focuses_the_tasks() -> None:
    assert moved_left_view(View(Column.DETAIL), _STORE) == View(Column.TASKS)


def test_h_on_the_tasks_focuses_the_task_lists() -> None:
    assert moved_left_view(View(Column.TASKS), _STORE) == View()


def test_h_on_the_task_lists_does_nothing() -> None:
    assert moved_left_view(View(), _STORE) == View()


def test_l_keeps_the_selection_of_the_task_lists() -> None:
    view = View(Column.LISTS, 0, 0, DetailField.TITLE)
    assert moved_right_view(view, _STORE).list_selected == view.list_selected


def test_h_keeps_the_selected_task() -> None:
    assert moved_left_view(View(Column.DETAIL, 0, 3, DetailField.TITLE), _STORE).task_selected == 3


def test_h_keeps_the_field_of_the_detail() -> None:
    assert (
        moved_left_view(View(Column.DETAIL, 0, 0, DetailField.DUE), _STORE).field_selected
        is DetailField.DUE
    )


def test_l_on_a_task_list_with_no_task_focuses_its_empty_tasks() -> None:
    assert moved_right_view(View(list_selected=1), _STORE) == View(Column.TASKS, 1)
