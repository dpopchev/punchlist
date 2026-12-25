"""The demo store: no note says that J and K work with the focus on the task lists alone."""

import pytest

from punchlist.demo import demo_store
from punchlist.store import Store

pytestmark = pytest.mark.model


def _notes(store: Store) -> list[str]:
    """The notes of every task of the store, in order."""
    return [task.notes for stored in store.lists for task in stored.tasks]


def _saved_order_notes() -> str:
    """The notes of the step that says the order is saved; empty when the demo holds none."""
    return next(
        (
            task.notes
            for stored in demo_store().lists
            for task in stored.tasks
            if task.title == "Order is saved"
        ),
        "",
    )


class TestTheAloneNotes:
    def test_no_note_says_j_and_k_work_with_the_focus_on_the_task_lists(self) -> None:
        said = [n for n in _notes(demo_store()) if "J and K work with the focus" in n]
        assert said == []

    def test_the_note_of_the_saved_order_names_the_tasks_too(self) -> None:
        assert (
            "Press q and run punch again: the task lists and the tasks stand where you left them."
            in _saved_order_notes()
        )
