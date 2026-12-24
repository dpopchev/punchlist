"""The scroll of the detail in the view: j and k with the focus on the detail."""

import pytest

from punchlist.detail import detail_lines
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import Column, View, moved_down_view, moved_up_view

pytestmark = pytest.mark.model

_TASK = Task("a", "a", "n1\nn2", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())
_STORE = Store((StoredList(TaskList("l1", "Trips", ""), (_TASK,)),))
_LAST = len(detail_lines(_TASK)) - 1


def test_j_on_the_detail_scrolls_it_one_line() -> None:
    assert moved_down_view(View(Column.DETAIL), _STORE) == View(Column.DETAIL, 0, 0, 1)


def test_j_on_the_detail_stops_with_the_last_line_at_the_top() -> None:
    view = View(Column.DETAIL, 0, 0, _LAST)
    assert moved_down_view(view, _STORE) == view


def test_k_on_the_detail_scrolls_it_one_line_back() -> None:
    assert moved_up_view(View(Column.DETAIL, 0, 0, 2), _STORE) == View(Column.DETAIL, 0, 0, 1)


def test_k_on_the_detail_stops_at_the_first_line() -> None:
    assert moved_up_view(View(Column.DETAIL), _STORE) == View(Column.DETAIL)


def test_j_on_the_detail_leaves_the_selected_task_alone() -> None:
    assert moved_down_view(View(Column.DETAIL), _STORE).task_selected == 0
