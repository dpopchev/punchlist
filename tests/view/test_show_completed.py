"""The view with the setting show_completed: the rows, the keys and the selection by its value."""

import pytest

from punchlist.after_done import AfterDone
from punchlist.detail import DetailField
from punchlist.outline import outline_tasks
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Arrangement,
    Column,
    View,
    added_task,
    column_lines,
    deleted_task,
    frame_titles,
    moved_down_view,
    recorded_change,
    toggle_selected_task,
    undone_change,
)

pytestmark = pytest.mark.command


def _task(id: str, position: str, *, done: bool = False, hidden: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, position, hidden, ())


# With the setting true the rows are a, b, c, d; with false a and b alone. c is completed and
# hidden, d is completed, and f is open and hidden, a row with neither value.
_STORE = Store(
    (
        StoredList(
            TaskList("l", "One", ""),
            (
                _task("a", "1"),
                _task("b", "2"),
                _task("c", "3", done=True, hidden=True),
                _task("d", "4", done=True),
                _task("f", "5", hidden=True),
            ),
        ),
    )
)
_TRUE = View(Column.TASKS, show_completed=True)
_FALSE = View(Column.TASKS, show_completed=False)


def _on(view: View, row: int) -> View:
    """The view with that row selected and the due date of the detail the field selected."""
    return View(view.focus, 0, row, DetailField.DUE, view.show_completed)


def _x(view: View, after_done: AfterDone = AfterDone.STAY) -> Arrangement:
    """The arrangement after x on the view, the save kept for nothing."""
    return toggle_selected_task(view, _STORE, lambda store: None, after_done)


def _rows(arranged: Arrangement) -> list[str]:
    """The ids of the tasks in the rows after the change, as the view shows them."""
    shown = outline_tasks(
        arranged.store.lists[0].tasks, show_completed=arranged.view.show_completed
    )
    return [task.id for task in shown]


def _selected_id(arranged: Arrangement) -> str:
    """The id of the task the selected row stands for."""
    return _rows(arranged)[arranged.view.task_selected]


class TestTheRows:
    def test_with_true_the_column_holds_the_completed_tasks_below_the_open_ones(self) -> None:
        assert column_lines(_TRUE, _STORE, Column.TASKS) == [
            "> [ ] a",
            "  [ ] b",
            "  [x] c",
            "  [x] d",
        ]

    def test_with_false_the_column_holds_the_open_tasks(self) -> None:
        assert column_lines(_FALSE, _STORE, Column.TASKS) == ["> [ ] a", "  [ ] b"]

    def test_the_view_shows_the_completed_tasks_unless_told_otherwise(self) -> None:
        assert View().show_completed

    def test_with_true_the_third_row_has_the_detail_of_a_completed_hidden_task(self) -> None:
        assert column_lines(_on(_TRUE, 2), _STORE, Column.DETAIL)[0] == "Title: c"

    def test_with_true_the_third_row_has_its_title_on_the_bottom_edge(self) -> None:
        assert frame_titles(_on(_TRUE, 2), _STORE).bottom == "c"

    def test_with_false_j_stays_on_the_last_open_task(self) -> None:
        assert moved_down_view(_on(_FALSE, 1), _STORE).task_selected == 1

    def test_with_false_the_bottom_edge_has_the_title_of_the_second_open_task(self) -> None:
        assert frame_titles(_on(_FALSE, 1), _STORE).bottom == "b"


class TestXOnAnOpenTaskWithFalse:
    def test_the_task_is_in_the_store_as_completed(self) -> None:
        done = _x(_on(_FALSE, 0)).store.lists[0].tasks[0]
        assert done.status is TaskStatus.COMPLETED

    def test_the_store_keeps_every_task(self) -> None:
        assert len(_x(_on(_FALSE, 0)).store.lists[0].tasks) == 5

    def test_the_task_is_out_of_the_rows(self) -> None:
        assert _rows(_x(_on(_FALSE, 0))) == ["b"]

    def test_with_stay_the_task_that_took_the_row_is_selected(self) -> None:
        assert _selected_id(_x(_on(_FALSE, 0), AfterDone.STAY)) == "b"

    def test_with_follow_the_task_that_took_the_row_is_selected(self) -> None:
        assert _selected_id(_x(_on(_FALSE, 0), AfterDone.FOLLOW)) == "b"

    def test_on_the_last_row_the_one_before_is_selected_with_stay(self) -> None:
        assert _selected_id(_x(_on(_FALSE, 1), AfterDone.STAY)) == "a"

    def test_on_the_last_row_the_one_before_is_selected_with_follow(self) -> None:
        assert _selected_id(_x(_on(_FALSE, 1), AfterDone.FOLLOW)) == "a"

    def test_the_title_of_the_detail_is_selected(self) -> None:
        assert _x(_on(_FALSE, 0)).view.field_selected is DetailField.TITLE

    def test_the_setting_is_kept_by_the_view(self) -> None:
        assert not _x(_on(_FALSE, 0)).view.show_completed

    def test_u_gives_the_view_and_the_store_back(self) -> None:
        before = Arrangement(_on(_FALSE, 0), _STORE)
        after = _x(_on(_FALSE, 0))
        past = recorded_change((), before, after)
        undone = undone_change(after.view, after.store, lambda store: None, past)
        assert undone == before


class TestXOnACompletedTaskGoogleMarkedHiddenWithTrue:
    def test_the_task_is_open_in_the_store(self) -> None:
        opened = _x(_on(_TRUE, 2)).store.lists[0].tasks[2]
        assert opened.status is TaskStatus.NEEDS_ACTION

    def test_the_task_stands_among_the_open_ones_at_the_place_its_position_gives(self) -> None:
        assert _rows(_x(_on(_TRUE, 2))) == ["a", "b", "c", "d"]

    def test_the_task_is_shown_with_false_too(self) -> None:
        opened = _x(_on(_TRUE, 2)).store
        assert "c" in [
            task.id for task in outline_tasks(opened.lists[0].tasks, show_completed=False)
        ]

    def test_with_follow_the_selection_goes_with_the_task(self) -> None:
        assert _selected_id(_x(_on(_TRUE, 2), AfterDone.FOLLOW)) == "c"


class TestDeletingAndAddingWithFalse:
    def test_dd_on_the_last_open_task_keeps_every_completed_task(self) -> None:
        left = deleted_task(_on(_FALSE, 1), _STORE, lambda store: None).store
        assert [task.id for task in left.lists[0].tasks] == ["a", "c", "d", "f"]

    def test_dd_on_the_last_open_task_selects_the_one_before(self) -> None:
        assert deleted_task(_on(_FALSE, 1), _STORE, lambda store: None).view.task_selected == 0

    def test_o_adds_an_open_task_below_the_first_row_and_selects_it(self) -> None:
        arranged = added_task(
            _on(_FALSE, 0), _STORE, lambda store: None, lambda: "n", "new", below=True
        )
        assert _selected_id(arranged) == "n"
