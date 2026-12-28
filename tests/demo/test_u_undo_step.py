"""The demo store: the step of the tour that presses u, what its notes say, and no note that says a
deleted task cannot be brought back."""

import re

import pytest

from punchlist.demo import demo_store
from punchlist.store import StoredList

pytestmark = pytest.mark.model

_U_TITLE = "Press u: undo"
# A note that says a deleted task cannot be brought back, or is gone for good.
_CANNOT_COME_BACK = re.compile(r"\bfor good\b|\b(cannot|can't|can not|never)\b[^.\n]*\bback\b")


def _full_task() -> StoredList:
    """The task list Full task of the demo."""
    return next(s for s in demo_store().lists if s.task_list.title == "Full task")


def _titles() -> list[str]:
    """The titles of the steps of Full task, in order."""
    return [t.title for t in _full_task().tasks]


def _u_notes() -> str:
    """The notes of the step that presses u; empty when the demo holds no such step."""
    return next((t.notes for t in _full_task().tasks if t.title == _U_TITLE), "")


def _all_notes() -> list[str]:
    """The notes of every task of the demo, in order."""
    return [task.notes for stored in demo_store().lists for task in stored.tasks]


class TestTheUStep:
    def test_full_task_holds_a_step_that_presses_u(self) -> None:
        assert _U_TITLE in _titles()

    def test_it_stands_just_after_the_step_that_presses_dd(self) -> None:
        titles = _titles()
        assert titles[titles.index(_U_TITLE) - 1] == "Press dd: delete"

    def test_it_stands_just_before_the_step_that_edits_the_detail(self) -> None:
        titles = _titles()
        assert titles[titles.index(_U_TITLE) + 1] == "Press i: edit detail"

    def test_its_notes_say_u_takes_back_the_last_change_made_in_the_view(self) -> None:
        assert "u takes back the last change made in the view" in _u_notes()

    def test_its_notes_say_each_press_takes_back_one_change(self) -> None:
        assert "Each press takes back one change" in _u_notes()

    def test_its_notes_say_nothing_is_kept_after_q(self) -> None:
        assert "Nothing is kept after q" in _u_notes()

    def test_its_notes_say_u_takes_back_nothing_after_a_new_run(self) -> None:
        assert "after you leave and run punch again, u takes back nothing." in _u_notes()

    def test_its_notes_offer_x_on_this_step_then_u(self) -> None:
        assert "Press x on this step, then u: the step is open again." in _u_notes()

    def test_no_note_of_the_demo_says_a_deleted_task_cannot_be_brought_back(self) -> None:
        assert [n for n in _all_notes() if _CANNOT_COME_BACK.search(n)] == []
