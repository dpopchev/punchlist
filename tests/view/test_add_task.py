"""o and O of the view: the title typed is added as a task below or above the selected one."""

import pytest

from punchlist.detail import DetailField
from punchlist.outline import outline_tasks
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    TITLE_LIMIT,
    Arrangement,
    Column,
    View,
    added_task,
    new_task_title,
    opens_title_row,
)

pytestmark = pytest.mark.command


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ())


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


class _Ids:
    """The ids of a fake effect: n1, n2 and so on, counting the calls."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self) -> str:
        self.calls += 1
        return f"n{self.calls}"


def _refused(store: Store) -> None:
    """A save that must not be called."""
    raise AssertionError("the save was called")


def _full(store: Store) -> None:
    """A save that fails."""
    raise OSError("disk full")


def _added(
    view: View, typed: str = "New", *, below: bool = True, store: Store = _STORE
) -> tuple[Arrangement, list[Store], _Ids]:
    """The arrangement after the title typed, the stores saved and the ids asked for."""
    saved: list[Store] = []
    ids = _Ids()
    arranged = added_task(view, store, saved.append, ids, typed, below=below)
    return arranged, saved, ids


def _rows(store: Store, list_index: int = 0) -> list[str]:
    """The ids of the tasks of one task list that the column of the tasks shows, in order."""
    return [task.id for task in outline_tasks(store.lists[list_index].tasks)]


class TestTheTitleOfANewTask:
    def test_a_title_is_kept(self) -> None:
        assert new_task_title("Buy milk") == "Buy milk"

    def test_the_spaces_around_it_are_dropped(self) -> None:
        assert new_task_title("  Buy milk \t") == "Buy milk"

    def test_the_spaces_inside_it_are_kept(self) -> None:
        assert new_task_title("Buy  oat milk") == "Buy  oat milk"

    def test_an_empty_title_is_none(self) -> None:
        assert new_task_title("") is None

    def test_spaces_alone_are_none(self) -> None:
        assert new_task_title("   \t ") is None

    def test_a_title_of_the_limit_is_kept_whole(self) -> None:
        assert new_task_title("a" * TITLE_LIMIT) == "a" * TITLE_LIMIT

    def test_a_longer_title_is_cut_to_the_limit(self) -> None:
        assert new_task_title("a" * (TITLE_LIMIT + 5)) == "a" * TITLE_LIMIT

    def test_the_limit_counts_after_the_spaces_around_are_dropped(self) -> None:
        assert new_task_title("  " + "a" * TITLE_LIMIT) == "a" * TITLE_LIMIT

    def test_a_title_cut_ends_in_no_space(self) -> None:
        assert new_task_title("a" * (TITLE_LIMIT - 1) + "  b") == "a" * (TITLE_LIMIT - 1)

    def test_the_limit_is_that_of_google(self) -> None:
        assert TITLE_LIMIT == 1024


class TestTheRowForATitleOpens:
    def test_with_the_focus_on_the_tasks(self) -> None:
        assert opens_title_row(_ON_TASKS, _STORE) is True

    def test_on_a_task_list_with_no_task(self) -> None:
        assert opens_title_row(View(focus=Column.TASKS, list_selected=2), _STORE) is True

    def test_on_a_task_list_with_hidden_tasks_alone(self) -> None:
        assert opens_title_row(View(focus=Column.TASKS, list_selected=1), _STORE) is True

    def test_not_with_the_focus_on_the_task_lists(self) -> None:
        assert opens_title_row(View(), _STORE) is False

    def test_not_with_the_focus_on_the_detail(self) -> None:
        assert opens_title_row(View(focus=Column.DETAIL), _STORE) is False

    def test_not_in_a_store_with_no_task_list(self) -> None:
        assert opens_title_row(_ON_TASKS, Store()) is False


class TestATitleTypedBelow:
    def test_the_task_stands_below_the_selected_one(self) -> None:
        assert _rows(_added(_ON_TASKS)[0].store) == ["a", "n1", "b", "b1", "c"]

    def test_the_task_is_the_selected_one(self) -> None:
        assert _added(_ON_TASKS)[0].view.task_selected == 1

    def test_the_task_below_one_with_a_subtask_stands_after_the_subtree(self) -> None:
        view = View(focus=Column.TASKS, task_selected=1)
        assert _rows(_added(view)[0].store) == ["a", "b", "b1", "n1", "c"]

    def test_the_selection_goes_to_its_row(self) -> None:
        view = View(focus=Column.TASKS, task_selected=1)
        assert _added(view)[0].view.task_selected == 3

    def test_below_a_subtask_it_is_a_sibling_subtask(self) -> None:
        view = View(focus=Column.TASKS, task_selected=2)
        assert _added(view)[0].store.lists[0].tasks[-1].parent == "b"

    def test_the_title_is_the_one_typed_without_the_spaces_around(self) -> None:
        assert _added(_ON_TASKS, "  Buy milk ")[0].store.lists[0].tasks[-1].title == "Buy milk"

    def test_the_id_is_the_one_the_effect_gave(self) -> None:
        assert _added(_ON_TASKS)[0].store.lists[0].tasks[-1].id == "n1"

    def test_the_effect_is_asked_once(self) -> None:
        assert _added(_ON_TASKS)[2].calls == 1

    def test_the_store_is_saved_once(self) -> None:
        assert len(_added(_ON_TASKS)[1]) == 1

    def test_the_store_saved_is_the_one_given_back(self) -> None:
        arranged, saved, _ = _added(_ON_TASKS)
        assert saved[-1:] == [arranged.store]

    def test_the_title_of_the_detail_is_selected(self) -> None:
        view = View(focus=Column.TASKS, field_selected=DetailField.DUE)
        assert _added(view)[0].view.field_selected is DetailField.TITLE

    def test_the_focus_and_the_task_list_are_kept(self) -> None:
        view = View(focus=Column.TASKS, list_selected=0)
        arranged = _added(view)[0]
        assert (arranged.view.focus, arranged.view.list_selected) == (Column.TASKS, 0)


class TestATitleTypedAbove:
    def test_the_task_stands_above_the_selected_one(self) -> None:
        view = View(focus=Column.TASKS, task_selected=1)
        assert _rows(_added(view, below=False)[0].store) == ["a", "n1", "b", "b1", "c"]

    def test_on_the_first_task_it_stands_first(self) -> None:
        assert _rows(_added(_ON_TASKS, below=False)[0].store) == ["n1", "a", "b", "b1", "c"]

    def test_the_task_is_the_selected_one(self) -> None:
        view = View(focus=Column.TASKS, task_selected=1)
        assert _added(view, below=False)[0].view.task_selected == 1

    def test_on_the_first_task_the_selection_is_row_0(self) -> None:
        assert _added(_ON_TASKS, below=False)[0].view.task_selected == 0


class TestATaskListWithNoTask:
    def test_it_gets_its_first_task(self) -> None:
        view = View(focus=Column.TASKS, list_selected=2)
        assert _rows(_added(view)[0].store, 2) == ["n1"]

    def test_the_task_is_selected(self) -> None:
        view = View(focus=Column.TASKS, list_selected=2)
        assert _added(view)[0].view.task_selected == 0

    def test_a_task_list_with_hidden_tasks_alone_gets_its_first_shown_task(self) -> None:
        view = View(focus=Column.TASKS, list_selected=1)
        assert _rows(_added(view, below=False)[0].store, 1) == ["n1"]


class TestNothingIsAdded:
    def test_an_empty_title_saves_nothing(self) -> None:
        arranged = added_task(_ON_TASKS, _STORE, _refused, _Ids(), "", below=True)
        assert arranged == Arrangement(_ON_TASKS, _STORE)

    def test_spaces_save_nothing(self) -> None:
        arranged = added_task(_ON_TASKS, _STORE, _refused, _Ids(), "   ", below=False)
        assert arranged == Arrangement(_ON_TASKS, _STORE)

    def test_the_effect_is_not_asked_for_an_empty_title(self) -> None:
        ids = _Ids()
        added_task(_ON_TASKS, _STORE, _refused, ids, "", below=True)
        assert ids.calls == 0

    def test_the_focus_on_the_task_lists_adds_nothing(self) -> None:
        arranged = added_task(View(), _STORE, _refused, _Ids(), "New", below=True)
        assert arranged == Arrangement(View(), _STORE)

    def test_the_focus_on_the_detail_adds_nothing(self) -> None:
        view = View(focus=Column.DETAIL)
        assert added_task(view, _STORE, _refused, _Ids(), "New", below=True).store == _STORE

    def test_a_store_with_no_task_list_adds_nothing(self) -> None:
        arranged = added_task(_ON_TASKS, Store(), _refused, _Ids(), "New", below=True)
        assert arranged == Arrangement(_ON_TASKS, Store())

    def test_a_row_that_is_not_there_adds_nothing(self) -> None:
        view = View(focus=Column.TASKS, task_selected=9)
        assert added_task(view, _STORE, _refused, _Ids(), "New", below=True).store == _STORE

    def test_a_place_that_is_none_adds_nothing(self) -> None:
        tied = Store((StoredList(TaskList("l1", "One", ""), (_task("a", "1"), _task("b", "1"))),))
        assert added_task(_ON_TASKS, tied, _refused, _Ids(), "New", below=True).store == tied


class TestASaveThatFails:
    def test_it_raises_what_the_save_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            added_task(_ON_TASKS, _STORE, _full, _Ids(), "New", below=True)
