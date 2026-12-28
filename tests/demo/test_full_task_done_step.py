"""The demo store: what the done task of Full task and the step before Empty say they lead to."""

import pytest

from punchlist.demo import demo_store

pytestmark = pytest.mark.model

_DONE_TITLE = "A done task"
_NEXT_TITLE = "Next: list Empty"


def _notes(title: str) -> str:
    """The notes of the step of the demo with the title; empty when the demo holds none."""
    return next(
        (
            task.notes
            for stored in demo_store().lists
            for task in stored.tasks
            if task.title == title
        ),
        "",
    )


class TestTheDoneTaskStep:
    def test_its_notes_say_it_stands_below_the_open_ones(self) -> None:
        assert "A done task stands below the open ones." in _notes(_DONE_TITLE)

    def test_its_notes_say_h_then_j_until_empty_is_selected(self) -> None:
        assert "Press h, then j until Empty is selected." in _notes(_DONE_TITLE)

    def test_its_notes_do_not_lead_to_a_next_task(self) -> None:
        assert "to go on to the next task" not in _notes(_DONE_TITLE)


class TestTheStepThatLeadsToEmpty:
    def test_its_notes_say_j_goes_on_to_the_done_task_below(self) -> None:
        assert "Press j to go on to the done task below." in _notes(_NEXT_TITLE)

    def test_its_notes_no_longer_say_h_then_j(self) -> None:
        assert "Press h, then j" not in _notes(_NEXT_TITLE)
