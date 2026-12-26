"""The removal of a task of a store: one task of one task list with its subtasks, the base kept."""

import pytest

from punchlist.store import (
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    store_from_text,
    store_to_text,
    with_removed_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ())


# Drawn in the first task list: a, a1, b; h is hidden and no row, ah a hidden subtask of a. The
# second holds x and y, and has no base.
_FIRST = (
    _task("b", "3"),
    _task("h", "2", hidden=True),
    _task("a1", "1", "a"),
    _task("ah", "2", "a", hidden=True),
    _task("a", "1"),
)
_STORE = Store(
    (
        pulled_store(Store(), Store((StoredList(TaskList("l1", "One", ""), _FIRST),))).lists[0],
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1"), _task("y", "2"))),
    )
)


def _ids(store: Store, index: int) -> list[str]:
    """The ids of the tasks of the task list at `index`, in the order of the tuple."""
    return [task.id for task in store.lists[index].tasks]


class TestTheTaskRemoved:
    def test_the_task_of_the_row_goes_with_every_task_below_it(self) -> None:
        assert _ids(with_removed_task(_STORE, 0, 0), 0) == ["b", "h"]

    def test_a_subtask_goes_alone(self) -> None:
        assert _ids(with_removed_task(_STORE, 0, 1), 0) == ["b", "h", "ah", "a"]

    def test_the_other_task_list_is_as_it_was(self) -> None:
        assert with_removed_task(_STORE, 0, 0).lists[1] == _STORE.lists[1]

    def test_the_task_list_removed_from_holds_its_base_whole(self) -> None:
        assert with_removed_task(_STORE, 0, 0).lists[0].base == _STORE.lists[0].base

    def test_the_task_list_removed_from_holds_its_task_list_as_it_was(self) -> None:
        assert with_removed_task(_STORE, 0, 0).lists[0].task_list == _STORE.lists[0].task_list

    def test_the_second_task_list_has_a_row_of_its_own(self) -> None:
        assert _ids(with_removed_task(_STORE, 1, 1), 1) == ["x"]

    def test_the_task_lists_keep_their_places(self) -> None:
        removed = with_removed_task(_STORE, 1, 0)
        assert [stored.task_list.id for stored in removed.lists] == ["l1", "l2"]


class TestNothingToRemove:
    def test_a_row_past_the_last_gives_the_very_same_store(self) -> None:
        assert with_removed_task(_STORE, 0, 3) is _STORE

    def test_a_negative_row_gives_the_very_same_store(self) -> None:
        assert with_removed_task(_STORE, 0, -1) is _STORE

    def test_a_task_list_past_the_last_gives_the_very_same_store(self) -> None:
        assert with_removed_task(_STORE, 2, 0) is _STORE

    def test_a_negative_task_list_gives_the_very_same_store(self) -> None:
        assert with_removed_task(_STORE, -1, 0) is _STORE

    def test_a_task_list_with_no_task_gives_the_very_same_store(self) -> None:
        empty = Store((StoredList(TaskList("l1", "One", ""), ()),))
        assert with_removed_task(empty, 0, 0) is empty


class TestTheChangesRemovalLeaves:
    def test_a_task_with_its_subtasks_is_one_change_each(self) -> None:
        assert local_change_count(with_removed_task(_STORE, 0, 0)) == 3

    def test_a_subtask_is_one_change(self) -> None:
        assert local_change_count(with_removed_task(_STORE, 0, 1)) == 1

    def test_a_task_list_with_no_base_counts_none(self) -> None:
        assert local_change_count(with_removed_task(_STORE, 1, 0)) == 0

    def test_two_removals_are_the_sum(self) -> None:
        removed = with_removed_task(with_removed_task(_STORE, 0, 0), 0, 0)
        assert local_change_count(removed) == 4

    def test_the_pull_that_goes_on_leaves_none(self) -> None:
        removed = with_removed_task(_STORE, 0, 0)
        assert local_change_count(pulled_store(removed, _STORE)) == 0


class TestTheStoreRemovedFromIsWrittenAsBefore:
    def test_the_text_reads_back_to_the_store(self) -> None:
        removed = with_removed_task(_STORE, 0, 0)
        assert store_from_text(store_to_text(removed)) == removed

    def test_the_count_holds_after_the_text_is_read(self) -> None:
        removed = with_removed_task(_STORE, 0, 0)
        assert local_change_count(store_from_text(store_to_text(removed))) == 3
