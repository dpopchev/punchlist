"""The demo store: the step of the tour that moves a task with J and K."""

import pytest

from punchlist.demo import demo_store
from punchlist.store import StoredList

pytestmark = pytest.mark.model

_MOVE_TITLE = "J and K: move a task"


def _arrange() -> StoredList:
    """The task list Arrange of the demo."""
    return next(s for s in demo_store().lists if s.task_list.title == "Arrange")


def _move_notes() -> str:
    """The notes of the step that moves a task; empty when the demo holds no such step."""
    return next((t.notes for t in _arrange().tasks if t.title == _MOVE_TITLE), "")


class TestTheMoveStep:
    def test_arrange_holds_a_step_that_names_j_and_k_for_a_task(self) -> None:
        titles = [t.title for t in _arrange().tasks]
        assert _MOVE_TITLE in titles

    def test_its_notes_tell_the_reader_to_press_l_first(self) -> None:
        assert _move_notes().startswith(
            "Press l first, to put the focus on the tasks: J and K move the selected task.\n"
        )

    def test_its_notes_say_the_task_moves_among_the_tasks_under_its_parent(self) -> None:
        assert (
            "J moves it one place down and K one place up, among the tasks under its parent."
            in _move_notes()
        )

    def test_its_notes_say_the_order_is_saved_at_once(self) -> None:
        assert "The order is saved at once." in _move_notes()

    def test_it_stands_just_before_the_step_that_says_the_order_is_saved(self) -> None:
        titles = [t.title for t in _arrange().tasks]
        assert titles[titles.index("Order is saved") - 1] == _MOVE_TITLE
