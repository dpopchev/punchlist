"""x of the view, with the selection following: the task is given the other status, saved once."""

import pytest

from punchlist.after_done import AfterDone
from punchlist.detail import DetailField
from punchlist.store import Store, StoredList, StoreError
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import Arrangement, Column, View, toggle_selected_task

pytestmark = pytest.mark.command


def _task(id: str, position: str, *, done: bool = False, hidden: bool = False) -> Task:
    """An invented task whose title is its id; a completed one holds a completed time."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = "2026-01-02T10:00:00.000Z" if done else None
    return Task(id, id, "", status, None, completed, "", None, position, hidden, ())


# The rows of the first task list are a, d and c (completed), a hidden b between a and c; the
# second holds a hidden task alone, the third none.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "One", ""),
            (
                _task("a", "1"),
                _task("b", "2", hidden=True),
                _task("c", "3", done=True),
                _task("d", "4"),
            ),
        ),
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1", hidden=True),)),
        StoredList(TaskList("l3", "Three", ""), ()),
    )
)


def _status(store: Store | None, id: str) -> TaskStatus | None:
    """The status of the task with that id in the first task list, None when it is not there."""
    tasks = store.lists[0].tasks if store and store.lists else ()
    return next((task.status for task in tasks if task.id == id), None)


def _last(saved: list[Store]) -> Store | None:
    """The last store the save was given, None when it was given none."""
    return saved[-1] if saved else None


def _refused(store: Store) -> None:
    """A save that must not be called."""
    raise AssertionError("the save was called")


def _full(store: Store) -> None:
    """A save that fails."""
    raise OSError("disk full")


def _toggled(view: View) -> tuple[Arrangement, list[Store]]:
    """The arrangement after x on the view, and each store the save was given."""
    saved: list[Store] = []
    return toggle_selected_task(view, _STORE, saved.append, AfterDone.FOLLOW), saved


class TestXOnATask:
    def test_an_open_task_is_saved_completed(self) -> None:
        _, saved = _toggled(View(Column.TASKS, 0, 0))
        assert _status(_last(saved), "a") is TaskStatus.COMPLETED

    def test_a_completed_task_is_saved_open(self) -> None:
        _, saved = _toggled(View(Column.TASKS, 0, 2))
        assert _status(_last(saved), "c") is TaskStatus.NEEDS_ACTION

    def test_the_change_is_saved_once(self) -> None:
        _, saved = _toggled(View(Column.TASKS, 0, 0))
        assert len(saved) == 1

    def test_the_store_given_back_is_the_one_saved(self) -> None:
        arranged, saved = _toggled(View(Column.TASKS, 0, 0))
        assert arranged.store == _last(saved)

    def test_the_hidden_task_between_is_as_it_was(self) -> None:
        arranged, _ = _toggled(View(Column.TASKS, 0, 2))
        assert _status(arranged.store, "b") is TaskStatus.NEEDS_ACTION

    def test_the_selection_follows_the_task_to_the_row_where_it_stands(self) -> None:
        arranged, _ = _toggled(View(Column.TASKS, 0, 0))
        assert arranged.view.task_selected == 1

    def test_the_selected_task_list_stays(self) -> None:
        arranged, _ = _toggled(View(Column.TASKS, 0, 2))
        assert arranged.view.list_selected == 0

    def test_the_field_of_the_detail_stays(self) -> None:
        arranged, _ = _toggled(View(Column.TASKS, 0, 0, DetailField.DUE))
        assert arranged.view.field_selected is DetailField.DUE

    def test_the_focus_stays_on_the_tasks(self) -> None:
        arranged, _ = _toggled(View(Column.TASKS, 0, 0))
        assert arranged.view.focus is Column.TASKS


class TestXWithNothingToChange:
    def test_with_the_focus_on_the_task_lists_the_view_is_as_it_was(self) -> None:
        view = View(Column.LISTS, 0, 0)
        assert toggle_selected_task(view, _STORE, _refused, AfterDone.FOLLOW) == Arrangement(
            view, _STORE
        )

    def test_with_the_focus_on_the_detail_the_view_is_as_it_was(self) -> None:
        view = View(Column.DETAIL, 0, 0)
        assert toggle_selected_task(view, _STORE, _refused, AfterDone.FOLLOW) == Arrangement(
            view, _STORE
        )

    def test_on_a_task_list_of_hidden_tasks_alone_nothing_changes(self) -> None:
        view = View(Column.TASKS, 1, 0)
        assert toggle_selected_task(view, _STORE, _refused, AfterDone.FOLLOW) == Arrangement(
            view, _STORE
        )

    def test_on_a_task_list_with_no_task_nothing_changes(self) -> None:
        view = View(Column.TASKS, 2, 0)
        assert toggle_selected_task(view, _STORE, _refused, AfterDone.FOLLOW) == Arrangement(
            view, _STORE
        )

    def test_on_a_row_that_is_not_there_nothing_changes(self) -> None:
        view = View(Column.TASKS, 0, 9)
        assert toggle_selected_task(view, _STORE, _refused, AfterDone.FOLLOW) == Arrangement(
            view, _STORE
        )

    def test_on_a_task_list_that_is_not_there_nothing_changes(self) -> None:
        view = View(Column.TASKS, 7, 0)
        assert toggle_selected_task(view, _STORE, _refused, AfterDone.FOLLOW) == Arrangement(
            view, _STORE
        )

    def test_a_store_with_no_task_list_changes_nothing(self) -> None:
        view = View(Column.TASKS, 0, 0)
        assert toggle_selected_task(view, Store(), _refused, AfterDone.FOLLOW) == Arrangement(
            view, Store()
        )


class TestASaveThatFails:
    def test_x_raises_what_the_save_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            toggle_selected_task(View(Column.TASKS, 0, 0), _STORE, _full, AfterDone.FOLLOW)

    def test_x_raises_a_store_error_of_the_save(self) -> None:
        def refuse(store: Store) -> None:
            raise StoreError("no store")

        with pytest.raises(StoreError, match="no store"):
            toggle_selected_task(View(Column.TASKS, 0, 0), _STORE, refuse, AfterDone.FOLLOW)
