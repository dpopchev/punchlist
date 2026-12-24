"""J and K of the view: the selected task list one place down or up, saved whole at once."""

import pytest

from punchlist.store import Store, StoredList, StoreError
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Arrangement,
    Column,
    View,
    move_task_list_down,
    move_task_list_up,
    unsaved_line,
)

pytestmark = pytest.mark.command


def _task(id: str) -> Task:
    """An invented task."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())


def _store(*ids: str) -> Store:
    """A store of one task list per id, each with two tasks."""
    return Store(
        tuple(StoredList(TaskList(i, i, ""), (_task(f"{i}1"), _task(f"{i}2"))) for i in ids)
    )


def _ids(store: Store) -> list[str]:
    """The ids of the task lists of the store, in its order."""
    return [stored.task_list.id for stored in store.lists]


def _refused(store: Store) -> None:
    """A save that must not be called."""
    raise AssertionError("nothing is to be saved")


def _full(store: Store) -> None:
    """A save that fails: the disk is full."""
    raise OSError("disk full")


class TestJOnTheTaskLists:
    @pytest.fixture
    def saved(self) -> list[Store]:
        return []

    def test_the_store_has_the_selected_task_list_one_place_down(self, saved: list[Store]) -> None:
        arranged = move_task_list_down(View(), _store("a", "b", "c"), saved.append)
        assert _ids(arranged.store) == ["b", "a", "c"]

    def test_the_selection_follows_the_task_list(self, saved: list[Store]) -> None:
        arranged = move_task_list_down(View(), _store("a", "b", "c"), saved.append)
        assert arranged.view.list_selected == 1

    def test_the_selected_task_and_the_scroll_of_the_detail_are_kept(
        self, saved: list[Store]
    ) -> None:
        view = View(Column.LISTS, 0, 1, 1)
        arranged = move_task_list_down(view, _store("a", "b"), saved.append)
        assert arranged.view == View(Column.LISTS, 1, 1, 1)

    def test_the_whole_store_is_saved_once(self, saved: list[Store]) -> None:
        arranged = move_task_list_down(View(), _store("a", "b", "c"), saved.append)
        assert saved == [arranged.store]

    def test_the_save_is_given_the_task_list_with_its_tasks(self, saved: list[Store]) -> None:
        move_task_list_down(View(), _store("a", "b"), saved.append)
        assert [t.id for t in saved[0].lists[1].tasks] == ["a1", "a2"]


class TestKOnTheTaskLists:
    @pytest.fixture
    def saved(self) -> list[Store]:
        return []

    def test_the_store_has_the_selected_task_list_one_place_up(self, saved: list[Store]) -> None:
        arranged = move_task_list_up(View(list_selected=2), _store("a", "b", "c"), saved.append)
        assert _ids(arranged.store) == ["a", "c", "b"]

    def test_the_selection_follows_the_task_list(self, saved: list[Store]) -> None:
        arranged = move_task_list_up(View(list_selected=2), _store("a", "b", "c"), saved.append)
        assert arranged.view.list_selected == 1

    def test_the_whole_store_is_saved_once(self, saved: list[Store]) -> None:
        arranged = move_task_list_up(View(list_selected=1), _store("a", "b"), saved.append)
        assert saved == [arranged.store]


class TestNothingToMove:
    def test_j_on_the_last_task_list_changes_nothing(self) -> None:
        store = _store("a", "b")
        view = View(list_selected=1)
        assert move_task_list_down(view, store, _refused) == Arrangement(view, store)

    def test_k_on_the_first_task_list_changes_nothing(self) -> None:
        store = _store("a", "b")
        assert move_task_list_up(View(), store, _refused) == Arrangement(View(), store)

    def test_j_with_no_task_list_changes_nothing(self) -> None:
        assert move_task_list_down(View(), Store(), _refused) == Arrangement(View(), Store())

    def test_k_with_no_task_list_changes_nothing(self) -> None:
        assert move_task_list_up(View(), Store(), _refused) == Arrangement(View(), Store())


class TestTheFocusIsNotOnTheTaskLists:
    def test_j_on_the_tasks_changes_nothing(self) -> None:
        store = _store("a", "b")
        view = View(Column.TASKS)
        assert move_task_list_down(view, store, _refused) == Arrangement(view, store)

    def test_k_on_the_tasks_changes_nothing(self) -> None:
        store = _store("a", "b")
        view = View(Column.TASKS, 1)
        assert move_task_list_up(view, store, _refused) == Arrangement(view, store)

    def test_j_on_the_detail_changes_nothing(self) -> None:
        store = _store("a", "b")
        view = View(Column.DETAIL)
        assert move_task_list_down(view, store, _refused) == Arrangement(view, store)

    def test_k_on_the_detail_changes_nothing(self) -> None:
        store = _store("a", "b")
        view = View(Column.DETAIL, 1)
        assert move_task_list_up(view, store, _refused) == Arrangement(view, store)


class TestASaveThatFails:
    def test_j_raises_what_the_save_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            move_task_list_down(View(), _store("a", "b"), _full)

    def test_k_raises_what_the_save_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            move_task_list_up(View(list_selected=1), _store("a", "b"), _full)


class TestTheLineOfASaveThatFailed:
    def test_it_says_why_and_that_the_store_is_as_it_was(self) -> None:
        assert unsaved_line(OSError("disk full")) == (
            "The order could not be saved: disk full. The store is as it was."
        )

    def test_it_says_the_same_of_a_store_that_is_refused(self) -> None:
        assert unsaved_line(StoreError("no store")) == (
            "The order could not be saved: no store. The store is as it was."
        )
