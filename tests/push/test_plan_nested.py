"""The plan of a push for a task made a subtask after a subtask of its own was deleted (B-0033):
the delete comes before the move, so that the task holds no subtask when it is made one."""

import pytest

from punchlist.push import DeleteTask, operation_line, push_plan
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_added_task,
    with_indented_task,
    with_moved_down_task,
    with_outdented_task,
    with_removed_task,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_PULLED = pulled_store(
    Store(),
    Store(
        (
            StoredList(
                TaskList("l1", "Errands", ""),
                (
                    _task("a", "Alpha", "10"),
                    _task("b", "Bravo", "20"),
                    _task("b1", "Bravo one", "10", "b"),
                    _task("b2", "Bravo two", "20", "b"),
                    _task("c", "Charlie", "30"),
                    _task("c1", "Charlie one", "10", "c"),
                ),
            ),
        )
    ),
)


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _removed(store: Store, task_id: str) -> Store:
    return with_removed_task(store, 0, _row(store, task_id))


def _indented(store: Store, task_id: str) -> Store:
    return with_indented_task(store, 0, _row(store, task_id))


def _sent(store: Store) -> list[str]:
    """The class name and the line of each operation of the plan, in order."""
    return [f"{type(each).__name__} {operation_line(each)}" for each in push_plan(store).operations]


class TestATaskMadeASubtaskAfterItsSubtasksWereDeleted:
    def test_each_delete_comes_before_its_move(self) -> None:
        store = _indented(_removed(_removed(_PULLED, "b1"), "b2"), "b")
        assert _sent(store) == [
            "DeleteTask - Bravo one (Errands)",
            "DeleteTask - Bravo two (Errands)",
            "MoveTask ~ Bravo (Errands)",
        ]

    def test_the_delete_comes_after_the_move_of_the_subtask_that_left(self) -> None:
        store = _removed(_PULLED, "b1")
        store = with_outdented_task(store, 0, _row(store, "b2"))
        assert _sent(_indented(store, "b")) == [
            "MoveTask ~ Bravo two (Errands)",
            "DeleteTask - Bravo one (Errands)",
            "MoveTask ~ Bravo (Errands)",
        ]

    def test_the_delete_comes_after_the_task_added_that_it_goes_under(self) -> None:
        store = with_added_task(
            _PULLED, 0, _row(_PULLED, "a"), title="Golf", task_id="local-golf", below=True
        )
        store = _indented(_removed(_removed(store, "b1"), "b2"), "b")
        assert _sent(store) == [
            "InsertTask + Golf (Errands)",
            "DeleteTask - Bravo one (Errands)",
            "DeleteTask - Bravo two (Errands)",
            "MoveTask ~ Bravo (Errands)",
        ]

    def test_a_patch_and_every_other_delete_stay_after_the_move(self) -> None:
        store = with_retitled_task(_PULLED, 0, 0, "Alpha now")
        store = _removed(_removed(_removed(store, "c1"), "b1"), "b2")
        assert _sent(_indented(store, "b")) == [
            "DeleteTask - Bravo one (Errands)",
            "DeleteTask - Bravo two (Errands)",
            "MoveTask ~ Bravo (Errands)",
            "PatchTask ~ Alpha now (Errands)",
            "DeleteTask - Charlie one (Errands)",
        ]


class TestASubtaskDeletedUnderATaskThatStaysAtTheTopLevel:
    def test_its_delete_stays_after_the_move_of_its_task(self) -> None:
        store = _removed(_PULLED, "b1")
        store = with_moved_down_task(store, 0, _row(store, "b"))
        assert isinstance(push_plan(store).operations[-1], DeleteTask)
