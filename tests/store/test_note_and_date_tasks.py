"""The change of the notes and of the due date of a task of a store: one task, nothing else."""

import pytest

from punchlist.store import (
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    store_from_text,
    store_to_text,
    with_dated_task,
    with_noted_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model

_DUE = "2027-01-15T00:00:00.000Z"
_OTHER = "2027-02-01T00:00:00.000Z"


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id, with notes and a due date."""
    return Task(id, id, "n", TaskStatus.NEEDS_ACTION, _DUE, None, "", parent, position, hidden, ())


# Drawn in the first task list: a, a1, b; h is hidden and no row. The second holds x and y.
_FIRST = (_task("b", "3"), _task("h", "2", hidden=True), _task("a1", "1", "a"), _task("a", "1"))
_STORE = Store(
    (
        pulled_store(Store(), Store((StoredList(TaskList("l1", "One", ""), _FIRST),))).lists[0],
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1"), _task("y", "2"))),
    )
)


def _notes(store: Store, index: int) -> list[str]:
    """The notes of the tasks of the task list at `index`, in the order of the tuple."""
    return [task.notes for task in store.lists[index].tasks]


def _dues(store: Store, index: int) -> list[str | None]:
    """The due dates of the tasks of the task list at `index`, in the order of the tuple."""
    return [task.due for task in store.lists[index].tasks]


class TestTheNotesOfAStoredTask:
    def test_the_task_of_the_row_takes_the_notes(self) -> None:
        assert _notes(with_noted_task(_STORE, 0, 1, "Zed"), 0) == ["n", "n", "Zed", "n"]

    def test_the_task_list_in_the_second_place_is_reached(self) -> None:
        assert _notes(with_noted_task(_STORE, 1, 1, "Zed"), 1) == ["n", "Zed"]

    def test_the_other_task_list_is_as_it_was(self) -> None:
        assert with_noted_task(_STORE, 0, 1, "Zed").lists[1] == _STORE.lists[1]

    def test_the_base_is_kept(self) -> None:
        assert with_noted_task(_STORE, 0, 1, "Zed").lists[0].base == _STORE.lists[0].base

    def test_it_counts_one_change(self) -> None:
        assert local_change_count(with_noted_task(_STORE, 0, 1, "Zed")) == 1

    def test_it_holds_after_the_text_of_the_store(self) -> None:
        noted = with_noted_task(_STORE, 0, 1, "Zed")
        assert _notes(store_from_text(store_to_text(noted)), 0) == ["n", "n", "Zed", "n"]

    def test_the_notes_it_holds_give_the_very_store(self) -> None:
        assert with_noted_task(_STORE, 0, 0, "n") is _STORE

    @pytest.mark.parametrize(("list_index", "row"), [(2, 0), (-1, 0), (0, 3)])
    def test_a_place_not_there_gives_the_very_store(self, list_index: int, row: int) -> None:
        assert with_noted_task(_STORE, list_index, row, "Zed") is _STORE


class TestTheDueDateOfAStoredTask:
    def test_the_task_of_the_row_takes_the_due_date(self) -> None:
        assert _dues(with_dated_task(_STORE, 0, 2, _OTHER), 0) == [_OTHER, _DUE, _DUE, _DUE]

    def test_none_takes_it_away(self) -> None:
        assert _dues(with_dated_task(_STORE, 1, 0, None), 1) == [None, _DUE]

    def test_the_base_is_kept(self) -> None:
        assert with_dated_task(_STORE, 0, 2, None).lists[0].base == _STORE.lists[0].base

    def test_it_counts_one_change(self) -> None:
        assert local_change_count(with_dated_task(_STORE, 0, 2, _OTHER)) == 1

    def test_taken_away_it_holds_after_the_text_of_the_store(self) -> None:
        dated = with_dated_task(_STORE, 0, 2, None)
        assert _dues(store_from_text(store_to_text(dated)), 0) == [None, _DUE, _DUE, _DUE]

    def test_the_due_date_it_holds_gives_the_very_store(self) -> None:
        assert with_dated_task(_STORE, 0, 0, _DUE) is _STORE

    @pytest.mark.parametrize(("list_index", "row"), [(2, 0), (-1, 0), (0, 3)])
    def test_a_place_not_there_gives_the_very_store(self, list_index: int, row: int) -> None:
        assert with_dated_task(_STORE, list_index, row, None) is _STORE
