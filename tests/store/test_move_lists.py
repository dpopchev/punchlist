"""The moves of the task lists of a store: one place down or up, the order of the tuple."""

import pytest

from punchlist.store import (
    Store,
    StoredList,
    moved_down_store,
    moved_up_store,
    store_from_text,
    store_to_text,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str) -> Task:
    """An invented task."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())


def _store(*ids: str) -> Store:
    """A store of one task list per id, each with one task named after it."""
    return Store(tuple(StoredList(TaskList(i, i, ""), (_task(f"t-{i}"),)) for i in ids))


def _ids(store: Store) -> list[str]:
    """The ids of the task lists of the store, in its order."""
    return [stored.task_list.id for stored in store.lists]


def test_down_from_the_first_place_swaps_it_with_the_second() -> None:
    assert _ids(moved_down_store(_store("a", "b", "c"), 0)) == ["b", "a", "c"]


def test_down_from_the_middle_swaps_it_with_the_last() -> None:
    assert _ids(moved_down_store(_store("a", "b", "c"), 1)) == ["a", "c", "b"]


def test_down_from_the_last_place_leaves_the_store_as_it_is() -> None:
    assert moved_down_store(_store("a", "b", "c"), 2) == _store("a", "b", "c")


def test_down_from_a_place_past_the_last_leaves_the_store_as_it_is() -> None:
    assert moved_down_store(_store("a", "b", "c"), 3) == _store("a", "b", "c")


def test_down_from_a_negative_place_leaves_the_store_as_it_is() -> None:
    assert moved_down_store(_store("a", "b", "c"), -1) == _store("a", "b", "c")


def test_down_on_a_store_with_no_task_list_leaves_it_as_it_is() -> None:
    assert moved_down_store(Store(), 0) == Store()


def test_the_task_list_goes_down_with_its_tasks() -> None:
    assert moved_down_store(_store("a", "b"), 0).lists[1] == _store("a").lists[0]


def test_up_from_the_last_place_swaps_it_with_the_middle() -> None:
    assert _ids(moved_up_store(_store("a", "b", "c"), 2)) == ["a", "c", "b"]


def test_up_from_the_middle_swaps_it_with_the_first() -> None:
    assert _ids(moved_up_store(_store("a", "b", "c"), 1)) == ["b", "a", "c"]


def test_up_from_the_first_place_leaves_the_store_as_it_is() -> None:
    assert moved_up_store(_store("a", "b", "c"), 0) == _store("a", "b", "c")


def test_up_from_a_place_past_the_last_leaves_the_store_as_it_is() -> None:
    assert moved_up_store(_store("a", "b", "c"), 3) == _store("a", "b", "c")


def test_up_from_a_negative_place_leaves_the_store_as_it_is() -> None:
    assert moved_up_store(_store("a", "b", "c"), -1) == _store("a", "b", "c")


def test_up_on_a_store_with_no_task_list_leaves_it_as_it_is() -> None:
    assert moved_up_store(Store(), 0) == Store()


def test_the_task_list_goes_up_with_its_tasks() -> None:
    assert moved_up_store(_store("a", "b"), 1).lists[0] == _store("b").lists[0]


def test_the_moved_order_is_the_order_of_the_text_of_the_store() -> None:
    moved = moved_down_store(_store("a", "b", "c"), 0)
    assert _ids(store_from_text(store_to_text(moved))) == ["b", "a", "c"]
