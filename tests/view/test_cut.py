"""The cut of a row to the width of its column: one row, ending in one mark, never wrapped."""

import pytest

from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import ELLIPSIS, Column, View, column_lines, column_rows, cut_row

pytestmark = pytest.mark.view


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented task."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, title, "", status, None, None, "", parent, position, False, ())


# Two task lists: one with a task and its subtask, and one with none.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "Weekend", ""),
            (_task("a", "Book a hotel", "1"), _task("s", "Pick a room", "1", parent="a")),
        ),
        StoredList(TaskList("l2", "Nothing", ""), ()),
    )
)


class TestCutRow:
    def test_a_row_that_fits_is_kept(self) -> None:
        assert cut_row("abc", 3) == "abc"

    def test_a_row_one_cell_too_long_ends_in_the_mark(self) -> None:
        assert cut_row("abcd", 3) == "ab…"

    def test_the_cut_row_is_as_wide_as_the_column(self) -> None:
        assert len(cut_row("abcdefgh", 5)) == 5

    def test_a_column_one_cell_wide_holds_the_mark_alone(self) -> None:
        assert cut_row("abc", 1) == "…"

    def test_a_column_of_no_width_holds_nothing(self) -> None:
        assert cut_row("abc", 0) == ""

    def test_an_empty_row_is_kept(self) -> None:
        assert cut_row("", 5) == ""

    def test_a_wide_character_counts_two_cells(self) -> None:
        assert cut_row("日本語", 5) == "日本…"

    def test_a_wide_character_that_would_cross_the_end_is_dropped(self) -> None:
        assert cut_row("ab日", 3) == "ab…"

    def test_a_combining_mark_takes_no_cell(self) -> None:
        assert cut_row("e\u0301e\u0301e\u0301", 3) == "e\u0301e\u0301e\u0301"


class TestColumnRows:
    def test_a_task_list_is_cut_with_its_selection_mark_counted(self) -> None:
        assert column_rows(View(), _STORE, Column.LISTS, 5) == ["> We…", "  No…"]

    def test_a_task_is_cut_with_its_marks_counted(self) -> None:
        assert column_rows(View(), _STORE, Column.TASKS, 11)[0] == "> [ ] Book…"

    def test_the_indent_of_a_subtask_counts_against_the_width(self) -> None:
        assert column_rows(View(), _STORE, Column.TASKS, 12)[1] == "    [ ] Pic…"

    def test_the_rows_that_fit_are_the_lines_of_the_column(self) -> None:
        assert column_rows(View(), _STORE, Column.TASKS, 40) == column_lines(
            View(), _STORE, Column.TASKS
        )

    def test_the_detail_is_wrapped_never_cut(self) -> None:
        assert ELLIPSIS not in "".join(column_rows(View(), _STORE, Column.DETAIL, 3))

    def test_the_detail_lines_that_fit_are_its_rows(self) -> None:
        assert column_rows(View(), _STORE, Column.DETAIL, 80) == column_lines(
            View(), _STORE, Column.DETAIL
        )

    def test_a_task_list_with_no_task_gives_no_row(self) -> None:
        assert column_rows(View(list_selected=1), _STORE, Column.TASKS, 5) == []
