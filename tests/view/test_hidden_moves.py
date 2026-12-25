"""J and K of the view over a task list with hidden tasks: one press moves a task one row."""

import pytest

from punchlist.store import Store, StoredList
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import (
    Arrangement,
    Column,
    View,
    frame_titles,
    move_selected_down,
    move_selected_up,
)

pytestmark = pytest.mark.command


def _task(id: str, position: str, *, hidden: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, position, hidden, ())


# The rows of the first task list are a and c, a hidden b between them; the second holds b alone.
_STORE = Store(
    (
        StoredList(
            TaskList("l1", "One", ""),
            (_task("a", "1"), _task("b", "2", hidden=True), _task("c", "3")),
        ),
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1", hidden=True),)),
    )
)


def _position(store: Store, id: str) -> str:
    """The position of the task with that id in the first task list."""
    return next(task.position for task in store.lists[0].tasks if task.id == id)


def _tasks(row: int, list_selected: int = 0) -> View:
    """The view with the focus on the tasks, the task list and the row selected."""
    return View(Column.TASKS, list_selected, row)


def _down(row: int, saved: list[Store]) -> Arrangement:
    """The arrangement after J on the row, the saves appended to `saved`."""
    return move_selected_down(_tasks(row), _STORE, saved.append)


def _up(row: int, saved: list[Store]) -> Arrangement:
    """The arrangement after K on the row, the saves appended to `saved`."""
    return move_selected_up(_tasks(row), _STORE, saved.append)


class TestJOverAHiddenTask:
    @pytest.fixture
    def saved(self) -> list[Store]:
        return []

    def test_the_task_moves_one_row_past_the_hidden_one(self, saved: list[Store]) -> None:
        assert _down(0, saved).view.task_selected == 1

    def test_the_selected_task_after_the_move_is_the_one_moved(self, saved: list[Store]) -> None:
        arranged = _down(0, saved)
        assert frame_titles(arranged.view, arranged.store).bottom == "a"

    def test_the_hidden_task_keeps_its_position_in_the_saved_store(
        self, saved: list[Store]
    ) -> None:
        _down(0, saved)
        assert _position(saved[-1], "b") == "2"

    def test_the_move_is_saved_once(self, saved: list[Store]) -> None:
        _down(0, saved)
        assert len(saved) == 1

    def test_the_last_shown_row_saves_nothing(self, saved: list[Store]) -> None:
        _down(1, saved)
        assert saved == []


class TestKOverAHiddenTask:
    @pytest.fixture
    def saved(self) -> list[Store]:
        return []

    def test_the_task_moves_one_row_past_the_hidden_one(self, saved: list[Store]) -> None:
        assert _up(1, saved).view.task_selected == 0

    def test_the_selected_task_after_the_move_is_the_one_moved(self, saved: list[Store]) -> None:
        arranged = _up(1, saved)
        assert frame_titles(arranged.view, arranged.store).bottom == "c"

    def test_the_hidden_task_keeps_its_position_in_the_saved_store(
        self, saved: list[Store]
    ) -> None:
        _up(1, saved)
        assert _position(saved[-1], "b") == "2"

    def test_the_first_row_saves_nothing(self, saved: list[Store]) -> None:
        _up(0, saved)
        assert saved == []


class TestATaskListOfHiddenTasksAlone:
    def test_j_saves_nothing(self) -> None:
        saved: list[Store] = []
        move_selected_down(_tasks(0, 1), _STORE, saved.append)
        assert saved == []

    def test_k_saves_nothing(self) -> None:
        saved: list[Store] = []
        move_selected_up(_tasks(0, 1), _STORE, saved.append)
        assert saved == []
