"""The demo store: the step that leads to the task list Empty says what l and o do there."""

import pytest

from punchlist.demo import demo_store

pytestmark = pytest.mark.model

_NEXT_TITLE = "Next: list Empty"


def _next_notes() -> str:
    """The notes of the step that leads to the task list Empty; empty when the demo holds none."""
    return next(
        (
            task.notes
            for stored in demo_store().lists
            for task in stored.tasks
            if task.title == _NEXT_TITLE
        ),
        "",
    )


def _all_notes() -> list[str]:
    """The notes of every task of the demo, in order."""
    return [task.notes for stored in demo_store().lists for task in stored.tasks]


class TestTheEmptyNotes:
    def test_the_step_that_leads_to_empty_says_l_steps_into_its_empty_tasks(self) -> None:
        assert "Press l there: it steps into the empty tasks" in _next_notes()

    def test_the_step_that_leads_to_empty_says_o_adds_its_first_task(self) -> None:
        assert "and o adds its first task." in _next_notes()

    def test_no_note_of_the_demo_says_that_l_does_nothing(self) -> None:
        assert [n for n in _all_notes() if "l does nothing" in n] == []
