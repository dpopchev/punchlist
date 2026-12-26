"""The change of the title of a task of a store: one task of one task list, nothing else."""

import pytest

from punchlist.store import (
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    store_from_text,
    store_to_text,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ())


# Drawn in the first task list: a, a1, b; h is hidden and no row. The second holds x and y.
_FIRST = (_task("b", "3"), _task("h", "2", hidden=True), _task("a1", "1", "a"), _task("a", "1"))
_STORE = Store(
    (
        pulled_store(Store(), Store((StoredList(TaskList("l1", "One", ""), _FIRST),))).lists[0],
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1"), _task("y", "2"))),
    )
)


def _titles(store: Store, index: int) -> list[str]:
    """The titles of the tasks of the task list at `index`, in the order of the tuple."""
    return [task.title for task in store.lists[index].tasks]


class TestTheTaskRetitled:
    def test_the_task_of_the_row_takes_the_title(self) -> None:
        assert _titles(with_retitled_task(_STORE, 0, 1, "Zed"), 0) == ["b", "h", "Zed", "a"]

    def test_the_other_task_list_is_as_it_was(self) -> None:
        assert with_retitled_task(_STORE, 0, 1, "Zed").lists[1] == _STORE.lists[1]

    def test_the_task_list_in_the_second_place_is_reached(self) -> None:
        assert _titles(with_retitled_task(_STORE, 1, 1, "Zed"), 1) == ["x", "Zed"]

    def test_the_title_of_the_task_list_is_as_it_was(self) -> None:
        assert (
            with_retitled_task(_STORE, 0, 1, "Zed").lists[0].task_list == _STORE.lists[0].task_list
        )

    def test_the_base_is_as_it_was(self) -> None:
        assert with_retitled_task(_STORE, 0, 1, "Zed").lists[0].base == based_tasks(_FIRST)

    def test_the_hidden_task_is_as_it_was(self) -> None:
        assert with_retitled_task(_STORE, 0, 1, "Zed").lists[0].tasks[1] == _FIRST[1]

    def test_it_holds_after_the_text_of_the_store(self) -> None:
        retitled = with_retitled_task(_STORE, 0, 1, "Zed")
        assert store_from_text(store_to_text(retitled)) == retitled


class TestTheStoreAsItWas:
    def test_a_task_list_that_is_not_there_gives_the_same_store(self) -> None:
        assert with_retitled_task(_STORE, 2, 0, "Zed") is _STORE

    def test_a_row_that_is_not_there_gives_the_same_store(self) -> None:
        assert with_retitled_task(_STORE, 0, 3, "Zed") is _STORE

    def test_the_title_the_task_holds_gives_the_same_store(self) -> None:
        assert with_retitled_task(_STORE, 0, 2, "b") is _STORE


class TestTheCountOfTheChanges:
    def test_a_retitled_task_is_one_change(self) -> None:
        assert local_change_count(with_retitled_task(_STORE, 0, 2, "Zed")) == 1

    def test_a_task_retitled_back_is_none(self) -> None:
        store = with_retitled_task(with_retitled_task(_STORE, 0, 2, "Zed"), 0, 2, "b")
        assert local_change_count(store) == 0

    def test_a_task_of_a_task_list_with_no_base_is_none(self) -> None:
        assert local_change_count(with_retitled_task(_STORE, 1, 0, "Zed")) == 0
