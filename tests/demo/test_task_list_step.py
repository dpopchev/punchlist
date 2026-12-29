"""The demo store: the step of the tour that adds and deletes task lists, and what its notes say."""

import pytest

from punchlist.demo import demo_store
from punchlist.store import Store, StoredList

pytestmark = pytest.mark.model

_LIST_TITLE = "o, O and dd: a list"
_KEYS_TITLE = "Press ?: the keys"
_SCROLL_TITLE = "Ctrl+d/u/e/y: scroll"
_ARRANGE_KEY = "punchlist:demo:arrange"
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


def _arrange() -> StoredList:
    """The task list Arrange of the demo."""
    return next(s for s in demo_store().lists if s.task_list.title == "Arrange")


def _titles() -> list[str]:
    """The titles of the steps of Arrange, in order."""
    return [t.title for t in _arrange().tasks]


def _list_notes() -> str:
    """The notes of the step that adds and deletes task lists; empty when the demo holds none."""
    return next((t.notes for t in _arrange().tasks if t.title == _LIST_TITLE), "")


def _kept(store: Store) -> list[tuple[str, list[str]]]:
    """The task lists of the store with the titles of their tasks, the steps of the list, of the
    panel of the keys and of the scroll keys left out."""
    left_out = (_LIST_TITLE, _KEYS_TITLE, _SCROLL_TITLE)
    return [
        (s.task_list.title, [t.title for t in s.tasks if t.title not in left_out])
        for s in store.lists
    ]


class TestTheListStep:
    def test_arrange_holds_the_step_at_its_fourth_place(self) -> None:
        assert _titles()[3] == _LIST_TITLE

    def test_the_two_steps_after_it_keep_their_text_and_take_the_numbers_five_and_six(self) -> None:
        assert [(t.id, t.title) for t in _arrange().tasks][4:] == [
            (f"{_ARRANGE_KEY}:5", "J and K: move a task"),
            (f"{_ARRANGE_KEY}:6", "Order is saved"),
        ]

    def test_its_notes_say_o_adds_below_the_selected_list_and_capital_o_above_it(self) -> None:
        assert "Press h first: o adds a task list below the selected one, O above it." in (
            _list_notes()
        )

    def test_its_notes_say_the_title_is_typed_on_the_bottom_row(self) -> None:
        assert "Its title is typed on the bottom row: Enter saves it, Esc cancels." in (
            _list_notes()
        )

    def test_its_notes_say_dd_asks_first_about_a_task_list_with_tasks(self) -> None:
        assert (
            "dd deletes the selected task list. One with tasks asks first: "
            "y deletes it, any other key keeps it." in _list_notes()
        )

    def test_its_notes_say_a_new_list_goes_at_once_and_u_brings_it_back(self) -> None:
        assert (
            "Try it: o, a title, Enter, then dd: it goes at once, and u brings it back."
            in _list_notes()
        )

    def test_every_other_task_of_the_demo_is_as_it_was(self) -> None:
        assert _kept(demo_store()) == _BEFORE
