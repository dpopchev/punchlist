"""The demo store: the step of the tour that nests a task with > and <, and what its notes say."""

import pytest

from punchlist.demo import demo_store
from punchlist.store import StoredList

pytestmark = pytest.mark.model

_NEST_TITLE = "> and <: subtask"


def _full_task() -> StoredList:
    """The task list Full task of the demo."""
    return next(s for s in demo_store().lists if s.task_list.title == "Full task")


def _titles() -> list[str]:
    """The titles of the steps of Full task, in order."""
    return [t.title for t in _full_task().tasks]


def _nest_notes() -> str:
    """The notes of the step that nests a task; empty when the demo holds no such step."""
    return next((t.notes for t in _full_task().tasks if t.title == _NEST_TITLE), "")


class TestTheNestStep:
    def test_full_task_holds_a_step_that_nests_a_task(self) -> None:
        assert _NEST_TITLE in _titles()

    def test_it_stands_just_after_the_step_that_scrolls_the_detail(self) -> None:
        titles = _titles()
        assert titles[titles.index(_NEST_TITLE) - 1] == "Ctrl+d/u/e/y: scroll"

    def test_it_stands_just_before_the_step_that_leads_to_empty(self) -> None:
        titles = _titles()
        assert titles[titles.index(_NEST_TITLE) + 1] == "Next: list Empty"

    def test_its_notes_say_the_angle_right_key_makes_the_selected_task_the_last_subtask(
        self,
    ) -> None:
        notes = _nest_notes()
        assert "> makes the selected task the last subtask of the top-level task above." in notes

    def test_its_notes_say_the_angle_right_key_does_nothing_on_the_first_task_and_more(
        self,
    ) -> None:
        notes = _nest_notes()
        assert "> does nothing on the first task, a task with subtasks or a subtask." in notes

    def test_its_notes_say_the_angle_left_key_makes_a_subtask_top_level_again(self) -> None:
        assert "< makes a subtask top-level again, below its former parent;" in _nest_notes()

    def test_its_notes_say_the_angle_left_key_does_nothing_on_a_top_level_task(self) -> None:
        assert "on a top-level task it does nothing." in _nest_notes()

    def test_its_notes_say_both_keys_do_nothing_with_the_focus_elsewhere(self) -> None:
        assert "With the focus on a task list or the detail, both keys do nothing." in _nest_notes()

    def test_its_notes_are_four_lines(self) -> None:
        assert _nest_notes().count("\n") == 3

    def test_its_notes_are_at_most_320_characters(self) -> None:
        assert len(_nest_notes()) <= 320
