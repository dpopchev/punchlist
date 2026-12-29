"""u of the view: the last change of the run is taken back, store whole, view as it was."""

import pytest

from punchlist.after_done import AfterDone
from punchlist.store import Store, StoredList, local_change_count, pulled_store
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Arrangement,
    Column,
    View,
    deleted_task,
    recorded_change,
    toggle_selected_task,
    undone_change,
    without_last_change,
)

pytestmark = pytest.mark.command


def _task(id: str, position: str, parent: str | None = None) -> Task:
    """An invented open task whose title is `T` and its id."""
    return Task(
        id, f"T{id}", "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ()
    )


# A store a pull left, with a base: the task list holds a, b and a subtask b1 of b.
_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(
                TaskList("l1", "One", ""),
                (_task("a", "10"), _task("b", "20"), _task("b1", "10", "b")),
            ),
        )
    ),
)
_ON_TASKS = View(focus=Column.TASKS)
_ON_B = View(focus=Column.TASKS, task_selected=1)
_FIRST = Arrangement(_ON_TASKS, _STORE)
_OTHER = Arrangement(_ON_B, Store())


def _refused(store: Store) -> None:
    """A save that must not be called."""
    raise AssertionError("the save was called")


def _full(store: Store) -> None:
    """A save that fails."""
    raise OSError("disk full")


class TestRecordedChange:
    def test_a_change_adds_what_was_before_it_at_the_end(self) -> None:
        after = Arrangement(_ON_B, Store())
        assert recorded_change((), _FIRST, after) == (_FIRST,)

    def test_the_oldest_stays_first(self) -> None:
        after = Arrangement(_ON_B, Store())
        assert recorded_change((_OTHER,), _FIRST, after) == (_OTHER, _FIRST)

    def test_a_change_that_left_the_store_as_it_was_adds_nothing(self) -> None:
        assert recorded_change((_OTHER,), _FIRST, Arrangement(_ON_B, _STORE)) == (_OTHER,)


class TestUndoneChange:
    def test_the_last_of_the_past_is_given_back_view_and_store(self) -> None:
        arranged = undone_change(_ON_B, Store(), lambda store: None, (_OTHER, _FIRST))
        assert arranged == _FIRST

    def test_its_store_is_saved_once(self) -> None:
        saved: list[Store] = []
        undone_change(_ON_B, Store(), saved.append, (_OTHER, _FIRST))
        assert saved == [_STORE]

    def test_with_nothing_in_the_past_the_view_and_the_store_given_come_back(self) -> None:
        assert undone_change(_ON_B, _STORE, _refused, ()) == Arrangement(_ON_B, _STORE)

    def test_a_save_that_fails_raises_what_it_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            undone_change(_ON_B, Store(), _full, (_FIRST,))


class TestWithoutLastChange:
    def test_the_last_is_dropped(self) -> None:
        assert without_last_change((_OTHER, _FIRST)) == (_OTHER,)

    def test_an_empty_past_stays_empty(self) -> None:
        assert without_last_change(()) == ()


class TestTheStoreComesBackWhole:
    def test_a_deleted_task_comes_back_with_its_subtask_and_its_base(self) -> None:
        deleted = deleted_task(_ON_B, _STORE, lambda store: None)
        past = recorded_change((), Arrangement(_ON_B, _STORE), deleted)
        assert undone_change(deleted.view, deleted.store, lambda store: None, past).store == _STORE

    def test_the_deletion_counts_two_changes_before_the_undo(self) -> None:
        deleted = deleted_task(_ON_B, _STORE, lambda store: None)
        assert local_change_count(deleted.store) == 2

    def test_the_count_of_the_changes_made_here_is_none_after_the_undo(self) -> None:
        deleted = deleted_task(_ON_B, _STORE, lambda store: None)
        past = recorded_change((), Arrangement(_ON_B, _STORE), deleted)
        undone = undone_change(deleted.view, deleted.store, lambda store: None, past)
        assert local_change_count(undone.store) == 0

    def test_a_task_marked_done_counts_none_after_the_undo(self) -> None:
        marked = toggle_selected_task(_ON_TASKS, _STORE, lambda store: None, AfterDone.FOLLOW)
        past = recorded_change((), Arrangement(_ON_TASKS, _STORE), marked)
        undone = undone_change(marked.view, marked.store, lambda store: None, past)
        assert local_change_count(undone.store) == 0

    def test_the_view_comes_back_as_it_was_before_the_change(self) -> None:
        deleted = deleted_task(_ON_B, _STORE, lambda store: None)
        past = recorded_change((), Arrangement(_ON_B, _STORE), deleted)
        undone = undone_change(deleted.view, deleted.store, lambda store: None, past)
        assert undone.view == _ON_B
