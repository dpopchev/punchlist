"""The change of status of a task of a store: one task, in one task list, nothing else changes."""

import pytest

from punchlist.store import Store, StoredList, store_from_text, store_to_text, with_toggled_task
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model

_DONE_AT = "2026-01-02T10:00:00.000Z"


def _task(
    id: str,
    position: str,
    parent: str | None = None,
    *,
    done: bool = False,
    hidden: bool = False,
) -> Task:
    """An invented task whose title is its id; a completed one holds a completed time."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = _DONE_AT if done else None
    return Task(id, id, "", status, None, completed, "", parent, position, hidden, ())


# Drawn in the first task list: a, a1, b, c; h is hidden and no row. The second holds x and y.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "One", ""),
            (
                _task("c", "4", done=True),
                _task("h", "2", hidden=True),
                _task("a1", "1", "a"),
                _task("b", "3"),
                _task("a", "1"),
            ),
        ),
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1"), _task("y", "2"))),
    )
)


def _status(store: Store, list_index: int, id: str) -> TaskStatus | None:
    """The status of the task with that id in one task list, None when it is not there."""
    return next((t.status for t in store.lists[list_index].tasks if t.id == id), None)


class TestAToggle:
    def test_an_open_task_becomes_completed(self) -> None:
        assert _status(with_toggled_task(_STORE, 0, 0), 0, "a") is TaskStatus.COMPLETED

    def test_a_subtask_becomes_completed(self) -> None:
        assert _status(with_toggled_task(_STORE, 0, 1), 0, "a1") is TaskStatus.COMPLETED

    def test_a_subtask_leaves_its_parent_open(self) -> None:
        assert _status(with_toggled_task(_STORE, 0, 1), 0, "a") is TaskStatus.NEEDS_ACTION

    def test_a_completed_task_becomes_open(self) -> None:
        assert _status(with_toggled_task(_STORE, 0, 3), 0, "c") is TaskStatus.NEEDS_ACTION

    def test_a_completed_task_made_open_keeps_its_completed_time(self) -> None:
        toggled = with_toggled_task(_STORE, 0, 3)
        assert [t.completed for t in toggled.lists[0].tasks if t.id == "c"] == [_DONE_AT]

    def test_the_task_list_at_the_index_alone_changes(self) -> None:
        assert with_toggled_task(_STORE, 1, 0).lists[0] == _STORE.lists[0]

    def test_the_other_task_list_changes_when_it_is_the_one_given(self) -> None:
        assert _status(with_toggled_task(_STORE, 1, 1), 1, "y") is TaskStatus.COMPLETED

    def test_the_hidden_task_is_as_it_was(self) -> None:
        toggled = with_toggled_task(_STORE, 0, 2)
        assert [t for t in toggled.lists[0].tasks if t.id == "h"] == [_task("h", "2", hidden=True)]

    def test_the_order_of_the_tasks_in_the_tuple_is_kept(self) -> None:
        toggled = with_toggled_task(_STORE, 0, 0)
        assert [t.id for t in toggled.lists[0].tasks] == ["c", "h", "a1", "b", "a"]

    def test_the_positions_are_kept(self) -> None:
        toggled = with_toggled_task(_STORE, 0, 0)
        assert [t.position for t in toggled.lists[0].tasks] == ["4", "2", "1", "3", "1"]

    def test_the_task_lists_keep_their_places_and_their_titles(self) -> None:
        toggled = with_toggled_task(_STORE, 0, 0)
        assert [s.task_list for s in toggled.lists] == [s.task_list for s in _STORE.lists]

    def test_twice_gives_the_task_as_it_was(self) -> None:
        assert with_toggled_task(with_toggled_task(_STORE, 0, 0), 0, 1) == _STORE


class TestTheChangeHoldsInTheTextOfTheStore:
    def test_the_text_of_a_changed_store_is_read_back_with_the_task_completed(self) -> None:
        read = store_from_text(store_to_text(with_toggled_task(_STORE, 0, 0)))
        assert _status(read, 0, "a") is TaskStatus.COMPLETED


class TestNothingToChange:
    def test_a_task_list_past_the_last_gives_the_very_same_store(self) -> None:
        assert with_toggled_task(_STORE, 2, 0) is _STORE

    def test_a_negative_task_list_gives_the_very_same_store(self) -> None:
        assert with_toggled_task(_STORE, -1, 0) is _STORE

    def test_a_row_past_the_last_gives_the_very_same_store(self) -> None:
        assert with_toggled_task(_STORE, 1, 2) is _STORE

    def test_a_negative_row_gives_the_very_same_store(self) -> None:
        assert with_toggled_task(_STORE, 0, -1) is _STORE

    def test_a_store_of_no_task_list_gives_the_very_same_store(self) -> None:
        empty = Store()
        assert with_toggled_task(empty, 0, 0) is empty
