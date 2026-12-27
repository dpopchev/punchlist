"""The titles on the two edges of the frame and the row highlighted in the focused column."""

import pytest

from punchlist.detail import DetailField
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import Column, Edges, View, focused_row, frame_titles

pytestmark = pytest.mark.view


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented task."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, title, "", status, None, None, "", parent, position, False, ())


# Three task lists: a task with its subtask and a second task, one task, and none.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Weekend", ""),
            (
                _task("b", "Buy tickets", "2"),
                _task("s", "Pick a room", "1", parent="a"),
                _task("a", "Book a hotel", "1"),
            ),
        ),
        StoredList(TaskList("l2", "Errands", ""), (_task("e", "Post letter", "1"),)),
        StoredList(TaskList("l3", "Nothing", ""), ()),
    )
)


class TestFrameTitles:
    def test_the_top_edge_holds_the_selected_task_list(self) -> None:
        assert frame_titles(View(list_selected=1), _STORE).top == "Errands"

    def test_the_bottom_edge_holds_the_selected_task(self) -> None:
        assert frame_titles(View(), _STORE).bottom == "Book a hotel"

    def test_the_bottom_edge_holds_a_subtask_by_its_row_in_the_outline(self) -> None:
        assert frame_titles(View(task_selected=1), _STORE).bottom == "Pick a room"

    def test_the_bottom_edge_holds_the_title_with_no_mark_of_its_row(self) -> None:
        assert frame_titles(View(task_selected=2), _STORE).bottom == "Buy tickets"

    def test_a_task_list_with_no_task_leaves_the_bottom_edge_with_no_title(self) -> None:
        assert frame_titles(View(list_selected=2), _STORE).bottom == ""

    def test_a_task_list_with_no_task_keeps_its_title_on_the_top_edge(self) -> None:
        assert frame_titles(View(list_selected=2), _STORE).top == "Nothing"

    def test_a_store_with_no_task_list_leaves_both_edges_with_no_title(self) -> None:
        assert frame_titles(View(), Store()) == Edges()

    def test_a_title_is_given_whole_however_long(self) -> None:
        long = "x" * 300
        store = Store((StoredList(TaskList("l1", long, ""), ()),))
        assert frame_titles(View(), store).top == long


class TestFocusedRow:
    def test_with_the_focus_on_the_task_lists_it_is_the_selected_task_list(self) -> None:
        assert focused_row(View(focus=Column.LISTS, list_selected=2)) == 2

    def test_with_the_focus_on_the_tasks_it_is_the_selected_task(self) -> None:
        assert focused_row(View(focus=Column.TASKS, task_selected=1)) == 1

    def test_with_the_focus_on_the_detail_it_is_0_its_row_given_at_a_width(self) -> None:
        assert (
            focused_row(View(focus=Column.DETAIL, task_selected=1, field_selected=DetailField.DUE))
            == 0
        )
