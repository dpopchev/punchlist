"""> and < of the view with the focus on the tasks: a task a subtask, or a top-level task again."""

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
    indent_selected_task,
    outdent_selected_task,
)

pytestmark = pytest.mark.command


def _task(id: str, position: str, parent: str | None = None) -> Task:
    """An invented task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


# Drawn in the first task list: a, b, b1, b2, c (rows 0 to 4); in the second: x, y.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "One", ""),
            (
                _task("a", "1"),
                _task("b", "2"),
                _task("b1", "1", "b"),
                _task("b2", "2", "b"),
                _task("c", "3"),
            ),
        ),
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1"), _task("y", "2"))),
    )
)
_A, _B, _B1, _B2, _C = 0, 1, 2, 3, 4


def _tasks(row: int, list_selected: int = 0, field: DetailField = DetailField.TITLE) -> View:
    """The view with the focus on the tasks, the task list and the row selected."""
    return View(Column.TASKS, list_selected, row, field)


def _rows(store: Store, list_index: int = 0) -> list[tuple[str, str | None]]:
    """The id and the parent of each task of one task list, in the order of the rows."""
    return [(task.id, task.parent) for task in outline_tasks(store.lists[list_index].tasks)]


def _refused(store: Store) -> None:
    """A save that must not be called."""
    raise AssertionError("nothing is to be saved")


def _full(store: Store) -> None:
    """A save that fails: the disk is full."""
    raise OSError("disk full")


class TestGreaterThanOnTheTasks:
    @pytest.fixture
    def saved(self) -> list[Store]:
        return []

    def test_the_task_is_the_last_subtask_of_the_task_above_it(self, saved: list[Store]) -> None:
        arranged = indent_selected_task(_tasks(_C), _STORE, saved.append)
        assert _rows(arranged.store)[-1] == ("c", "b")

    def test_the_selection_follows_the_task(self, saved: list[Store]) -> None:
        assert indent_selected_task(_tasks(_C), _STORE, saved.append).view.task_selected == _C

    def test_the_store_is_saved_once_whole(self, saved: list[Store]) -> None:
        arranged = indent_selected_task(_tasks(_C), _STORE, saved.append)
        assert saved == [arranged.store]

    def test_the_focus_the_task_list_and_the_field_of_the_detail_are_kept(
        self, saved: list[Store]
    ) -> None:
        view = _tasks(_C, 0, DetailField.DUE)
        assert indent_selected_task(view, _STORE, saved.append).view == view

    def test_the_second_task_list_is_reached(self, saved: list[Store]) -> None:
        arranged = indent_selected_task(_tasks(1, 1), _STORE, saved.append)
        assert _rows(arranged.store, 1) == [("x", None), ("y", "x")]

    @pytest.mark.parametrize("row", [_A, _B, _B1], ids=["first", "with-subtasks", "subtask"])
    def test_a_task_that_cannot_be_a_subtask_changes_nothing(self, row: int) -> None:
        assert indent_selected_task(_tasks(row), _STORE, _refused) == Arrangement(
            _tasks(row), _STORE
        )

    def test_a_row_that_is_not_there_changes_nothing(self) -> None:
        assert indent_selected_task(_tasks(9), _STORE, _refused) == Arrangement(_tasks(9), _STORE)

    def test_a_task_list_that_shows_no_task_changes_nothing(self) -> None:
        store = Store((StoredList(TaskList("l", "L", ""), ()),))
        assert indent_selected_task(_tasks(0), store, _refused) == Arrangement(_tasks(0), store)

    def test_no_task_list_changes_nothing(self) -> None:
        assert indent_selected_task(_tasks(0), Store(), _refused) == Arrangement(_tasks(0), Store())

    @pytest.mark.parametrize("focus", [Column.LISTS, Column.DETAIL])
    def test_the_focus_elsewhere_changes_nothing(self, focus: Column) -> None:
        view = View(focus, 0, _C)
        assert indent_selected_task(view, _STORE, _refused) == Arrangement(view, _STORE)

    def test_a_save_that_fails_raises_what_it_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            indent_selected_task(_tasks(_C), _STORE, _full)


class TestLessThanOnTheTasks:
    @pytest.fixture
    def saved(self) -> list[Store]:
        return []

    def test_the_subtask_is_a_top_level_task_below_its_former_parent(
        self, saved: list[Store]
    ) -> None:
        arranged = outdent_selected_task(_tasks(_B1), _STORE, saved.append)
        assert _rows(arranged.store) == [
            ("a", None),
            ("b", None),
            ("b2", "b"),
            ("b1", None),
            ("c", None),
        ]

    def test_the_selection_follows_the_task_to_its_new_row(self, saved: list[Store]) -> None:
        assert outdent_selected_task(_tasks(_B1), _STORE, saved.append).view.task_selected == _B2

    def test_the_store_is_saved_once_whole(self, saved: list[Store]) -> None:
        arranged = outdent_selected_task(_tasks(_B1), _STORE, saved.append)
        assert saved == [arranged.store]

    def test_the_focus_the_task_list_and_the_field_of_the_detail_are_kept(
        self, saved: list[Store]
    ) -> None:
        view = _tasks(_B1, 0, DetailField.NOTES)
        assert outdent_selected_task(view, _STORE, saved.append).view.field_selected == (
            DetailField.NOTES
        )

    @pytest.mark.parametrize("row", [_A, _B, _C], ids=["first", "with-subtasks", "last"])
    def test_a_top_level_task_changes_nothing(self, row: int) -> None:
        assert outdent_selected_task(_tasks(row), _STORE, _refused) == Arrangement(
            _tasks(row), _STORE
        )

    def test_a_row_that_is_not_there_changes_nothing(self) -> None:
        assert outdent_selected_task(_tasks(9), _STORE, _refused) == Arrangement(_tasks(9), _STORE)

    @pytest.mark.parametrize("focus", [Column.LISTS, Column.DETAIL])
    def test_the_focus_elsewhere_changes_nothing(self, focus: Column) -> None:
        view = View(focus, 0, _B1)
        assert outdent_selected_task(view, _STORE, _refused) == Arrangement(view, _STORE)

    def test_a_save_that_fails_raises_what_it_raises(self) -> None:
        with pytest.raises(OSError, match="disk full"):
            outdent_selected_task(_tasks(_B1), _STORE, _full)
