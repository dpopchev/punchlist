"""The plan of a push of the task lists changed here: a task list made here and its tasks, a task
list renamed and a task list deleted, and the refusal of the deletion of the default task list."""

from collections.abc import Sequence
from dataclasses import replace

import pytest

from punchlist.push import (
    DeleteList,
    InsertList,
    InsertTask,
    Operation,
    PatchList,
    PatchTask,
    PushPlan,
    default_list_refusal,
    operation_line,
    push_plan,
    with_given_list_id,
)
from punchlist.store import (
    RemovedList,
    Store,
    StoredList,
    pulled_store,
    with_added_list,
    with_added_task,
    with_indented_task,
    with_removed_list,
    with_retitled_list,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_PULLED = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), (_task("a", "Alpha", "10"),)),
            StoredList(TaskList("l2", "Later", ""), (_task("b", "Bravo", "10"),)),
            StoredList(
                TaskList("l3", "Old", ""), (_task("c", "Charlie", "10"), _task("d", "Delta", "20"))
            ),
        )
    ),
)


def _fresh(store: Store = _PULLED) -> Store:
    """The store with the task list Fresh made below Errands, holding Golf and its subtask
    Hotel, each made the way the view makes it."""
    store = with_added_list(store, 0, title="Fresh", list_id="local-fresh", below=True)
    store = with_added_task(store, 1, 0, title="Golf", task_id="local-golf", below=True)
    store = with_added_task(store, 1, 0, title="Hotel", task_id="local-hotel", below=True)
    return with_indented_task(store, 1, 1)


def _lines(plan: PushPlan) -> list[str]:
    """The line of each operation of the plan, in order."""
    return [operation_line(operation) for operation in plan.operations]


def _insert_at(operations: Sequence[Operation], index: int) -> InsertTask:
    """The operation at that place, which is the insert of a task."""
    operation = operations[index]
    if not isinstance(operation, InsertTask):
        raise TypeError(f"not an insert of a task: {operation}")
    return operation


def _patch_at(operations: Sequence[Operation], index: int) -> PatchTask:
    """The operation at that place, which is the patch of a task."""
    operation = operations[index]
    if not isinstance(operation, PatchTask):
        raise TypeError(f"not a patch of a task: {operation}")
    return operation


class TestATaskListMadeHereWithItsTasks:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(_fresh())

    def test_the_task_list_is_made_before_its_tasks_and_a_parent_before_its_subtask(
        self, plan: PushPlan
    ) -> None:
        assert _lines(plan) == ["+ Fresh (task list)", "+ Golf (Fresh)", "+ Hotel (Fresh)"]

    def test_the_insert_of_the_task_list_holds_it_as_the_store_does(self, plan: PushPlan) -> None:
        assert plan.operations[0] == InsertList(TaskList("local-fresh", "Fresh", ""))

    def test_its_tasks_are_planned_under_the_id_made_here(self, plan: PushPlan) -> None:
        assert [_insert_at(plan.operations, i).list_id for i in (1, 2)] == [
            "local-fresh",
            "local-fresh",
        ]

    def test_the_subtask_names_its_parent_by_the_id_made_here(self, plan: PushPlan) -> None:
        assert _insert_at(plan.operations, 2).task.parent == "local-golf"

    def test_no_move_is_refused(self, plan: PushPlan) -> None:
        assert plan.refused == ()

    def test_a_task_list_made_here_with_no_task_is_its_insert_alone(self) -> None:
        store = with_added_list(_PULLED, 0, title="Fresh", list_id="local-fresh", below=True)
        assert push_plan(store) == PushPlan((InsertList(TaskList("local-fresh", "Fresh", "")),))


class TestTheIdGoogleMadeForATaskListGivenToTheOperationsAfter:
    @pytest.fixture
    def given(self) -> tuple[Operation, ...]:
        return with_given_list_id(push_plan(_fresh()).operations[1:], "local-fresh", "g-list")

    def test_the_tasks_of_the_task_list_are_made_in_the_task_list_google_made(
        self, given: tuple[Operation, ...]
    ) -> None:
        assert [_insert_at(given, i).list_id for i in (0, 1)] == ["g-list", "g-list"]

    def test_the_operations_of_another_task_list_are_as_they_were(self) -> None:
        store = with_retitled_task(_fresh(), 0, 0, "Alpha now")
        operations = push_plan(store).operations
        assert with_given_list_id(operations, "local-fresh", "g-list")[0] == operations[0]


class TestATaskListRenamedHere:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(with_retitled_task(with_retitled_list(_PULLED, 1, "Later on"), 1, 0, "B"))

    def test_its_title_is_sent_before_its_tasks(self, plan: PushPlan) -> None:
        assert _lines(plan) == ["~ Later on (task list)", "~ B (Later on)"]

    def test_the_patch_holds_its_id_its_title_and_the_title_of_the_last_pull(
        self, plan: PushPlan
    ) -> None:
        assert plan.operations[0] == PatchList("l2", "Later on", "Later")

    def test_its_tasks_are_patched_in_it(self, plan: PushPlan) -> None:
        assert _patch_at(plan.operations, 1).list_id == "l2"

    def test_a_task_list_renamed_back_sends_nothing(self) -> None:
        store = with_retitled_list(with_retitled_list(_PULLED, 1, "Later on"), 1, "Later")
        assert push_plan(store) == PushPlan(())


class TestATaskListDeletedHere:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(with_removed_list(_PULLED, 2))

    def test_it_is_one_delete_whatever_the_tasks_it_held(self, plan: PushPlan) -> None:
        gone = RemovedList("l3", 2, "Old", ("Charlie", "Delta"), _PULLED.lists[2].base)
        assert plan.operations == (DeleteList(gone),)

    def test_its_line_is_the_line_of_the_task_list_deleted(self, plan: PushPlan) -> None:
        assert _lines(plan) == ["- Old (task list)"]

    def test_a_task_list_made_here_and_then_deleted_sends_nothing(self) -> None:
        store = with_removed_list(_fresh(), 1)
        assert push_plan(store) == PushPlan(())


class TestEveryKindOfChangeAtOnce:
    def test_the_task_lists_come_in_the_order_of_the_store_and_those_deleted_last(self) -> None:
        store = with_removed_list(with_retitled_list(_fresh(), 2, "Later on"), 3)
        store = with_retitled_task(store, 0, 0, "Alpha now")
        assert _lines(push_plan(store)) == [
            "~ Alpha now (Errands)",
            "+ Fresh (task list)",
            "+ Golf (Fresh)",
            "+ Hotel (Fresh)",
            "~ Later on (task list)",
            "- Old (task list)",
        ]

    def test_two_task_lists_deleted_come_in_the_order_they_were_deleted(self) -> None:
        store = with_removed_list(with_removed_list(_PULLED, 2), 1)
        assert _lines(push_plan(store)) == ["- Old (task list)", "- Later (task list)"]


class TestTheRefusalOfTheDefaultTaskList:
    def test_a_store_that_deletes_no_task_list_is_not_refused(self) -> None:
        assert default_list_refusal(_fresh(), "l1") is None

    def test_a_task_list_deleted_that_is_not_the_default_is_not_refused(self) -> None:
        assert default_list_refusal(with_removed_list(_PULLED, 2), "l1") is None

    def test_the_default_task_list_deleted_is_refused_in_one_line_that_names_it(self) -> None:
        assert default_list_refusal(with_removed_list(_PULLED, 0), "l1") == (
            "Nothing pushed: the default task list of Google cannot be deleted: "
            "Errands (task list)."
        )

    def test_a_default_task_list_with_no_title_is_named_as_punch_status_names_it(self) -> None:
        store = replace(_PULLED, removed=(RemovedList("l1", 0, "", ()),))
        assert default_list_refusal(store, "l1") == (
            "Nothing pushed: the default task list of Google cannot be deleted: "
            "(no title) (task list)."
        )
