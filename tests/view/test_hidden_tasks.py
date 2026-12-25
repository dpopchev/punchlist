"""The view over a task list that holds hidden tasks: no column, edge or move names one."""

from dataclasses import replace

import pytest

from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Column,
    View,
    column_lines,
    frame_titles,
    moved_down_view,
    moved_right_view,
)

pytestmark = pytest.mark.view


def _task(id: str, position: str, *, hidden: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, position, hidden, ())


# The first task list shows a and c, a hidden b between them; the second holds hidden tasks alone.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Mixed", ""),
            (_task("a", "1"), _task("b", "2", hidden=True), _task("c", "3")),
        ),
        StoredList(
            TaskList("l2", "Cleared", ""),
            (_task("x", "1", hidden=True), _task("y", "2", hidden=True)),
        ),
    )
)
_ON_C = View(Column.TASKS, 0, 1)
_CLEARED = View(list_selected=1)


class TestAMixedTaskList:
    def test_the_column_of_the_tasks_holds_the_shown_tasks(self) -> None:
        assert column_lines(View(), _STORE, Column.TASKS) == ["> [ ] a", "  [ ] c"]

    def test_the_second_row_has_the_detail_of_the_task_after_the_hidden_one(self) -> None:
        assert column_lines(_ON_C, _STORE, Column.DETAIL)[0] == "Title: c"

    def test_the_second_row_has_the_title_of_the_task_after_the_hidden_one_on_the_edge(
        self,
    ) -> None:
        assert frame_titles(_ON_C, _STORE).bottom == "c"

    def test_j_stays_on_the_last_shown_row(self) -> None:
        assert moved_down_view(_ON_C, _STORE).task_selected == 1


class TestATaskListOfHiddenTasksAlone:
    def test_the_column_of_the_tasks_is_empty(self) -> None:
        assert column_lines(_CLEARED, _STORE, Column.TASKS) == []

    def test_the_detail_is_empty(self) -> None:
        assert column_lines(_CLEARED, _STORE, Column.DETAIL) == []

    def test_the_bottom_edge_is_bare(self) -> None:
        assert frame_titles(_CLEARED, _STORE).bottom == ""

    def test_the_top_edge_keeps_the_title_of_the_task_list(self) -> None:
        assert frame_titles(_CLEARED, _STORE).top == "Cleared"

    def test_l_leaves_the_focus_on_the_task_lists(self) -> None:
        assert moved_right_view(_CLEARED, _STORE).focus is Column.LISTS

    def test_j_in_the_tasks_names_no_task(self) -> None:
        view = replace(_CLEARED, focus=Column.TASKS)
        assert frame_titles(moved_down_view(view, _STORE), _STORE).bottom == ""
