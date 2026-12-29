"""The demo store: the step of the tour that reads a long detail, and what its notes say."""

import pytest

from punchlist.demo import demo_store
from punchlist.store import StoredList

pytestmark = pytest.mark.model

_TITLE = "Ctrl+d/u/e/y: scroll"
_FULL_KEY = "punchlist:demo:full"


def _full_task() -> StoredList:
    """The task list Full task of the demo."""
    return next(s for s in demo_store().lists if s.task_list.title == "Full task")


def _titles() -> list[str]:
    """The titles of the steps of Full task, in order."""
    return [t.title for t in _full_task().tasks]


def _notes() -> str:
    """The notes of the step that names the scroll keys; empty when the demo holds no such step."""
    return next((t.notes for t in _full_task().tasks if t.title == _TITLE), "")


class TestTheScrollStep:
    def test_full_task_holds_the_step_just_after_the_step_that_edits_the_detail(self) -> None:
        assert _titles()[8:11] == ["Press i: edit detail", _TITLE, "> and <: subtask"]

    def test_the_two_steps_after_it_take_the_numbers_eleven_and_twelve(self) -> None:
        assert [(t.id, t.title) for t in _full_task().tasks][10:] == [
            (f"{_FULL_KEY}:11", "> and <: subtask"),
            (f"{_FULL_KEY}:12", "Next: list Empty"),
        ]

    def test_its_notes_say_a_long_detail_shows_a_window_over_its_rows(self) -> None:
        assert "A detail longer than its column shows a window over its rows" in _notes()

    def test_its_notes_say_l_moves_the_focus_onto_the_detail(self) -> None:
        assert "Press l to move the focus onto this detail." in _notes()

    def test_its_notes_say_ctrl_d_scrolls_down_by_half_the_column(self) -> None:
        assert "Ctrl+d scrolls the detail down by half its column." in _notes()

    def test_its_notes_say_ctrl_u_scrolls_up_by_half_the_column(self) -> None:
        assert "Ctrl+u scrolls it up by half its column." in _notes()

    def test_its_notes_say_ctrl_e_scrolls_down_by_one_row(self) -> None:
        assert "Ctrl+e scrolls it down by one row." in _notes()

    def test_its_notes_say_ctrl_y_scrolls_up_by_one_row(self) -> None:
        assert "Ctrl+y scrolls it up by one row." in _notes()

    def test_its_notes_say_each_key_stops_at_the_first_and_the_last_row(self) -> None:
        assert (
            "Each stops at the first row and at the last, where the status is the last row drawn."
            in _notes()
        )

    def test_its_notes_say_the_keys_do_nothing_with_the_focus_on_lists_or_tasks(self) -> None:
        assert (
            "They scroll the detail and nothing else: with the focus on the task lists or on the "
            "tasks they do nothing." in _notes()
        )

    def test_its_notes_say_a_field_moved_to_comes_into_view(self) -> None:
        assert (
            "When j or k moves on to another field, as from the notes to the due date, the first "
            "row of that field comes into view." in _notes()
        )

    def test_its_notes_end_by_asking_for_ctrl_d_and_ctrl_y(self) -> None:
        assert _notes().endswith("\nPress Ctrl+d now, then Ctrl+y.")
