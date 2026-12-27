"""The demo store: the step of the tour that adds a task with o and O, and what its notes say."""

import pytest

from punchlist.demo import demo_store
from punchlist.store import StoredList

pytestmark = pytest.mark.model

_O_TITLE = "o and O: add a task"


def _full_task() -> StoredList:
    """The task list Full task of the demo."""
    return next(s for s in demo_store().lists if s.task_list.title == "Full task")


def _o_notes() -> str:
    """The notes of the step that names o and O; empty when the demo holds no such step."""
    return next((t.notes for t in _full_task().tasks if t.title == _O_TITLE), "")


class TestTheOStep:
    def test_full_task_holds_a_step_that_names_both_o_keys(self) -> None:
        assert _O_TITLE in [t.title for t in _full_task().tasks]

    def test_its_notes_say_o_opens_a_row_below_the_selected_task(self) -> None:
        assert "o opens a row at the bottom for its title, and the task typed is added below" in (
            _o_notes()
        )

    def test_its_notes_say_the_capital_o_adds_the_task_above(self) -> None:
        assert "O does the same and adds the task above the selected one." in _o_notes()

    def test_it_stands_just_before_the_step_that_says_list_empty(self) -> None:
        titles = [t.title for t in _full_task().tasks]
        assert titles[titles.index("Next: list Empty") - 1] == _O_TITLE
