"""The panel of the conflicts that wait: which one is shown, its rows at a width, and the words that
count them."""

from dataclasses import replace

import pytest

from punchlist.conflict import ConflictBlock, ConflictRow
from punchlist.conflict_panel import (
    ConflictPanel,
    conflict_panel_of,
    moved_down_panel,
    moved_up_panel,
    panel_rows,
    panel_title,
    waiting_line,
)
from punchlist.store import Store, StoredList, pulled_store, with_retitled_task
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.view

_ALPHA = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())
_READ = Store((StoredList(TaskList("l1", "Errands", ""), (replace(_ALPHA, title="A"),)),))
_PULLED = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), (_ALPHA,)),)))
_HEAD = "  ~ notes      this machine  "
_BLANK = " " * len(_HEAD)


def _block(name: str, value: str = "one") -> ConflictBlock:
    """An invented conflict of one row."""
    return ConflictBlock(name, "changed", (ConflictRow(_HEAD, value),))


def _value_rows(value: str, room: int) -> list[str]:
    """The rows of a conflict of that value, below its name, with `room` columns for the value."""
    return panel_rows(ConflictPanel((_block("Alpha", value),)), len(_HEAD) + room)[1:]


_TWO = ConflictPanel((_block("Alpha"), _block("Bravo")))


class TestThePanelOfAStore:
    def test_it_holds_the_block_of_each_conflict_the_first_shown(self) -> None:
        here = with_retitled_task(_PULLED, 0, 0, "Alpha here")
        assert conflict_panel_of(here, _READ) == ConflictPanel(
            (
                ConflictBlock(
                    "Alpha (Errands)",
                    "changed on this machine and at Google",
                    (
                        ConflictRow("  ~ title      this machine  ", "Alpha here"),
                        ConflictRow("               Google        ", "A"),
                    ),
                ),
            )
        )

    def test_with_no_conflict_there_is_none(self) -> None:
        assert conflict_panel_of(_PULLED, _READ) is None

    def test_with_no_reading_there_is_none(self) -> None:
        assert conflict_panel_of(_PULLED, None) is None


class TestTheConflictShown:
    def test_one_down_is_the_next(self) -> None:
        assert moved_down_panel(_TWO) == replace(_TWO, selected=1)

    def test_one_down_from_the_last_stays(self) -> None:
        last = replace(_TWO, selected=1)
        assert moved_down_panel(last) == last

    def test_one_up_is_the_one_before(self) -> None:
        assert moved_up_panel(replace(_TWO, selected=1)) == _TWO

    def test_one_up_from_the_first_stays(self) -> None:
        assert moved_up_panel(_TWO) == _TWO

    def test_the_title_says_which_one_of_how_many(self) -> None:
        assert panel_title(replace(_TWO, selected=1)) == "Conflict 2 of 2"


class TestTheRowsAtAWidth:
    def test_the_name_and_the_way_stand_above_the_rows_of_the_one_shown(self) -> None:
        assert panel_rows(replace(_TWO, selected=1), 76) == ["Bravo: changed", f"{_HEAD}one"]

    def test_a_long_value_is_wrapped_under_itself(self) -> None:
        assert _value_rows("one two three", 7) == [f"{_HEAD}one two", f"{_BLANK}three"]

    def test_a_long_word_is_broken_and_none_of_it_is_cut(self) -> None:
        assert _value_rows("x" * 12, 10) == [f"{_HEAD}{'x' * 10}", f"{_BLANK}xx"]

    def test_a_long_word_after_spaces_is_broken_where_the_row_ends(self) -> None:
        assert _value_rows("  " + "x" * 6, 5) == [f"{_HEAD}  xxx", f"{_BLANK}xxx"]

    def test_a_long_value_of_wide_characters_is_wrapped_by_the_cells_they_take(self) -> None:
        wide = "\u8a9e"
        assert _value_rows(wide * 5, 5) == [
            f"{_HEAD}{wide * 2}",
            f"{_BLANK}{wide * 2}",
            f"{_BLANK}{wide}",
        ]

    def test_a_wide_character_in_a_room_of_one_cell_has_a_row_of_its_own(self) -> None:
        wide = "\u8a9e"
        assert _value_rows(wide * 2, 1) == [f"{_HEAD}{wide}", f"{_BLANK}{wide}"]

    def test_a_combining_mark_stays_with_its_letter(self) -> None:
        letter = "e\u0301"
        assert _value_rows(letter * 3, 2) == [f"{_HEAD}{letter * 2}", f"{_BLANK}{letter}"]

    def test_a_long_name_is_wrapped(self) -> None:
        assert panel_rows(ConflictPanel((_block("Alpha Bravo"),)), 12)[:2] == [
            "Alpha Bravo:",
            "changed",
        ]

    def test_before_the_first_layout_a_value_is_one_row(self) -> None:
        assert panel_rows(_TWO, 0) == ["Alpha: changed", f"{_HEAD}one"]


class TestTheWordsThatCountThem:
    def test_none_waiting_says_nothing(self) -> None:
        assert waiting_line(0) == ""

    def test_one_is_in_the_singular(self) -> None:
        assert waiting_line(1) == "1 conflict with Google waits: c shows it."

    def test_more_are_in_the_plural(self) -> None:
        assert waiting_line(3) == "3 conflicts with Google wait: c shows them."
