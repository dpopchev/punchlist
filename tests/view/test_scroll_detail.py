"""The scroll of the detail: the top a scroll key gives and the field that stays in view.

The detail is read at 28 cells by 21 rows, the size the frame of a terminal of 80 by 24 leaves it.
Alpha has notes of 25 lines, so its detail takes 29 rows, Charlie notes of 60 lines, so 64 rows,
and Bravo one line, so 5 rows; the lines are short, so none wraps.
"""

import pytest

from punchlist.detail import DetailField
from punchlist.store import Store, StoredList
from punchlist.task import Link, Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Column,
    Scroll,
    View,
    clamped_top,
    detail_rows_of,
    scrolled_top,
    scrolled_view,
)

pytestmark = pytest.mark.view

_SIZE = (28, 21)


def _task(id: str, title: str, lines: int, links: int = 0) -> Task:
    """An invented open task with notes of `lines` short lines, a due date and `links` links."""
    notes = "\n".join(f"{title} note row {number:02d}" for number in range(1, lines + 1))
    attached = tuple(Link("email", f"link {number:02d}", "x") for number in range(links))
    return Task(
        id,
        title,
        notes,
        TaskStatus.NEEDS_ACTION,
        "2027-01-15T00:00:00.000Z",
        None,
        "",
        None,
        id,
        False,
        attached,
    )


_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Errands", ""),
            (
                _task("1", "Alpha", 25),
                _task("2", "Bravo", 1),
                _task("3", "Charlie", 60),
                _task("4", "Delta", 2, links=25),
            ),
        ),
    )
)


def _view(task: int, field: DetailField = DetailField.TITLE) -> View:
    """The view with the focus on the detail of the task, the field selected."""
    return View(focus=Column.DETAIL, task_selected=task, field_selected=field)


class TestTheTopKept:
    def test_a_top_inside_the_rows_is_kept(self) -> None:
        assert clamped_top(64, 21, 12) == 12

    def test_a_top_past_the_last_place_stands_on_it(self) -> None:
        assert clamped_top(64, 21, 50) == 43

    def test_a_top_before_the_first_row_stands_on_it(self) -> None:
        assert clamped_top(64, 21, -3) == 0

    def test_rows_that_fit_the_height_have_the_top_0(self) -> None:
        assert clamped_top(5, 21, 3) == 0

    def test_with_no_height_the_top_is_kept(self) -> None:
        assert clamped_top(64, 0, 7) == 7


class TestTheTopAfterAScroll:
    def test_a_row_down_moves_the_top_by_one(self) -> None:
        assert scrolled_top(64, 21, 5, Scroll.ROW_DOWN) == 6

    def test_a_row_up_moves_the_top_by_one(self) -> None:
        assert scrolled_top(64, 21, 5, Scroll.ROW_UP) == 4

    def test_half_a_column_down_moves_the_top_by_half_the_height(self) -> None:
        assert scrolled_top(64, 21, 5, Scroll.HALF_DOWN) == 15

    def test_half_a_column_up_moves_the_top_by_half_the_height(self) -> None:
        assert scrolled_top(64, 21, 15, Scroll.HALF_UP) == 5

    def test_the_top_stops_where_the_last_row_stands_on_the_last_row_shown(self) -> None:
        assert scrolled_top(64, 21, 40, Scroll.HALF_DOWN) == 43

    def test_the_top_stops_on_the_first_row(self) -> None:
        assert scrolled_top(64, 21, 3, Scroll.HALF_UP) == 0

    def test_rows_that_fit_the_height_keep_the_top_0(self) -> None:
        assert scrolled_top(5, 21, 0, Scroll.HALF_DOWN) == 0

    def test_a_height_of_one_row_scrolls_half_a_column_by_one_row(self) -> None:
        assert scrolled_top(10, 1, 3, Scroll.HALF_DOWN) == 4

    def test_with_no_height_the_top_is_kept(self) -> None:
        assert scrolled_top(64, 0, 7, Scroll.HALF_DOWN) == 7


class TestTheRowsOfAField:
    def test_the_title_is_the_first_row(self) -> None:
        assert detail_rows_of(_view(0), _STORE, 28, DetailField.TITLE) == range(0, 1)

    def test_the_notes_are_their_name_and_the_25_lines(self) -> None:
        assert detail_rows_of(_view(0), _STORE, 28, DetailField.NOTES) == range(1, 27)

    def test_the_due_date_takes_the_rows_to_the_end_of_the_detail(self) -> None:
        assert detail_rows_of(_view(0), _STORE, 28, DetailField.DUE) == range(27, 29)

    def test_a_line_that_wraps_counts_its_rows(self) -> None:
        assert detail_rows_of(_view(0), _STORE, 14, DetailField.NOTES) == range(1, 52)

    def test_no_task_selected_gives_no_row(self) -> None:
        assert detail_rows_of(_view(5), _STORE, 28, DetailField.NOTES) == range(0)


class TestTheViewAfterAScroll:
    def test_half_a_column_down_sets_the_top(self) -> None:
        assert scrolled_view(_view(2), _STORE, _SIZE, 0, Scroll.HALF_DOWN).detail_top == 10

    def test_the_field_stays_selected_while_a_row_of_it_is_shown(self) -> None:
        seen = scrolled_view(_view(2, DetailField.NOTES), _STORE, _SIZE, 0, Scroll.HALF_DOWN)
        assert seen.field_selected is DetailField.NOTES

    def test_the_notes_are_selected_when_the_title_leaves_the_rows_shown(self) -> None:
        seen = scrolled_view(_view(2), _STORE, _SIZE, 0, Scroll.ROW_DOWN)
        assert seen.field_selected is DetailField.NOTES

    def test_the_due_date_is_selected_when_the_notes_leave_the_rows_shown_going_down(self) -> None:
        seen = scrolled_view(_view(3, DetailField.NOTES), _STORE, _SIZE, 0, Scroll.HALF_DOWN)
        assert seen.field_selected is DetailField.DUE

    def test_the_notes_are_selected_when_the_due_date_leaves_the_rows_shown_going_up(self) -> None:
        seen = scrolled_view(_view(2, DetailField.DUE), _STORE, _SIZE, 43, Scroll.HALF_UP)
        assert seen.field_selected is DetailField.NOTES

    def test_the_title_gives_way_to_the_field_of_the_first_row_shown_after_half_a_column(
        self,
    ) -> None:
        seen = scrolled_view(_view(0), _STORE, _SIZE, 0, Scroll.HALF_DOWN)
        assert seen.field_selected is DetailField.NOTES

    def test_a_detail_that_fits_the_column_is_as_it_was(self) -> None:
        assert scrolled_view(_view(1), _STORE, _SIZE, 0, Scroll.HALF_DOWN) == _view(1)

    def test_with_the_focus_on_the_tasks_the_view_is_as_it_was(self) -> None:
        view = View(focus=Column.TASKS, task_selected=2)
        assert scrolled_view(view, _STORE, _SIZE, 0, Scroll.HALF_DOWN) == view

    def test_with_the_focus_on_the_task_lists_the_view_is_as_it_was(self) -> None:
        view = View(focus=Column.LISTS, task_selected=2)
        assert scrolled_view(view, _STORE, _SIZE, 0, Scroll.HALF_DOWN) == view

    def test_with_no_height_the_view_is_as_it_was(self) -> None:
        assert scrolled_view(_view(2), _STORE, (28, 0), 0, Scroll.HALF_DOWN) == _view(2)

    def test_a_view_starts_with_no_top_set(self) -> None:
        assert View().detail_top is None
