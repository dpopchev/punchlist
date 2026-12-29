"""l and Enter of the view onto the tasks of a task list that shows none, and off them."""

import pytest

from punchlist.after_done import AfterDone
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Arrangement,
    Column,
    View,
    move_selected_down,
    move_selected_up,
    moved_down_view,
    moved_left_view,
    moved_right_view,
    moved_up_view,
    toggle_selected_task,
)

pytestmark = pytest.mark.command


def _task(id: str, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", hidden, ())


# The first task list shows one task, the second none, the third hidden tasks alone.
_STORE = Store(
    (
        StoredList(TaskList("l1", "One", ""), (_task("a"),)),
        StoredList(TaskList("l2", "Two", ""), ()),
        StoredList(TaskList("l3", "Three", ""), (_task("h", hidden=True),)),
    )
)
_EMPTY = View(Column.TASKS, list_selected=1)


def _refused(store: Store) -> None:
    """A save that must not be called."""
    raise AssertionError("the save was called")


class TestLOnTheTaskLists:
    def test_a_task_list_with_no_task_takes_the_focus_to_its_empty_tasks(self) -> None:
        assert moved_right_view(View(list_selected=1), _STORE).focus is Column.TASKS

    def test_a_task_list_with_hidden_tasks_alone_takes_the_focus_there_too(self) -> None:
        assert moved_right_view(View(list_selected=2), _STORE).focus is Column.TASKS

    def test_the_selected_task_list_is_kept(self) -> None:
        assert moved_right_view(View(list_selected=1), _STORE).list_selected == 1

    def test_a_task_list_with_a_task_takes_the_focus_to_its_tasks(self) -> None:
        assert moved_right_view(View(), _STORE).focus is Column.TASKS

    def test_a_store_with_no_task_list_leaves_the_focus_where_it_is(self) -> None:
        assert moved_right_view(View(), Store()) == View()

    def test_a_selection_past_the_last_task_list_leaves_the_focus_where_it_is(self) -> None:
        assert moved_right_view(View(list_selected=3), _STORE) == View(list_selected=3)


class TestLOnTheEmptyTasks:
    def test_it_leaves_the_focus_on_the_tasks(self) -> None:
        assert moved_right_view(_EMPTY, _STORE) == _EMPTY

    def test_hidden_tasks_alone_leave_the_focus_on_the_tasks(self) -> None:
        view = View(Column.TASKS, list_selected=2)
        assert moved_right_view(view, _STORE) == view

    def test_a_task_selected_takes_the_focus_to_the_detail(self) -> None:
        assert moved_right_view(View(Column.TASKS), _STORE).focus is Column.DETAIL


class TestHOnTheEmptyTasks:
    def test_it_gives_the_focus_back_to_the_task_lists(self) -> None:
        assert moved_left_view(_EMPTY, _STORE).focus is Column.LISTS


class TestTheOtherKeysOnTheEmptyTasks:
    def test_j_does_nothing(self) -> None:
        assert moved_down_view(_EMPTY, _STORE) == _EMPTY

    def test_k_does_nothing(self) -> None:
        assert moved_up_view(_EMPTY, _STORE) == _EMPTY

    def test_capital_j_moves_and_saves_nothing(self) -> None:
        assert move_selected_down(_EMPTY, _STORE, _refused) == Arrangement(_EMPTY, _STORE)

    def test_capital_k_moves_and_saves_nothing(self) -> None:
        assert move_selected_up(_EMPTY, _STORE, _refused) == Arrangement(_EMPTY, _STORE)

    def test_x_marks_and_saves_nothing(self) -> None:
        assert toggle_selected_task(_EMPTY, _STORE, _refused, AfterDone.FOLLOW) == Arrangement(
            _EMPTY, _STORE
        )
