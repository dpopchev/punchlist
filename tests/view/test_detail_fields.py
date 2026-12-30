"""The fields of the detail in the view: j and k move between them, and the row each starts at."""

import pytest

from punchlist.detail import DetailField
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Column,
    View,
    column_rows,
    detail_row,
    moved_down_view,
    moved_left_view,
    moved_up_view,
    selected_row_at,
    window_row_at,
    wrapped_rows,
)

pytestmark = pytest.mark.view


def _task(id: str, position: str, notes: str = "") -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, notes, TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_STORE = Store(
    (
        StoredList(TaskList("l1", "Trips", ""), (_task("a", "1", "n1\nn2"), _task("b", "2"))),
        StoredList(TaskList("l2", "Errands", ""), (_task("e", "1"),)),
        StoredList(TaskList("l3", "Nothing", ""), ()),
    )
)


def _detail(
    field: DetailField = DetailField.TITLE, *, list_selected: int = 0, task_selected: int = 0
) -> View:
    """The view with the focus on the detail and that field selected."""
    return View(
        Column.DETAIL,
        list_selected=list_selected,
        task_selected=task_selected,
        field_selected=field,
    )


class TestJAndKInTheDetail:
    def test_j_selects_the_notes_after_the_title(self) -> None:
        assert moved_down_view(_detail(), _STORE) == _detail(DetailField.NOTES)

    def test_j_selects_the_due_date_after_the_notes(self) -> None:
        assert moved_down_view(_detail(DetailField.NOTES), _STORE) == _detail(DetailField.DUE)

    def test_j_on_the_due_date_keeps_it(self) -> None:
        assert moved_down_view(_detail(DetailField.DUE), _STORE) == _detail(DetailField.DUE)

    def test_k_selects_the_notes_before_the_due_date(self) -> None:
        assert moved_up_view(_detail(DetailField.DUE), _STORE) == _detail(DetailField.NOTES)

    def test_k_on_the_title_keeps_it(self) -> None:
        assert moved_up_view(_detail(), _STORE) == _detail()

    def test_j_leaves_the_selected_task_alone(self) -> None:
        assert moved_down_view(_detail(task_selected=1), _STORE).task_selected == 1

    def test_a_task_with_no_notes_offers_its_notes_and_its_due_date(self) -> None:
        view = moved_down_view(moved_down_view(_detail(task_selected=1), _STORE), _STORE)
        assert view.field_selected is DetailField.DUE

    @pytest.mark.parametrize("move", [moved_down_view, moved_up_view])
    def test_a_task_list_that_shows_no_task_moves_no_field(self, move: object) -> None:
        view = _detail(DetailField.NOTES, list_selected=2)
        assert move(view, _STORE) == view  # type: ignore[operator]


class TestTheFieldFollowsTheTask:
    def test_another_task_selects_its_title(self) -> None:
        view = View(Column.TASKS, field_selected=DetailField.DUE)
        assert moved_down_view(view, _STORE).field_selected is DetailField.TITLE

    def test_another_task_list_selects_the_title_of_its_first_task(self) -> None:
        view = View(Column.LISTS, field_selected=DetailField.DUE)
        assert moved_down_view(view, _STORE).field_selected is DetailField.TITLE

    def test_h_keeps_the_field(self) -> None:
        assert moved_left_view(_detail(DetailField.DUE), _STORE).field_selected is DetailField.DUE

    def test_j_on_the_last_task_keeps_the_field(self) -> None:
        view = View(Column.TASKS, task_selected=1, field_selected=DetailField.DUE)
        assert moved_down_view(view, _STORE).field_selected is DetailField.DUE


class TestTheRowsOfTheDetail:
    def test_a_line_that_fits_is_one_row(self) -> None:
        assert wrapped_rows("Title: a", 20) == ["Title: a"]

    def test_a_longer_line_breaks_at_its_spaces(self) -> None:
        assert wrapped_rows("Title: one two three", 10) == ["Title: one", "two three"]

    def test_a_line_of_the_notes_keeps_its_indentation(self) -> None:
        assert wrapped_rows("  one two three", 9) == ["  one two", "  three"]

    def test_a_word_longer_than_the_width_is_broken(self) -> None:
        assert wrapped_rows("  abcdefghij", 6) == ["  abcd", "  efgh", "  ij"]

    def test_no_width_keeps_the_line_whole(self) -> None:
        assert wrapped_rows("Title: one two three", 0) == ["Title: one two three"]

    def test_an_empty_line_is_one_row(self) -> None:
        assert wrapped_rows("", 10) == [""]

    def test_the_detail_draws_its_lines_wrapped(self) -> None:
        store = Store((StoredList(TaskList("l1", "T", ""), (_task("a", "1", "one two three"),)),))
        assert column_rows(View(), store, Column.DETAIL, 9) == [
            "Title: a",
            "Notes:",
            "  one two",
            "  three",
            "Due:",
            "Status:",
            "open",
        ]


class TestTheRowOfTheSelectedField:
    @pytest.mark.parametrize(
        ("field", "row"), [(DetailField.TITLE, 0), (DetailField.NOTES, 1), (DetailField.DUE, 4)]
    )
    def test_each_field_starts_at_its_line(self, field: DetailField, row: int) -> None:
        assert detail_row(_detail(field), _STORE, 40) == row

    def test_the_due_date_stands_below_the_rows_the_notes_wrap_into(self) -> None:
        store = Store((StoredList(TaskList("l1", "T", ""), (_task("a", "1", "one two three"),)),))
        assert detail_row(_detail(DetailField.DUE), store, 9) == 4

    def test_a_task_list_that_shows_no_task_gives_row_0(self) -> None:
        assert detail_row(_detail(DetailField.DUE, list_selected=2), _STORE, 40) == 0

    def test_the_detail_gives_it_as_its_selected_row(self) -> None:
        assert selected_row_at(_detail(DetailField.DUE), _STORE, Column.DETAIL, 40) == 4

    def test_the_tasks_give_the_selected_task(self) -> None:
        assert selected_row_at(View(task_selected=1), _STORE, Column.TASKS, 40) == 1

    def test_the_task_lists_give_the_selected_task_list(self) -> None:
        assert selected_row_at(View(list_selected=2), _STORE, Column.LISTS, 40) == 2


class TestTheRowAWindowFollows:
    def test_the_detail_with_the_focus_on_it_follows_the_field_selected(self) -> None:
        assert window_row_at(_detail(DetailField.DUE), _STORE, Column.DETAIL, 40) == 4

    def test_the_detail_the_focus_has_left_follows_its_first_row(self) -> None:
        view = View(Column.TASKS, field_selected=DetailField.DUE)
        assert window_row_at(view, _STORE, Column.DETAIL, 40) == 0

    def test_the_detail_the_focus_has_moved_off_to_the_task_lists_follows_its_first_row(
        self,
    ) -> None:
        view = View(Column.LISTS, field_selected=DetailField.NOTES)
        assert window_row_at(view, _STORE, Column.DETAIL, 40) == 0

    def test_the_tasks_follow_the_selected_task_as_before(self) -> None:
        assert window_row_at(View(Column.TASKS, task_selected=1), _STORE, Column.TASKS, 40) == 1
