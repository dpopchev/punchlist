"""o, O and dd of the view with the focus on the task lists: a task list added or removed."""

import pytest

from punchlist.detail import DetailField
from punchlist.store import RemovedList, Store, StoredList, pulled_store
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Column,
    View,
    added_list,
    deleted_list,
)

pytestmark = pytest.mark.command


def _task(id: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())


# Three task lists as a pull leaves them: One holds a and b, Two none, Three holds c.
_STORE = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "One", ""), (_task("a"), _task("b"))),
            StoredList(TaskList("l2", "Two", ""), ()),
            StoredList(TaskList("l3", "Three", ""), (_task("c"),)),
        )
    ),
)


def _lists(selected: int = 0, field: DetailField = DetailField.TITLE, task: int = 0) -> View:
    """The view with the focus on the task lists and the task list selected."""
    return View(Column.LISTS, selected, task, field)


def _ids(store: Store) -> list[str]:
    """The ids of the task lists, in order."""
    return [stored.task_list.id for stored in store.lists]


def _new_id() -> str:
    """The id of the task list the entry names."""
    return "n1"


def _refused(store: Store) -> None:
    """A save that must not be called."""
    raise AssertionError("nothing is to be saved")


def _full(store: Store) -> None:
    """A save that fails: the disk is full."""
    raise OSError("disk full")


def _added(
    view: View, typed: str = "Fresh", store: Store = _STORE, *, below: bool = True
) -> tuple[View, Store, list[Store]]:
    """The view and the store after o or O, and the stores saved."""
    saved: list[Store] = []
    arranged = added_list(view, store, saved.append, _new_id, typed, below=below)
    return arranged.view, arranged.store, saved


class TestOnTheTaskLists:
    def test_the_task_list_is_added_below_the_selected_one(self) -> None:
        assert _ids(_added(_lists(1))[1]) == ["l1", "l2", "n1", "l3"]

    def test_the_task_list_is_added_above_the_selected_one(self) -> None:
        assert _ids(_added(_lists(1), below=False)[1]) == ["l1", "n1", "l2", "l3"]

    def test_the_new_task_list_has_the_title_typed_without_its_spaces(self) -> None:
        store = _added(_lists(0), "  Fresh  ")[1]
        assert store.lists[1].task_list.title == "Fresh"

    def test_a_title_longer_than_the_limit_is_cut_to_it(self) -> None:
        store = _added(_lists(0), "x" * 1030)[1]
        assert len(store.lists[1].task_list.title) == 1024

    def test_the_new_task_list_holds_no_task(self) -> None:
        assert _added(_lists(0))[1].lists[1].tasks == ()

    def test_the_new_task_list_is_selected_when_added_below(self) -> None:
        assert _added(_lists(1))[0].list_selected == 2

    def test_the_new_task_list_is_selected_when_added_above(self) -> None:
        assert _added(_lists(1), below=False)[0].list_selected == 1

    def test_the_first_task_and_the_title_of_the_detail_are_selected(self) -> None:
        view = _added(_lists(0, DetailField.DUE, 3))[0]
        assert (view.task_selected, view.field_selected) == (0, DetailField.TITLE)

    def test_the_focus_stays_on_the_task_lists(self) -> None:
        assert _added(_lists(0))[0].focus is Column.LISTS

    def test_the_store_is_saved_once_whole(self) -> None:
        _, store, saved = _added(_lists(0))
        assert saved == [store]

    def test_a_title_of_spaces_changes_nothing_and_saves_nothing(self) -> None:
        view, store, saved = _added(_lists(0), "   ")
        assert (view, store, saved) == (_lists(0), _STORE, [])

    def test_an_empty_title_changes_nothing_and_saves_nothing(self) -> None:
        assert _added(_lists(0), "")[1] is _STORE

    def test_the_id_is_not_asked_for_a_title_that_is_empty(self) -> None:
        def refuse() -> str:
            raise AssertionError("no id is to be asked")

        arranged = added_list(_lists(0), _STORE, _refused, refuse, "", below=True)
        assert arranged.store is _STORE

    def test_a_save_that_fails_raises_what_it_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            added_list(_lists(0), _STORE, _full, _new_id, "Fresh", below=True)

    def test_a_store_with_no_task_list_gets_its_first(self) -> None:
        view, store, _ = _added(_lists(0), "Fresh", Store())
        assert (_ids(store), view.list_selected) == (["n1"], 0)

    def test_the_task_lists_removed_are_kept(self) -> None:
        store = Store(_STORE.lists, (RemovedList("l9", 1),))
        assert _added(_lists(0), "Fresh", store)[1].removed == store.removed


class TestOffTheTaskLists:
    def test_with_the_focus_on_the_tasks_no_task_list_is_added(self) -> None:
        view = View(Column.TASKS, 0, 0)
        assert added_list(view, _STORE, _refused, _new_id, "Fresh", below=True).store is _STORE

    def test_with_the_focus_on_the_detail_no_task_list_is_added(self) -> None:
        view = View(Column.DETAIL, 0, 0)
        assert added_list(view, _STORE, _refused, _new_id, "Fresh", below=True).store is _STORE

    def test_with_the_focus_on_the_tasks_no_task_list_is_removed(self) -> None:
        view = View(Column.TASKS, 0, 0)
        assert deleted_list(view, _STORE, _refused).store is _STORE

    def test_with_the_focus_on_the_detail_no_task_list_is_removed(self) -> None:
        view = View(Column.DETAIL, 0, 0)
        assert deleted_list(view, _STORE, _refused).store is _STORE


class TestDeletedList:
    def test_the_selected_task_list_is_removed(self) -> None:
        assert _ids(deleted_list(_lists(1), _STORE, lambda store: None).store) == ["l1", "l3"]

    def test_the_task_list_that_took_its_row_is_selected(self) -> None:
        assert deleted_list(_lists(1), _STORE, lambda store: None).view.list_selected == 1

    def test_the_last_one_leaves_the_selection_on_the_new_last_one(self) -> None:
        assert deleted_list(_lists(2), _STORE, lambda store: None).view.list_selected == 1

    def test_the_first_task_and_the_title_of_the_detail_are_selected(self) -> None:
        view = deleted_list(_lists(1, DetailField.DUE, 3), _STORE, lambda store: None).view
        assert (view.task_selected, view.field_selected) == (0, DetailField.TITLE)

    def test_the_focus_stays_on_the_task_lists(self) -> None:
        assert deleted_list(_lists(1), _STORE, lambda store: None).view.focus is Column.LISTS

    def test_one_with_tasks_goes_with_them(self) -> None:
        store = deleted_list(_lists(0), _STORE, lambda store: None).store
        assert [task.id for stored in store.lists for task in stored.tasks] == ["c"]

    def test_the_task_list_is_remembered_as_removed(self) -> None:
        store = deleted_list(_lists(0), _STORE, lambda store: None).store
        gone = RemovedList("l1", 2, "One", ("a", "b"), _STORE.lists[0].base)
        assert store.removed == (gone,)

    def test_the_store_is_saved_once_whole(self) -> None:
        saved: list[Store] = []
        arranged = deleted_list(_lists(1), _STORE, saved.append)
        assert saved == [arranged.store]

    def test_the_last_task_list_leaves_none_and_the_selection_on_the_first_place(self) -> None:
        one = Store((_STORE.lists[1],))
        arranged = deleted_list(_lists(0), one, lambda store: None)
        assert (arranged.store.lists, arranged.view.list_selected) == ((), 0)

    def test_a_store_with_no_task_list_changes_nothing_and_saves_nothing(self) -> None:
        assert deleted_list(_lists(0), Store(), _refused).store == Store()

    def test_a_row_that_is_not_there_changes_nothing_and_saves_nothing(self) -> None:
        assert deleted_list(_lists(3), _STORE, _refused).store is _STORE

    def test_a_save_that_fails_raises_what_it_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            deleted_list(_lists(1), _STORE, _full)
