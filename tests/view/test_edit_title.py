"""i of the view: the title typed is given to the selected task or task list, saved at once."""

from dataclasses import replace

import pytest

from punchlist.detail import DetailField
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    TITLE_LIMIT,
    Arrangement,
    Column,
    View,
    edited_title,
    title_to_edit,
)

pytestmark = pytest.mark.command


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is `T` and its id."""
    return Task(
        id, f"T{id}", "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ()
    )


# The rows of the first task list are a, b, b1 and c, a hidden h between b and c; the second
# holds a hidden task alone, the third none.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "One", ""),
            (
                _task("a", "10"),
                _task("b", "20"),
                _task("b1", "10", "b"),
                _task("h", "25", hidden=True),
                _task("c", "30"),
            ),
        ),
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1", hidden=True),)),
        StoredList(TaskList("l3", "Three", ""), ()),
    )
)
_ON_TASKS = View(focus=Column.TASKS)
_ON_LISTS = View(focus=Column.LISTS)


def _refused(store: Store) -> None:
    """A save that must not be called."""
    raise AssertionError("the save was called")


def _full(store: Store) -> None:
    """A save that fails."""
    raise OSError("disk full")


def _edited(view: View, typed: str, store: Store = _STORE) -> tuple[Arrangement, list[Store]]:
    """The arrangement after the title typed and the stores saved."""
    saved: list[Store] = []
    return edited_title(view, store, saved.append, typed), saved


def _spaced() -> Store:
    """The store whose first task list holds the one task `a`, its title with spaces around it."""
    tasks = (replace(_task("a", "10"), title=" Ta "),)
    return Store((StoredList(TaskList("l1", "One", ""), tasks),))


def _titles(store: Store) -> list[str]:
    """The titles of the tasks of the first task list, in the order of the tuple."""
    return [task.title for task in store.lists[0].tasks]


class TestTheTitleToEdit:
    def test_on_the_tasks_it_is_the_title_of_the_selected_task(self) -> None:
        assert title_to_edit(View(focus=Column.TASKS, task_selected=1), _STORE) == "Tb"

    def test_on_a_subtask_it_is_its_title(self) -> None:
        assert title_to_edit(View(focus=Column.TASKS, task_selected=2), _STORE) == "Tb1"

    def test_it_is_whole_with_the_spaces_the_store_holds(self) -> None:
        assert title_to_edit(_ON_TASKS, _spaced()) == " Ta "

    def test_on_the_task_lists_it_is_the_title_of_the_selected_one(self) -> None:
        assert title_to_edit(View(focus=Column.LISTS, list_selected=1), _STORE) == "Two"

    def test_on_the_detail_there_is_none(self) -> None:
        assert title_to_edit(View(focus=Column.DETAIL), _STORE) is None

    def test_on_a_task_list_that_shows_no_task_there_is_none(self) -> None:
        assert title_to_edit(View(focus=Column.TASKS, list_selected=1), _STORE) is None

    def test_on_a_task_list_with_no_task_there_is_none(self) -> None:
        assert title_to_edit(View(focus=Column.TASKS, list_selected=2), _STORE) is None

    def test_a_task_past_the_last_row_has_none(self) -> None:
        assert title_to_edit(View(focus=Column.TASKS, task_selected=9), _STORE) is None

    def test_in_a_store_with_no_task_list_there_is_none_on_the_tasks(self) -> None:
        assert title_to_edit(_ON_TASKS, Store()) is None

    def test_in_a_store_with_no_task_list_there_is_none_on_the_task_lists(self) -> None:
        assert title_to_edit(_ON_LISTS, Store()) is None


class TestTheTitleOfATask:
    def test_the_selected_task_takes_the_title(self) -> None:
        arranged, _ = _edited(View(focus=Column.TASKS, task_selected=1), "Zed")
        assert _titles(arranged.store) == ["Ta", "Zed", "Tb1", "Th", "Tc"]

    def test_a_subtask_takes_the_title(self) -> None:
        arranged, _ = _edited(View(focus=Column.TASKS, task_selected=2), "Zed")
        assert _titles(arranged.store) == ["Ta", "Tb", "Zed", "Th", "Tc"]

    def test_the_spaces_around_it_are_dropped(self) -> None:
        arranged, _ = _edited(_ON_TASKS, "  Zed \t")
        assert _titles(arranged.store)[0] == "Zed"

    def test_the_spaces_inside_it_are_kept(self) -> None:
        arranged, _ = _edited(_ON_TASKS, "Zed  Yak")
        assert _titles(arranged.store)[0] == "Zed  Yak"

    def test_a_title_past_the_limit_is_cut_to_it(self) -> None:
        arranged, _ = _edited(_ON_TASKS, "z" * (TITLE_LIMIT + 5))
        assert _titles(arranged.store)[0] == "z" * TITLE_LIMIT

    def test_one_store_is_saved(self) -> None:
        arranged, saved = _edited(_ON_TASKS, "Zed")
        assert saved == [arranged.store]

    def test_the_view_is_as_it_was(self) -> None:
        view = View(focus=Column.TASKS, task_selected=1, field_selected=DetailField.DUE)
        arranged, _ = _edited(view, "Zed")
        assert arranged.view == view

    def test_the_task_list_and_the_other_task_lists_are_as_they_were(self) -> None:
        arranged, _ = _edited(_ON_TASKS, "Zed")
        assert arranged.store.lists[1:] == _STORE.lists[1:]

    def test_only_the_title_of_the_task_changes(self) -> None:
        arranged, _ = _edited(_ON_TASKS, "Zed")
        assert arranged.store.lists[0].tasks[1:] == _STORE.lists[0].tasks[1:]

    def test_a_task_on_the_second_task_list_is_reached(self) -> None:
        store = Store((_STORE.lists[2], _STORE.lists[0]))
        arranged, _ = _edited(View(focus=Column.TASKS, list_selected=1), "Zed", store)
        assert arranged.store.lists[1].tasks[0].title == "Zed"


class TestTheTitleOfATaskList:
    def test_the_selected_task_list_takes_the_title(self) -> None:
        arranged, _ = _edited(View(focus=Column.LISTS, list_selected=1), "Zed")
        assert [stored.task_list.title for stored in arranged.store.lists] == [
            "One",
            "Zed",
            "Three",
        ]

    def test_the_spaces_around_it_are_dropped(self) -> None:
        arranged, _ = _edited(_ON_LISTS, " Zed ")
        assert arranged.store.lists[0].task_list.title == "Zed"

    def test_one_store_is_saved(self) -> None:
        arranged, saved = _edited(_ON_LISTS, "Zed")
        assert saved == [arranged.store]

    def test_the_view_is_as_it_was(self) -> None:
        view = View(
            focus=Column.LISTS, list_selected=1, task_selected=0, field_selected=DetailField.TITLE
        )
        arranged, _ = _edited(view, "Zed")
        assert arranged.view == view

    def test_the_tasks_are_as_they_were(self) -> None:
        arranged, _ = _edited(_ON_LISTS, "Zed")
        assert arranged.store.lists[0].tasks == _STORE.lists[0].tasks


class TestNothingChangesNothingIsSaved:
    @pytest.mark.parametrize("typed", ["", "   ", "\t \n"])
    @pytest.mark.parametrize("view", [_ON_TASKS, _ON_LISTS])
    def test_a_title_that_is_empty_or_only_spaces(self, view: View, typed: str) -> None:
        arranged = edited_title(view, _STORE, _refused, typed)
        assert arranged == Arrangement(view, _STORE)

    @pytest.mark.parametrize("view", [_ON_TASKS, _ON_LISTS])
    def test_the_title_it_was_opened_with(self, view: View) -> None:
        typed = title_to_edit(view, _STORE) or ""
        assert edited_title(view, _STORE, _refused, typed) == Arrangement(view, _STORE)

    def test_the_title_with_its_spaces_as_it_stands(self) -> None:
        arranged = edited_title(_ON_TASKS, _spaced(), _refused, " Ta ")
        assert arranged == Arrangement(_ON_TASKS, _spaced())

    def test_the_title_it_holds_once_its_spaces_are_dropped(self) -> None:
        arranged = edited_title(_ON_TASKS, _STORE, _refused, " Ta ")
        assert arranged == Arrangement(_ON_TASKS, _STORE)

    def test_the_detail_with_its_notes_selected(self) -> None:
        view = View(focus=Column.DETAIL, field_selected=DetailField.NOTES)
        assert edited_title(view, _STORE, _refused, "Zed") == Arrangement(view, _STORE)

    def test_a_task_list_that_shows_no_task(self) -> None:
        view = View(focus=Column.TASKS, list_selected=1)
        assert edited_title(view, _STORE, _refused, "Zed") == Arrangement(view, _STORE)

    def test_a_store_with_no_task_list(self) -> None:
        assert edited_title(_ON_TASKS, Store(), _refused, "Zed") == Arrangement(_ON_TASKS, Store())


class TestASaveThatFails:
    def test_the_error_of_a_task_goes_to_the_caller(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            edited_title(_ON_TASKS, _STORE, _full, "Zed")

    def test_the_error_of_a_task_list_goes_to_the_caller(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            edited_title(_ON_LISTS, _STORE, _full, "Zed")
