"""The decisions of the view on an edited field of the detail: what i opens, the due date typed,
the notes the editor saved and the title edited in the detail."""

import pytest

from punchlist.detail import DetailField
from punchlist.store import Store, StoredList, local_change_count, pulled_store
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    NOTES_LIMIT,
    Arrangement,
    Column,
    DueError,
    FieldEdit,
    View,
    due_from_typed,
    edited_due,
    edited_notes,
    edited_title,
    enter_edits,
    field_to_edit,
    no_day_line,
)

pytestmark = pytest.mark.command

_DUE = "2027-01-15T00:00:00.000Z"
_OTHER = "2027-02-01T00:00:00.000Z"


def _task(id: str, title: str, notes: str, due: str | None, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, notes, TaskStatus.NEEDS_ACTION, due, None, "", None, position, False, ())


_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(
                TaskList("l1", "Errands", ""),
                (
                    _task("a", "Alpha", "First\nSecond", _DUE, "1"),
                    _task("b", "Bravo", "", None, "2"),
                ),
            ),
            StoredList(TaskList("l2", "Cleared", ""), ()),
        )
    ),
)


def _on(field: DetailField, task: int = 0, list_selected: int = 0) -> View:
    """The view with the focus on the detail of that task and that field selected."""
    return View(Column.DETAIL, list_selected, task, field)


class _Saves:
    """A fake save that keeps each store it is given."""

    def __init__(self) -> None:
        self.stores: list[Store] = []

    def __call__(self, store: Store) -> None:
        self.stores.append(store)


def _failing(store: Store) -> None:
    """A fake save that says the disk is full."""
    raise OSError("disk full")


def _due(view: View, due: str | None) -> tuple[Arrangement, list[Store]]:
    """The arrangement after that due date given in the view, and the stores saved."""
    saves = _Saves()
    return edited_due(view, _STORE, saves, due), saves.stores


def _notes(view: View, notes: str) -> tuple[Arrangement, list[Store]]:
    """The arrangement after those notes given in the view, and the stores saved."""
    saves = _Saves()
    return edited_notes(view, _STORE, saves, notes), saves.stores


class TestWhatIOpens:
    def test_on_the_title_of_the_detail_it_is_the_title(self) -> None:
        assert field_to_edit(_on(DetailField.TITLE), _STORE) == FieldEdit(
            DetailField.TITLE, "Alpha"
        )

    def test_on_the_notes_it_is_the_notes_whole(self) -> None:
        edit = field_to_edit(_on(DetailField.NOTES), _STORE)
        assert edit == FieldEdit(DetailField.NOTES, "First\nSecond")

    def test_on_the_due_date_it_is_the_day(self) -> None:
        assert field_to_edit(_on(DetailField.DUE), _STORE) == FieldEdit(
            DetailField.DUE, "2027-01-15"
        )

    def test_on_the_due_date_of_a_task_with_none_it_is_empty(self) -> None:
        assert field_to_edit(_on(DetailField.DUE, 1), _STORE) == FieldEdit(DetailField.DUE, "")

    def test_on_the_notes_of_a_task_with_none_they_are_empty(self) -> None:
        assert field_to_edit(_on(DetailField.NOTES, 1), _STORE) == FieldEdit(DetailField.NOTES, "")

    def test_on_the_tasks_it_is_the_title_of_the_task(self) -> None:
        view = View(Column.TASKS, task_selected=1, field_selected=DetailField.DUE)
        assert field_to_edit(view, _STORE) == FieldEdit(DetailField.TITLE, "Bravo")

    def test_on_the_task_lists_it_is_the_title_of_the_task_list(self) -> None:
        assert field_to_edit(View(), _STORE) == FieldEdit(DetailField.TITLE, "Errands")

    @pytest.mark.parametrize("field", list(DetailField))
    def test_on_the_detail_of_a_task_list_that_shows_no_task_there_is_none(
        self, field: DetailField
    ) -> None:
        assert field_to_edit(_on(field, 0, 1), _STORE) is None

    def test_in_a_store_with_no_task_list_there_is_none(self) -> None:
        assert field_to_edit(_on(DetailField.NOTES), Store()) is None


class TestWhatEnterDoes:
    def test_on_the_detail_it_edits(self) -> None:
        assert enter_edits(_on(DetailField.NOTES)) is True

    @pytest.mark.parametrize("focus", [Column.LISTS, Column.TASKS])
    def test_elsewhere_it_moves_the_focus(self, focus: Column) -> None:
        assert enter_edits(View(focus)) is False


class TestADayTyped:
    def test_it_is_the_due_date_of_google(self) -> None:
        assert due_from_typed("2027-01-15") == _DUE

    def test_the_spaces_around_it_are_dropped(self) -> None:
        assert due_from_typed("  2027-01-15 ") == _DUE

    def test_a_leap_day_is_a_day(self) -> None:
        assert due_from_typed("2028-02-29") == "2028-02-29T00:00:00.000Z"

    @pytest.mark.parametrize("typed", ["", "   "])
    def test_an_empty_text_takes_the_date_away(self, typed: str) -> None:
        assert due_from_typed(typed) is None

    @pytest.mark.parametrize(
        "typed",
        [
            "2027-02-30",
            "2027-02-29",
            "2027-13-01",
            "2027-00-10",
            "2027-1-5",
            "20270115",
            "2027-01-15T10:00",
            "15-01-2027",
            "tomorrow",
            "\uff12\uff10\uff12\uff17-\uff10\uff11-\uff11\uff15",
        ],
    )
    def test_a_text_that_is_no_day_is_refused(self, typed: str) -> None:
        with pytest.raises(DueError):
            due_from_typed(typed)

    def test_the_refusal_is_the_line_of_the_text_typed(self) -> None:
        with pytest.raises(DueError, match=r"^2027-02-30 is no day"):
            due_from_typed(" 2027-02-30 ")


class TestTheLineOfARefusal:
    def test_it_names_the_text_typed(self) -> None:
        assert no_day_line("tomorrow").startswith("tomorrow is no day")

    def test_it_says_how_a_day_is_typed(self) -> None:
        assert "YYYY-MM-DD" in no_day_line("tomorrow")

    def test_it_says_nothing_is_saved(self) -> None:
        assert "nothing saved" in no_day_line("tomorrow")

    def test_it_fits_under_the_columns_of_80_for_a_text_of_ten(self) -> None:
        assert 0 < len(no_day_line("2027-02-30")) <= 78

    def test_a_long_text_is_cut_so_the_line_fits_under_the_columns_of_80(self) -> None:
        assert 0 < len(no_day_line("x" * 200)) <= 78

    def test_a_long_text_is_cut_with_the_mark_of_a_cut(self) -> None:
        assert no_day_line("next tuesday at noon").startswith("next tues\u2026 is no day")


class TestADueDateGiven:
    def test_the_task_takes_it(self) -> None:
        assert _due(_on(DetailField.DUE), _OTHER)[0].store.lists[0].tasks[0].due == _OTHER

    def test_the_whole_store_is_saved_once(self) -> None:
        arranged, saved = _due(_on(DetailField.DUE), _OTHER)
        assert saved == [arranged.store]

    def test_the_view_is_kept(self) -> None:
        assert _due(_on(DetailField.DUE), _OTHER)[0].view == _on(DetailField.DUE)

    def test_none_takes_it_away(self) -> None:
        assert _due(_on(DetailField.DUE), None)[0].store.lists[0].tasks[0].due is None

    def test_a_task_with_none_takes_one(self) -> None:
        assert _due(_on(DetailField.DUE, 1), _OTHER)[0].store.lists[0].tasks[1].due == _OTHER

    def test_it_counts_one_change(self) -> None:
        assert local_change_count(_due(_on(DetailField.DUE), _OTHER)[0].store) == 1

    def test_the_same_day_saves_nothing(self) -> None:
        assert _due(_on(DetailField.DUE), _DUE)[1] == []

    def test_the_same_day_in_another_form_of_google_saves_nothing(self) -> None:
        assert _due(_on(DetailField.DUE), "2027-01-15T00:00:00Z")[1] == []

    def test_none_for_a_task_with_none_saves_nothing(self) -> None:
        assert _due(_on(DetailField.DUE, 1), None)[1] == []

    @pytest.mark.parametrize("view", [_on(DetailField.NOTES), View(Column.TASKS), View()])
    def test_a_view_off_the_due_date_saves_nothing(self, view: View) -> None:
        assert _due(view, _OTHER)[1] == []

    def test_a_task_list_that_shows_no_task_saves_nothing(self) -> None:
        assert _due(_on(DetailField.DUE, 0, 1), _OTHER)[1] == []

    def test_a_save_that_fails_raises_its_error(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            edited_due(_on(DetailField.DUE), _STORE, _failing, _OTHER)


class TestTheNotesSaved:
    def test_the_task_takes_them(self) -> None:
        assert _notes(_on(DetailField.NOTES), "Other")[0].store.lists[0].tasks[0].notes == "Other"

    def test_the_whole_store_is_saved_once(self) -> None:
        arranged, saved = _notes(_on(DetailField.NOTES), "Other")
        assert saved == [arranged.store]

    def test_the_view_is_kept(self) -> None:
        assert _notes(_on(DetailField.NOTES), "Other")[0].view == _on(DetailField.NOTES)

    def test_empty_notes_take_them_away(self) -> None:
        assert _notes(_on(DetailField.NOTES), "")[0].store.lists[0].tasks[0].notes == ""

    def test_they_count_one_change(self) -> None:
        assert local_change_count(_notes(_on(DetailField.NOTES), "Other")[0].store) == 1

    def test_the_notes_as_they_were_save_nothing(self) -> None:
        assert _notes(_on(DetailField.NOTES), "First\nSecond")[1] == []

    def test_notes_longer_than_the_limit_of_google_are_cut_to_it(self) -> None:
        arranged, _ = _notes(_on(DetailField.NOTES), "x" * 8197)
        assert len(arranged.store.lists[0].tasks[0].notes) == 8192

    def test_the_limit_is_that_of_google(self) -> None:
        assert NOTES_LIMIT == 8192

    @pytest.mark.parametrize("view", [_on(DetailField.DUE), View(Column.TASKS), View()])
    def test_a_view_off_the_notes_saves_nothing(self, view: View) -> None:
        assert _notes(view, "Other")[1] == []

    def test_a_save_that_fails_raises_its_error(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            edited_notes(_on(DetailField.NOTES), _STORE, _failing, "Other")


class TestTheTitleEditedInTheDetail:
    def test_the_task_takes_it(self) -> None:
        arranged = edited_title(_on(DetailField.TITLE), _STORE, _Saves(), "Zed")
        assert arranged.store.lists[0].tasks[0].title == "Zed"

    def test_the_view_is_kept(self) -> None:
        arranged = edited_title(_on(DetailField.TITLE), _STORE, _Saves(), "Zed")
        assert arranged.view == _on(DetailField.TITLE)

    def test_the_title_as_it_was_saves_nothing(self) -> None:
        saves = _Saves()
        edited_title(_on(DetailField.TITLE), _STORE, saves, "Alpha")
        assert saves.stores == []

    @pytest.mark.parametrize("field", [DetailField.NOTES, DetailField.DUE])
    def test_with_another_field_selected_it_saves_nothing(self, field: DetailField) -> None:
        saves = _Saves()
        edited_title(_on(field), _STORE, saves, "Zed")
        assert saves.stores == []
