"""The criterion of S-0044: a detail longer than its column is read whole in the view.

Through ViewApp with the test driver of Textual in a terminal of 80 by 24, where the frame leaves
the detail 21 rows, pressing keys, with a fake save, never main(); the data is invented. The task
list Errands holds Alpha, with 25 lines of notes and a due date (29 rows in the detail), Bravo,
with one line of notes and a due date, and Charlie, with 60 lines of notes and a due date (64 rows).
The scroll keys are Ctrl+d and Ctrl+u, half a column down and up, and Ctrl+e and Ctrl+y, one row
down and up. The tests that pass on main, which has none of them, stand outside the mark.
"""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from textual.geometry import Region
from textual.widgets import Static

from punchlist.store import Store, StoredList, pulled_store
from punchlist.sync import Sync
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view_app import ViewApp

pytestmark = pytest.mark.functional

_NOT_YET = pytest.mark.xfail(strict=True, reason="S-0044: no key scrolls the detail yet")


def _task(id: str, title: str, notes: str, due: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, notes, TaskStatus.NEEDS_ACTION, due, None, "", None, position, False, ())


def _notes(name: str, lines: int) -> str:
    """The notes of `lines` lines, each its name and its number: `Alpha note row 01`."""
    return "\n".join(f"{name} note row {number:02d}" for number in range(1, lines + 1))


_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(
                TaskList("l1", "Errands", ""),
                (
                    _task("a", "Alpha", _notes("Alpha", 25), "2027-01-15T00:00:00.000Z", "10"),
                    _task("b", "Bravo", "Short note", "2027-02-01T00:00:00.000Z", "20"),
                    _task("c", "Charlie", _notes("Charlie", 60), "2027-03-01T00:00:00.000Z", "30"),
                ),
            ),
        )
    ),
)
_TO_ALPHA = ["l", "l"]
_TO_BRAVO = ["l", "j", "l"]
_TO_CHARLIE = ["l", "j", "j", "l"]
_HALF_DOWN = "ctrl+d"
_HALF_UP = "ctrl+u"
_ROW_DOWN = "ctrl+e"
_ROW_UP = "ctrl+y"
_SCROLL_KEYS = [_HALF_DOWN, _HALF_UP, _ROW_DOWN, _ROW_UP]


@dataclass(frozen=True)
class _Seen:
    """What a scenario left: the rows the detail paints, the text drawn in reverse, the focus."""

    rows: list[str]
    marked: str
    tasks: str


def _painted(widget: Static) -> tuple[list[str], str]:
    """The rows the column paints inside its padding, and the text of them drawn in reverse."""
    outer = widget.outer_size
    strips = widget.render_lines(Region(0, 0, outer.width, outer.height))
    start = 1 + bool(widget.styles.border_left[0])
    rows = [strip.text[start:-1].rstrip() for strip in strips]
    marked = "".join(
        segment.text
        for strip in strips
        for segment in strip
        if segment.style is not None and segment.style.reverse
    )
    return [row for row in rows if row], marked.strip()


def _scenario(keys: Sequence[str]) -> _Seen:
    """Open the view of the store in 80 by 24, press the keys, and read the detail and the tasks."""

    async def drive() -> _Seen:
        app = ViewApp(_STORE, Sync.LOCAL_ONLY, lambda store: None, lambda: "new")
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.press(*keys)
            await pilot.pause()
            rows, marked = _painted(app.query_one("#detail", Static))
            return _Seen(rows, marked, _painted(app.query_one("#tasks", Static))[1])

    return asyncio.run(drive())


class TestADetailThatFitsIsNotMoved:
    def test_no_scroll_key_moves_a_row_of_it(self) -> None:
        assert _scenario([*_TO_BRAVO, *_SCROLL_KEYS]).rows == _scenario(_TO_BRAVO).rows

    def test_no_scroll_key_changes_the_field_selected(self) -> None:
        assert _scenario([*_TO_BRAVO, *_SCROLL_KEYS]).marked == "Title: Bravo"

    def test_it_is_drawn_whole_from_its_title(self) -> None:
        assert _scenario(_TO_BRAVO).rows == [
            "Title: Bravo",
            "Notes:",
            "  Short note",
            "Due: 2027-02-01",
            "Status: open",
        ]


class TestNothingButTheFocusOnTheDetailScrolls:
    def test_with_the_focus_on_the_tasks_no_scroll_key_moves_a_row(self) -> None:
        assert _scenario(["l", *_SCROLL_KEYS]).rows == _scenario(["l"]).rows

    def test_with_the_focus_on_the_task_lists_no_scroll_key_moves_a_row(self) -> None:
        assert _scenario(_SCROLL_KEYS).rows == _scenario([]).rows

    def test_with_the_focus_on_the_tasks_no_scroll_key_selects_another_task(self) -> None:
        assert _scenario(["l", *_SCROLL_KEYS]).tasks == "> [ ] Alpha"


class TestJAndKKeepTheSelectedFieldInView:
    def test_j_twice_on_long_notes_draws_the_due_date_in_reverse(self) -> None:
        assert _scenario([*_TO_ALPHA, "j", "j"]).marked == "Due: 2027-01-15"

    def test_j_twice_on_notes_of_60_lines_draws_the_due_date_as_the_last_row(self) -> None:
        assert _scenario([*_TO_CHARLIE, "j", "j"]).rows[-1] == "Due: 2027-03-01"

    def test_j_then_k_on_notes_of_60_lines_draws_the_notes_in_reverse(self) -> None:
        assert _scenario([*_TO_CHARLIE, "j", "j", "k"]).marked == "Notes:"


class TestAnotherTaskIsDrawnFromItsTitle:
    def test_the_detail_of_the_task_selected_again_starts_at_its_title(self) -> None:
        keys = [*_TO_CHARLIE, _HALF_DOWN, _HALF_DOWN, "h", "k", "j", "l"]
        assert _scenario(keys).rows[0] == "Title: Charlie"


class TestTheKeysBringEveryRowIntoView:
    @_NOT_YET
    def test_half_a_column_down_on_a_detail_of_29_rows_draws_the_status(self) -> None:
        assert _scenario([*_TO_ALPHA, _HALF_DOWN]).rows[-1] == "Status: open"

    @_NOT_YET
    def test_half_a_column_down_three_times_draws_the_middle_of_60_lines(self) -> None:
        keys = [*_TO_CHARLIE, _HALF_DOWN, _HALF_DOWN, _HALF_DOWN]
        assert _scenario(keys).rows[0] == "  Charlie note row 29"

    @_NOT_YET
    def test_half_a_column_down_five_times_draws_the_status_of_notes_of_60_lines(self) -> None:
        assert _scenario([*_TO_CHARLIE, *[_HALF_DOWN] * 5]).rows[-1] == "Status: open"

    @_NOT_YET
    def test_half_a_column_up_twice_from_the_end_draws_the_notes_from_their_line_22(self) -> None:
        keys = [*_TO_CHARLIE, *[_HALF_DOWN] * 5, _HALF_UP, _HALF_UP]
        assert _scenario(keys).rows[0] == "  Charlie note row 22"

    def test_half_a_column_up_as_often_draws_the_title_again(self) -> None:
        keys = [*_TO_CHARLIE, *[_HALF_DOWN] * 5, *[_HALF_UP] * 5]
        assert _scenario(keys).rows[0] == "Title: Charlie"

    @_NOT_YET
    def test_one_row_down_draws_the_notes_as_the_first_row(self) -> None:
        assert _scenario([*_TO_CHARLIE, _ROW_DOWN]).rows[0] == "Notes:"

    @_NOT_YET
    def test_one_row_down_three_times_draws_the_second_line_of_notes_as_the_first_row(self) -> None:
        assert _scenario([*_TO_CHARLIE, *[_ROW_DOWN] * 3]).rows[0] == "  Charlie note row 02"

    @_NOT_YET
    def test_one_row_up_after_two_down_draws_the_notes_as_the_first_row(self) -> None:
        assert _scenario([*_TO_CHARLIE, _ROW_DOWN, _ROW_DOWN, _ROW_UP]).rows[0] == "Notes:"


class TestTheSelectedFieldStaysInViewWhenTheRowsMove:
    @_NOT_YET
    def test_the_notes_are_selected_when_the_title_has_left_the_rows_shown(self) -> None:
        assert _scenario([*_TO_CHARLIE, _ROW_DOWN]).marked == "Notes:"

    @_NOT_YET
    def test_j_after_the_middle_of_the_notes_draws_the_due_date_in_reverse(self) -> None:
        keys = [*_TO_CHARLIE, _HALF_DOWN, _HALF_DOWN, _HALF_DOWN, "j"]
        assert _scenario(keys).marked == "Due: 2027-03-01"

    def test_k_after_the_middle_of_the_notes_draws_the_title_in_reverse(self) -> None:
        keys = [*_TO_CHARLIE, _HALF_DOWN, _HALF_DOWN, _HALF_DOWN, "k"]
        assert _scenario(keys).marked == "Title: Charlie"

    @_NOT_YET
    def test_h_after_the_middle_of_the_notes_brings_the_notes_back_as_the_first_row(self) -> None:
        keys = [*_TO_CHARLIE, _HALF_DOWN, _HALF_DOWN, _HALF_DOWN, "h"]
        assert _scenario(keys).rows[0] == "Notes:"
