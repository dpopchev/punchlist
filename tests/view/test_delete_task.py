"""dd of the view: the selected task goes with its subtasks, saved at once, the selection moves."""

import pytest

from punchlist.detail import DetailField
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import Arrangement, Column, View, deleted_task, deletes_task

pytestmark = pytest.mark.command


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is `T` and its id."""
    return Task(
        id, f"T{id}", "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ()
    )


# The rows of the first task list are a, b, b1, b2 and c, a hidden h between b and c and a hidden
# bh below b; the second holds a hidden task alone, the third one task, the fourth none.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "One", ""),
            (
                _task("a", "10"),
                _task("b", "20"),
                _task("b1", "10", "b"),
                _task("b2", "20", "b"),
                _task("bh", "30", "b", hidden=True),
                _task("h", "25", hidden=True),
                _task("c", "30"),
            ),
        ),
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1", hidden=True),)),
        StoredList(TaskList("l3", "Three", ""), (_task("y", "1"),)),
        StoredList(TaskList("l4", "Four", ""), ()),
    )
)
_ON_TASKS = View(focus=Column.TASKS)


def _refused(store: Store) -> None:
    """A save that must not be called."""
    raise AssertionError("the save was called")


def _full(store: Store) -> None:
    """A save that fails."""
    raise OSError("disk full")


def _ids(store: Store, index: int = 0) -> list[str]:
    """The ids of the tasks of the task list at `index`, in the order of the tuple."""
    return [task.id for task in store.lists[index].tasks]


class TestDeletesTask:
    def test_with_the_focus_on_the_tasks_and_a_task_selected_it_does(self) -> None:
        assert deletes_task(_ON_TASKS, _STORE)

    def test_with_the_focus_on_the_task_lists_it_does_not(self) -> None:
        assert not deletes_task(View(focus=Column.LISTS), _STORE)

    def test_with_the_focus_on_the_detail_it_does_not(self) -> None:
        assert not deletes_task(View(focus=Column.DETAIL), _STORE)

    def test_on_a_task_list_with_no_task_it_does_not(self) -> None:
        assert not deletes_task(View(focus=Column.TASKS, list_selected=3), _STORE)

    def test_on_a_task_list_with_hidden_tasks_alone_it_does_not(self) -> None:
        assert not deletes_task(View(focus=Column.TASKS, list_selected=1), _STORE)

    def test_on_a_row_that_is_not_there_it_does_not(self) -> None:
        assert not deletes_task(View(focus=Column.TASKS, task_selected=5), _STORE)

    def test_in_a_store_with_no_task_list_it_does_not(self) -> None:
        assert not deletes_task(_ON_TASKS, Store())


class TestTheSelectedTaskIsDeleted:
    def test_the_task_and_its_subtasks_go_the_hidden_one_with_them(self) -> None:
        arranged = deleted_task(View(focus=Column.TASKS, task_selected=1), _STORE, lambda _: None)
        assert _ids(arranged.store) == ["a", "h", "c"]

    def test_a_subtask_goes_alone(self) -> None:
        arranged = deleted_task(View(focus=Column.TASKS, task_selected=2), _STORE, lambda _: None)
        assert _ids(arranged.store) == ["a", "b", "b2", "bh", "h", "c"]

    def test_the_store_is_saved_once_whole(self) -> None:
        saved: list[Store] = []
        arranged = deleted_task(View(focus=Column.TASKS, task_selected=1), _STORE, saved.append)
        assert saved == [arranged.store]

    def test_the_other_task_lists_are_as_they_were(self) -> None:
        arranged = deleted_task(_ON_TASKS, _STORE, lambda _: None)
        assert arranged.store.lists[1:] == _STORE.lists[1:]


class TestTheSelectionFollows:
    def test_the_task_that_took_the_row_is_selected_at_the_same_row(self) -> None:
        arranged = deleted_task(View(focus=Column.TASKS, task_selected=1), _STORE, lambda _: None)
        assert arranged.view.task_selected == 1

    def test_the_last_task_gone_the_last_one_is_selected(self) -> None:
        arranged = deleted_task(View(focus=Column.TASKS, task_selected=4), _STORE, lambda _: None)
        assert arranged.view.task_selected == 3

    def test_the_last_subtask_gone_the_task_after_the_parent_takes_the_row(self) -> None:
        arranged = deleted_task(View(focus=Column.TASKS, task_selected=3), _STORE, lambda _: None)
        assert arranged.view.task_selected == 3

    def test_the_only_task_gone_the_first_row_is_selected(self) -> None:
        view = View(focus=Column.TASKS, list_selected=2)
        assert deleted_task(view, _STORE, lambda _: None).view.task_selected == 0

    def test_the_title_of_the_detail_is_selected(self) -> None:
        view = View(focus=Column.TASKS, task_selected=1, field_selected=DetailField.DUE)
        assert deleted_task(view, _STORE, lambda _: None).view.field_selected is DetailField.TITLE

    def test_the_focus_and_the_selected_task_list_are_kept(self) -> None:
        view = View(focus=Column.TASKS, list_selected=2)
        arranged = deleted_task(view, _STORE, lambda _: None)
        assert (arranged.view.focus, arranged.view.list_selected) == (Column.TASKS, 2)


class TestNothingToDelete:
    def test_with_the_focus_on_the_task_lists_the_view_and_the_store_are_as_they_were(self) -> None:
        view = View(focus=Column.LISTS)
        assert deleted_task(view, _STORE, _refused) == Arrangement(view, _STORE)

    def test_with_the_focus_on_the_detail_the_view_and_the_store_are_as_they_were(self) -> None:
        view = View(focus=Column.DETAIL)
        assert deleted_task(view, _STORE, _refused) == Arrangement(view, _STORE)

    def test_on_a_task_list_with_no_task_the_view_and_the_store_are_as_they_were(self) -> None:
        view = View(focus=Column.TASKS, list_selected=3)
        assert deleted_task(view, _STORE, _refused) == Arrangement(view, _STORE)

    def test_on_a_task_list_with_hidden_tasks_alone_nothing_is_saved(self) -> None:
        view = View(focus=Column.TASKS, list_selected=1)
        assert deleted_task(view, _STORE, _refused) == Arrangement(view, _STORE)

    def test_in_a_store_with_no_task_list_the_view_and_the_store_are_as_they_were(self) -> None:
        assert deleted_task(_ON_TASKS, Store(), _refused) == Arrangement(_ON_TASKS, Store())


class TestASaveThatFails:
    def test_the_error_of_the_save_is_raised(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            deleted_task(_ON_TASKS, _STORE, _full)
