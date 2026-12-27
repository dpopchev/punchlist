"""J and K of the view with the focus on the tasks: the selected task one place down or up."""

import pytest

from punchlist.detail import DetailField
from punchlist.outline import outline_tasks
from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Arrangement,
    Column,
    View,
    move_selected_down,
    move_selected_up,
)

pytestmark = pytest.mark.command


def _task(id: str, position: str, parent: str | None = None) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


# Drawn in the first task list: a, a1, a2, b, c (rows 0 to 4); in the second: x, y, y1.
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
        StoredList(
            TaskList("l2", "Two", ""), (_task("x", "1"), _task("y", "2"), _task("y1", "1", "y"))
        ),
    )
)


def _tasks(row: int, list_selected: int = 0, field: DetailField = DetailField.TITLE) -> View:
    """The view with the focus on the tasks, the task list and the row selected."""
    return View(Column.TASKS, list_selected, row, field)


def _drawn(store: Store, list_index: int = 0) -> list[str]:
    """The ids of the tasks of one task list in the order of the rows of the outline."""
    return [task.id for task in outline_tasks(store.lists[list_index].tasks)]


def _refused(store: Store) -> None:
    """A save that must not be called."""
    raise AssertionError("nothing is to be saved")


def _full(store: Store) -> None:
    """A save that fails: the disk is full."""
    raise OSError("disk full")


class TestJOnTheTasks:
    @pytest.fixture
    def saved(self) -> list[Store]:
        return []

    def test_the_store_has_the_task_below_its_next_sibling_with_its_subtasks(
        self, saved: list[Store]
    ) -> None:
        arranged = move_selected_down(_tasks(0), _STORE, saved.append)
        assert _drawn(arranged.store) == ["b", "a", "a1", "a2", "c"]

    def test_the_selection_follows_the_task(self, saved: list[Store]) -> None:
        assert move_selected_down(_tasks(0), _STORE, saved.append).view.task_selected == 1

    def test_the_selection_lands_below_the_subtasks_of_the_next_sibling(
        self, saved: list[Store]
    ) -> None:
        arranged = move_selected_down(_tasks(0, 1), _STORE, saved.append)
        assert arranged.view.task_selected == 2

    def test_a_subtask_goes_below_the_next_subtask(self, saved: list[Store]) -> None:
        arranged = move_selected_down(_tasks(1), _STORE, saved.append)
        assert (_drawn(arranged.store), arranged.view.task_selected) == (
            ["a", "a2", "a1", "b", "c"],
            2,
        )

    def test_the_focus_the_task_list_and_the_field_of_the_detail_are_kept(
        self, saved: list[Store]
    ) -> None:
        arranged = move_selected_down(_tasks(0, 0, DetailField.DUE), _STORE, saved.append)
        assert (
            arranged.view.focus,
            arranged.view.list_selected,
            arranged.view.field_selected,
        ) == (
            Column.TASKS,
            0,
            DetailField.DUE,
        )

    def test_the_whole_store_is_saved_once(self, saved: list[Store]) -> None:
        arranged = move_selected_down(_tasks(0), _STORE, saved.append)
        assert saved == [arranged.store]

    def test_the_other_task_list_is_saved_as_it_was(self, saved: list[Store]) -> None:
        move_selected_down(_tasks(0), _STORE, saved.append)
        assert [each.lists[1] for each in saved] == [_STORE.lists[1]]


class TestKOnTheTasks:
    @pytest.fixture
    def saved(self) -> list[Store]:
        return []

    def test_the_store_has_the_task_above_its_previous_sibling_with_its_subtasks(
        self, saved: list[Store]
    ) -> None:
        arranged = move_selected_up(_tasks(3), _STORE, saved.append)
        assert _drawn(arranged.store) == ["b", "a", "a1", "a2", "c"]

    def test_the_selection_lands_above_the_subtasks_of_the_previous_sibling(
        self, saved: list[Store]
    ) -> None:
        assert move_selected_up(_tasks(3), _STORE, saved.append).view.task_selected == 0

    def test_the_selection_follows_a_task_that_goes_one_row_up(self, saved: list[Store]) -> None:
        assert move_selected_up(_tasks(4), _STORE, saved.append).view.task_selected == 3

    def test_a_subtask_goes_above_the_previous_subtask(self, saved: list[Store]) -> None:
        arranged = move_selected_up(_tasks(2), _STORE, saved.append)
        assert (_drawn(arranged.store), arranged.view.task_selected) == (
            ["a", "a2", "a1", "b", "c"],
            1,
        )

    def test_the_whole_store_is_saved_once(self, saved: list[Store]) -> None:
        arranged = move_selected_up(_tasks(4), _STORE, saved.append)
        assert saved == [arranged.store]


class TestNothingToMove:
    def test_j_on_the_last_task_changes_nothing(self) -> None:
        view = _tasks(4)
        assert move_selected_down(view, _STORE, _refused) == Arrangement(view, _STORE)

    def test_k_on_the_first_task_changes_nothing(self) -> None:
        assert move_selected_up(_tasks(0), _STORE, _refused) == Arrangement(_tasks(0), _STORE)

    def test_j_on_the_last_subtask_changes_nothing(self) -> None:
        view = _tasks(2)
        assert move_selected_down(view, _STORE, _refused) == Arrangement(view, _STORE)

    def test_k_on_the_first_subtask_changes_nothing(self) -> None:
        view = _tasks(1)
        assert move_selected_up(view, _STORE, _refused) == Arrangement(view, _STORE)

    def test_j_with_no_task_changes_nothing(self) -> None:
        store = Store((StoredList(TaskList("l", "L", ""), ()),))
        assert move_selected_down(_tasks(0), store, _refused) == Arrangement(_tasks(0), store)

    def test_k_with_no_task_list_changes_nothing(self) -> None:
        assert move_selected_up(_tasks(0), Store(), _refused) == Arrangement(_tasks(0), Store())


class TestTheFocusIsOnTheDetail:
    def test_j_on_the_detail_changes_nothing(self) -> None:
        view = View(Column.DETAIL, 0, 0)
        assert move_selected_down(view, _STORE, _refused) == Arrangement(view, _STORE)

    def test_k_on_the_detail_changes_nothing(self) -> None:
        view = View(Column.DETAIL, 0, 3)
        assert move_selected_up(view, _STORE, _refused) == Arrangement(view, _STORE)


class TestTheFocusIsOnTheTaskLists:
    def test_j_moves_the_task_list_and_no_task(self) -> None:
        arranged = move_selected_down(View(), _STORE, lambda store: None)
        assert [stored.tasks for stored in arranged.store.lists] == [
            _STORE.lists[1].tasks,
            _STORE.lists[0].tasks,
        ]

    def test_k_moves_the_task_list_and_the_selection_follows_it(self) -> None:
        arranged = move_selected_up(View(list_selected=1), _STORE, lambda store: None)
        assert arranged.view.list_selected == 0


class TestASaveThatFails:
    def test_j_raises_what_the_save_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            move_selected_down(_tasks(0), _STORE, _full)

    def test_k_raises_what_the_save_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            move_selected_up(_tasks(3), _STORE, _full)
