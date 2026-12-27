"""The window of a column: which rows of a column are shown for a selected row and a height."""

import pytest

from punchlist.detail import DetailField
from punchlist.view import Column, View, Window, selected_row, shown_window, window_top

pytestmark = pytest.mark.view

# A column of 30 rows is read at the height 10 unless a test says otherwise.


class TestWindowTop:
    def test_a_selection_inside_the_window_keeps_the_top(self) -> None:
        assert window_top(30, 5, 10, 3) == 3

    def test_a_selection_on_the_first_row_of_the_window_keeps_the_top(self) -> None:
        assert window_top(30, 3, 10, 3) == 3

    def test_a_selection_on_the_last_row_of_the_window_keeps_the_top(self) -> None:
        assert window_top(30, 12, 10, 3) == 3

    def test_a_selection_one_row_below_the_window_moves_the_top_by_one(self) -> None:
        assert window_top(30, 13, 10, 3) == 4

    def test_a_selection_far_below_the_window_stands_on_its_last_row(self) -> None:
        assert window_top(30, 20, 10, 0) == 11

    def test_a_selection_above_the_window_stands_on_its_first_row(self) -> None:
        assert window_top(30, 2, 10, 5) == 2

    def test_the_last_row_selected_leaves_the_last_rows_shown(self) -> None:
        assert window_top(30, 29, 10, 0) == 20

    def test_a_column_that_fits_the_height_has_the_top_0(self) -> None:
        assert window_top(5, 4, 10, 0) == 0

    def test_a_column_that_fits_the_height_has_the_top_0_whatever_the_last_top(self) -> None:
        assert window_top(5, 4, 10, 3) == 0

    def test_a_height_made_smaller_keeps_the_selection_on_the_last_row(self) -> None:
        assert window_top(30, 8, 3, 0) == 6

    def test_a_height_made_larger_leaves_no_empty_row_below(self) -> None:
        assert window_top(30, 29, 10, 25) == 20

    def test_a_selection_past_the_rows_stands_on_the_last_row(self) -> None:
        assert window_top(5, 9, 3, 0) == 2

    def test_a_column_with_no_row_has_the_top_0(self) -> None:
        assert window_top(0, 0, 10, 0) == 0

    def test_no_height_keeps_the_top_as_it_was(self) -> None:
        assert window_top(30, 8, 0, 4) == 4

    def test_the_top_is_kept_by_the_same_arguments_again(self) -> None:
        assert window_top(30, 20, 10, window_top(30, 20, 10, 0)) == 11


_ROWS = tuple("abcdefgh")


class TestShownWindow:
    def test_the_rows_shown_are_those_from_the_top_as_many_as_the_height(self) -> None:
        assert shown_window(_ROWS, 6, 3, 0).rows == ("e", "f", "g")

    def test_the_top_is_the_one_of_the_window(self) -> None:
        assert shown_window(_ROWS, 6, 3, 0).top == 4

    def test_a_column_that_fits_shows_all_its_rows(self) -> None:
        assert shown_window(_ROWS, 6, 10, 0).rows == _ROWS

    def test_the_window_moves_only_when_the_selection_leaves_it(self) -> None:
        assert shown_window(_ROWS, 3, 3, 2).rows == ("c", "d", "e")

    def test_a_column_with_no_row_shows_none(self) -> None:
        assert shown_window((), 0, 3, 0) == Window(0, ())

    def test_no_height_shows_no_row(self) -> None:
        assert shown_window(_ROWS, 6, 0, 0).rows == ()


class TestSelectedRow:
    def test_the_selected_row_of_the_task_lists_is_the_selected_task_list(self) -> None:
        assert selected_row(View(Column.TASKS, 4, 2), Column.LISTS) == 4

    def test_the_selected_row_of_the_tasks_is_the_selected_task(self) -> None:
        assert selected_row(View(Column.LISTS, 4, 2), Column.TASKS) == 2

    def test_the_selected_row_of_the_detail_is_its_first_line(self) -> None:
        assert selected_row(View(Column.DETAIL, 4, 2, DetailField.NOTES), Column.DETAIL) == 0
