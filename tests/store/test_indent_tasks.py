"""A task of a store made a subtask, or a top-level task again: one task, nothing else."""

import pytest

from punchlist.store import (
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    with_indented_task,
    with_outdented_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, hidden, ())


# The tuple of the first task list is c, h, b1, b, a; its rows are a, b, b1, c, h being hidden. The
# second task list holds x and y. The first has a base, as a pull leaves it.
_FIRST = (
    _task("c", "30"),
    _task("h", "25", hidden=True),
    _task("b1", "10", "b"),
    _task("b", "20"),
    _task("a", "10"),
)
_STORE = Store(
    (
        pulled_store(Store(), Store((StoredList(TaskList("l1", "One", ""), _FIRST),))).lists[0],
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1"), _task("y", "2"))),
    )
)
_A, _B, _B1, _C = 0, 1, 2, 3


def _parents(store: Store, index: int) -> dict[str, str | None]:
    """The parent of each task of the task list at `index`, by id."""
    return {task.id: task.parent for task in store.lists[index].tasks}


class TestAnIndentedTask:
    def test_the_task_of_the_row_takes_the_task_above_as_its_parent(self) -> None:
        assert _parents(with_indented_task(_STORE, 0, _C), 0)["c"] == "b"

    def test_the_other_tasks_keep_their_parents(self) -> None:
        parents = _parents(with_indented_task(_STORE, 0, _C), 0)
        assert parents == {"c": "b", "h": None, "b1": "b", "b": None, "a": None}

    def test_the_order_of_the_tuple_stays(self) -> None:
        tasks = with_indented_task(_STORE, 0, _C).lists[0].tasks
        assert [task.id for task in tasks] == ["c", "h", "b1", "b", "a"]

    def test_the_task_list_in_the_second_place_is_reached(self) -> None:
        assert _parents(with_indented_task(_STORE, 1, 1), 1) == {"x": None, "y": "x"}

    def test_the_other_task_list_is_as_it_was(self) -> None:
        assert with_indented_task(_STORE, 0, _C).lists[1] == _STORE.lists[1]

    def test_the_base_is_kept(self) -> None:
        assert with_indented_task(_STORE, 0, _C).lists[0].base == _STORE.lists[0].base

    def test_the_task_counts_one_change(self) -> None:
        assert local_change_count(with_indented_task(_STORE, 0, _C)) == 1

    def test_the_first_task_gives_the_very_store(self) -> None:
        assert with_indented_task(_STORE, 0, _A) is _STORE

    def test_a_subtask_gives_the_very_store(self) -> None:
        assert with_indented_task(_STORE, 0, _B1) is _STORE

    def test_a_task_list_that_is_not_there_gives_the_very_store(self) -> None:
        assert with_indented_task(_STORE, 2, 1) is _STORE

    def test_a_row_that_is_not_there_gives_the_very_store(self) -> None:
        assert with_indented_task(_STORE, 0, 9) is _STORE


class TestAnOutdentedTask:
    def test_the_subtask_of_the_row_loses_its_parent(self) -> None:
        assert _parents(with_outdented_task(_STORE, 0, _B1), 0)["b1"] is None

    def test_the_other_tasks_keep_their_parents(self) -> None:
        parents = _parents(with_outdented_task(_STORE, 0, _B1), 0)
        assert parents == {"c": None, "h": None, "b1": None, "b": None, "a": None}

    def test_the_other_task_list_is_as_it_was(self) -> None:
        assert with_outdented_task(_STORE, 0, _B1).lists[1] == _STORE.lists[1]

    def test_the_base_is_kept(self) -> None:
        assert with_outdented_task(_STORE, 0, _B1).lists[0].base == _STORE.lists[0].base

    def test_the_task_counts_one_change(self) -> None:
        assert local_change_count(with_outdented_task(_STORE, 0, _B1)) == 1

    def test_a_top_level_task_gives_the_very_store(self) -> None:
        assert with_outdented_task(_STORE, 0, _C) is _STORE

    def test_a_task_list_that_is_not_there_gives_the_very_store(self) -> None:
        assert with_outdented_task(_STORE, 2, 1) is _STORE

    def test_a_row_that_is_not_there_gives_the_very_store(self) -> None:
        assert with_outdented_task(_STORE, 0, 9) is _STORE
