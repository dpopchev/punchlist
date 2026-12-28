"""The demo store: the step of the tour that presses dd, and what its notes say."""

import pytest

from punchlist.demo import demo_store
from punchlist.store import StoredList

pytestmark = pytest.mark.model

_DD_TITLE = "Press dd: delete"


def _full_task() -> StoredList:
    """The task list Full task of the demo."""
    return next(s for s in demo_store().lists if s.task_list.title == "Full task")


def _titles() -> list[str]:
    """The titles of the steps of Full task, in order."""
    return [t.title for t in _full_task().tasks]


def _dd_notes() -> str:
    """The notes of the step that presses dd; empty when the demo holds no such step."""
    return next((t.notes for t in _full_task().tasks if t.title == _DD_TITLE), "")


class TestTheDdStep:
    def test_full_task_holds_a_step_that_presses_dd(self) -> None:
        assert _DD_TITLE in _titles()

    def test_it_stands_just_after_the_step_that_presses_i(self) -> None:
        titles = _titles()
        assert titles[titles.index(_DD_TITLE) - 1] == "Press i: edit title"

    def test_it_stands_just_before_the_step_that_says_list_empty(self) -> None:
        titles = _titles()
        assert titles[titles.index(_DD_TITLE) + 1] == "Next: list Empty"

    def test_its_notes_say_dd_deletes_the_selected_task_with_its_subtasks(self) -> None:
        assert "dd deletes the selected task with its subtasks." in _dd_notes()

    def test_its_notes_say_the_task_that_takes_its_row_is_selected(self) -> None:
        assert "The task that takes its row is selected, or the one above it" in _dd_notes()

    def test_its_notes_say_the_first_d_shows_nothing_and_another_key_ends_it(self) -> None:
        assert "The first d shows nothing and arms the deletion; any other key ends it" in (
            _dd_notes()
        )

    def test_its_notes_say_u_brings_the_deleted_step_back(self) -> None:
        assert "it is deleted, and u brings it back." in _dd_notes()
