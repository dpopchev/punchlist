"""The demo store: the step of the tour that presses i, and what its notes say."""

import pytest

from punchlist.demo import demo_store
from punchlist.store import StoredList

pytestmark = pytest.mark.model

_I_TITLE = "Press i: edit title"


def _full_task() -> StoredList:
    """The task list Full task of the demo."""
    return next(s for s in demo_store().lists if s.task_list.title == "Full task")


def _titles() -> list[str]:
    """The titles of the steps of Full task, in order."""
    return [t.title for t in _full_task().tasks]


def _i_notes() -> str:
    """The notes of the step that presses i; empty when the demo holds no such step."""
    return next((t.notes for t in _full_task().tasks if t.title == _I_TITLE), "")


class TestTheIStep:
    def test_full_task_holds_a_step_that_presses_i(self) -> None:
        assert _I_TITLE in _titles()

    def test_it_stands_just_after_the_step_that_adds_a_task(self) -> None:
        titles = _titles()
        assert titles[titles.index(_I_TITLE) - 1] == "o and O: add a task"

    def test_it_stands_just_before_the_step_that_says_list_empty(self) -> None:
        titles = _titles()
        assert titles[titles.index(_I_TITLE) + 1] == "Next: list Empty"

    def test_its_notes_say_i_edits_the_title_of_the_selected_task(self) -> None:
        assert "i edits the title of the selected task." in _i_notes()

    def test_its_notes_say_i_edits_the_title_of_the_selected_task_list(self) -> None:
        assert (
            "With the focus on the task lists, i edits the title of the selected task list."
            in _i_notes()
        )

    def test_its_notes_say_the_row_opens_at_the_bottom_under_the_sync(self) -> None:
        assert "i opens a row at the bottom, under the line of the sync" in _i_notes()

    def test_its_notes_say_enter_saves_and_esc_leaves_the_row(self) -> None:
        assert "Enter saves the new title, Esc leaves the row and changes nothing." in _i_notes()
