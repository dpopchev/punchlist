"""The moves of a task of a store: one place down or up among its siblings, in one task list."""

import pytest

from punchlist.outline import outline_tasks
from punchlist.store import (
    Store,
    StoredList,
    store_from_text,
    store_to_text,
    with_moved_down_task,
    with_moved_up_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


# Drawn in the first task list: a, a1, a2, b, c; the second holds x and y.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "One", ""),
            (
                _task("a", "1"),
                _task("a1", "1", "a"),
                _task("a2", "2", "a"),
                _task("b", "2"),
                _task("c", "3"),
            ),
        ),
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1"), _task("y", "2"))),
    )
)


def _drawn(store: Store, list_index: int) -> list[str]:
    """The ids of the tasks of one task list in the order of the rows of the outline."""
    return [task.id for task in outline_tasks(store.lists[list_index].tasks)]


class TestADownMove:
    def test_the_task_goes_below_its_next_sibling_with_its_subtasks(self) -> None:
        assert _drawn(with_moved_down_task(_STORE, 0, 0), 0) == ["b", "a", "a1", "a2", "c"]

    def test_a_subtask_goes_below_the_next_subtask(self) -> None:
        assert _drawn(with_moved_down_task(_STORE, 0, 1), 0) == ["a", "a2", "a1", "b", "c"]

    def test_the_task_list_at_the_index_alone_is_moved(self) -> None:
        assert with_moved_down_task(_STORE, 1, 0).lists[0] == _STORE.lists[0]

    def test_the_other_task_list_is_moved_when_it_is_the_one_given(self) -> None:
        assert _drawn(with_moved_down_task(_STORE, 1, 0), 1) == ["y", "x"]

    def test_the_task_lists_keep_their_places_and_their_titles(self) -> None:
        moved = with_moved_down_task(_STORE, 0, 0)
        assert [stored.task_list for stored in moved.lists] == [s.task_list for s in _STORE.lists]


class TestAnUpMove:
    def test_the_task_goes_above_its_previous_sibling_with_its_subtasks(self) -> None:
        assert _drawn(with_moved_up_task(_STORE, 0, 3), 0) == ["b", "a", "a1", "a2", "c"]

    def test_a_subtask_goes_above_the_previous_subtask(self) -> None:
        assert _drawn(with_moved_up_task(_STORE, 0, 2), 0) == ["a", "a2", "a1", "b", "c"]

    def test_the_other_task_list_is_left_as_it_was(self) -> None:
        assert with_moved_up_task(_STORE, 0, 3).lists[1] == _STORE.lists[1]


class TestTheOrderHoldsInTheTextOfTheStore:
    def test_the_text_of_a_moved_store_is_read_back_in_the_moved_order(self) -> None:
        moved = store_from_text(store_to_text(with_moved_down_task(_STORE, 0, 0)))
        assert _drawn(moved, 0) == ["b", "a", "a1", "a2", "c"]

    def test_the_text_of_a_moved_store_holds_every_task_once(self) -> None:
        moved = store_from_text(store_to_text(with_moved_down_task(_STORE, 0, 0)))
        assert sorted(task.id for task in moved.lists[0].tasks) == ["a", "a1", "a2", "b", "c"]


class TestNothingToMove:
    def test_the_last_sibling_has_no_place_down(self) -> None:
        assert with_moved_down_task(_STORE, 0, 4) == _STORE

    def test_the_first_sibling_has_no_place_up(self) -> None:
        assert with_moved_up_task(_STORE, 0, 0) == _STORE

    def test_a_task_list_past_the_last_gives_the_store_as_it_was(self) -> None:
        assert with_moved_down_task(_STORE, 2, 0) == _STORE

    def test_a_negative_task_list_gives_the_store_as_it_was(self) -> None:
        assert with_moved_up_task(_STORE, -1, 3) == _STORE

    def test_a_row_past_the_last_gives_the_store_as_it_was(self) -> None:
        assert with_moved_down_task(_STORE, 1, 2) == _STORE

    def test_a_store_of_no_task_list_gives_the_empty_store(self) -> None:
        assert with_moved_down_task(Store(), 0, 0) == Store()
