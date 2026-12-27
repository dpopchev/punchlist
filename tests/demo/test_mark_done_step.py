"""The demo store: the step of the tour that marks a task done with x, and what its notes say."""

import pytest

from punchlist.demo import demo_store
from punchlist.store import StoredList

pytestmark = pytest.mark.model

_X_TITLE = "Press x: mark done"


def _full_task() -> StoredList:
    """The task list Full task of the demo."""
    return next(s for s in demo_store().lists if s.task_list.title == "Full task")


def _x_notes() -> str:
    """The notes of the step that names x; empty when the demo holds no such step."""
    return next((t.notes for t in _full_task().tasks if t.title == _X_TITLE), "")


class TestTheXStep:
    def test_full_task_holds_a_step_that_names_x(self) -> None:
        assert _X_TITLE in [t.title for t in _full_task().tasks]

    def test_its_notes_say_x_marks_the_selected_task_done_or_open_again(self) -> None:
        assert "With the focus on the tasks, x marks the selected task done, or open again." in (
            _x_notes()
        )

    def test_its_notes_say_the_selection_stays_on_its_row(self) -> None:
        assert "the selection stays on its row" in _x_notes()
