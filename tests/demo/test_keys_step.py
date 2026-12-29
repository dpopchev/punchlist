"""The demo store: the step of the tour that names the panel of the keys, and what its notes say."""

import pytest

from punchlist.demo import demo_store
from punchlist.store import Store, StoredList

pytestmark = pytest.mark.model

_STEP_TITLE = "Press ?: the keys"
_SCROLL_TITLE = "Ctrl+d/u/e/y: scroll"
_START_KEY = "punchlist:demo:start"
_BEFORE = [
    (
        "Start here",
        [
            "Press l: go right",
            "Press j: next step",
            "Press k: step back",
            "Press Enter: detail",
            "Press h: go left",
            "Press q: leave",
            "Get your own tasks",
        ],
    ),
    (
        "Arrange",
        [
            "Press h: to lists",
            "Press J: list down",
            "Press K: list up",
            "o, O and dd: a list",
            "J and K: move a task",
            "Order is saved",
        ],
    ),
    (
        "Full task",
        [
            "A task with it all",
            "A subtask",
            "A done task",
            "Press x: mark done",
            "o and O: add a task",
            "Press i: edit title",
            "Press dd: delete",
            "Press u: undo",
            "Press i: edit detail",
            "> and <: subtask",
            "Next: list Empty",
        ],
    ),
    ("Empty", []),
]


def _start() -> StoredList:
    """The first task list of the demo, the one the step stands in."""
    return next(s for s in demo_store().lists if s.task_list.title == "Start here")


def _titles() -> list[str]:
    """The titles of the steps of Start here, in order."""
    return [t.title for t in _start().tasks]


def _notes() -> str:
    """The notes of the step that names the panel of the keys; empty when the demo holds none."""
    return next((t.notes for t in _start().tasks if t.title == _STEP_TITLE), "")


def _kept(store: Store) -> list[tuple[str, list[str]]]:
    """The task lists of the store with the titles of their tasks, the steps of the panel and of
    the scroll keys left out."""
    left_out = (_STEP_TITLE, _SCROLL_TITLE)
    return [
        (s.task_list.title, [t.title for t in s.tasks if t.title not in left_out])
        for s in store.lists
    ]


class TestTheKeysStep:
    def test_start_here_holds_the_step_at_its_sixth_place(self) -> None:
        assert _titles()[5] == _STEP_TITLE

    def test_the_two_steps_after_it_keep_their_text_and_take_the_numbers_seven_and_eight(
        self,
    ) -> None:
        assert [(t.id, t.title) for t in _start().tasks][6:] == [
            (f"{_START_KEY}:7", "Press q: leave"),
            (f"{_START_KEY}:8", "Get your own tasks"),
        ]

    def test_its_notes_say_question_mark_opens_every_key_from_any_column(self) -> None:
        assert "? opens a list of every key of the view, from any column." in _notes()

    def test_its_notes_say_j_and_k_go_through_a_list_longer_than_the_screen(self) -> None:
        assert (
            "It is longer than the screen: j and k go down and up through it one line at a time."
            in _notes()
        )

    def test_its_notes_say_question_mark_esc_and_q_close_it_and_q_does_not_leave(self) -> None:
        assert (
            "? again, Esc or q closes it; q closes the list and does not leave punch." in _notes()
        )

    def test_its_notes_say_the_other_keys_do_nothing_while_it_is_open(self) -> None:
        assert "While it is open, the other keys do nothing. Press ? now." in _notes()

    def test_every_other_task_of_the_demo_is_as_it_was(self) -> None:
        assert _kept(demo_store()) == _BEFORE
