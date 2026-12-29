"""The demo store: the step of the tour that edits the detail, what its notes say, and no note that
says j or k scrolls the detail."""

import re

import pytest

from punchlist.demo import demo_store
from punchlist.store import StoredList
from punchlist.task import Task

pytestmark = pytest.mark.model

_DETAIL_TITLE = "Press i: edit detail"
# A note that says j or k scrolls, with the detail or a long one among the words between them.
_SCROLLS_WITH_JK = re.compile(r"\bscrolls?\b[^.\n]*\b[jk]\b|\b[jk]\b[^.\n]*\bscrolls?\b")


def _full_task() -> StoredList:
    """The task list Full task of the demo."""
    return next(s for s in demo_store().lists if s.task_list.title == "Full task")


def _titles() -> list[str]:
    """The titles of the steps of Full task, in order."""
    return [t.title for t in _full_task().tasks]


def _detail_notes() -> str:
    """The notes of the step that edits the detail; empty when the demo holds no such step."""
    return next((t.notes for t in _full_task().tasks if t.title == _DETAIL_TITLE), "")


def _all_tasks() -> list[Task]:
    """Every task of the demo, in order."""
    return [task for stored in demo_store().lists for task in stored.tasks]


def _all_notes() -> list[str]:
    """The notes of every task of the demo, in order."""
    return [task.notes for task in _all_tasks()]


class TestTheDetailStep:
    def test_full_task_holds_a_step_that_edits_the_detail(self) -> None:
        assert _DETAIL_TITLE in _titles()

    def test_it_stands_just_after_the_step_that_presses_u(self) -> None:
        titles = _titles()
        assert titles[titles.index(_DETAIL_TITLE) - 1] == "Press u: undo"

    def test_it_stands_just_before_the_step_that_scrolls_the_detail(self) -> None:
        titles = _titles()
        assert titles[titles.index(_DETAIL_TITLE) + 1] == "Ctrl+d/u/e/y: scroll"

    def test_its_notes_say_l_from_the_tasks_moves_onto_the_detail(self) -> None:
        assert "From the tasks, l moves onto the detail;" in _detail_notes()

    def test_its_notes_say_j_and_k_move_between_the_title_notes_and_due_date(self) -> None:
        assert "j and k move between its title, notes and due date." in _detail_notes()

    def test_its_notes_say_i_or_enter_edits_a_field(self) -> None:
        assert "With the focus on a field, i or Enter edits it:" in _detail_notes()

    def test_its_notes_say_the_title_and_the_due_date_are_typed_on_the_bottom_row(self) -> None:
        assert "the title and the due date are typed on the row at the bottom." in _detail_notes()

    def test_its_notes_say_the_notes_open_in_the_editor_the_variable_editor_names(self) -> None:
        assert "The notes open in the editor the variable EDITOR names." in _detail_notes()

    def test_its_notes_say_enter_saves_the_day_and_esc_leaves_the_row(self) -> None:
        assert "Enter saves the day typed, and Esc leaves the row." in _detail_notes()

    def test_its_notes_are_four_lines(self) -> None:
        assert _detail_notes().count("\n") == 3

    def test_its_notes_are_at_most_320_characters(self) -> None:
        assert len(_detail_notes()) <= 320

    def test_the_step_that_presses_enter_says_j_and_k_move_between_the_fields(self) -> None:
        enter = next(t.notes for t in _all_tasks() if t.title == "Press Enter: detail")
        assert (
            "With the focus on the detail, j and k move between its title, notes and due date."
            in enter
        )

    def test_no_note_of_the_demo_says_j_or_k_scrolls_the_detail(self) -> None:
        assert [n for n in _all_notes() if _SCROLLS_WITH_JK.search(n)] == []
