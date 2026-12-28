"""The plan of a push: the operations it sends in order, and the kinds of change it cannot send."""

from collections.abc import Callable

import pytest

from punchlist.push import (
    PatchTask,
    PushPlan,
    UnsentKind,
    operation_line,
    push_plan,
    unsent_refusal,
)
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_added_list,
    with_added_task,
    with_dated_task,
    with_indented_task,
    with_moved_down_task,
    with_noted_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, title: str, position: str, status: TaskStatus = TaskStatus.NEEDS_ACTION) -> Task:
    """An invented task."""
    return Task(id, title, "", status, None, None, "", None, position, False, ())


_ERRANDS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("c", "Charlie", "30"))
_LATER = (_task("f", "Foxtrot", "10"), _task("e", "Echo", "20", TaskStatus.COMPLETED))
_PULLED = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), _ERRANDS),
            StoredList(TaskList("l2", "Later", ""), _LATER),
        )
    ),
)


def _sendable() -> Store:
    """The pulled store after a title, notes, a due date and two statuses changed here."""
    store = with_retitled_task(_PULLED, 0, 0, "Alpha now")
    store = with_noted_task(store, 0, 1, "Call first")
    store = with_dated_task(store, 0, 2, "2027-01-15T00:00:00.000Z")
    store = with_toggled_task(store, 1, 0)
    return with_toggled_task(store, 1, 1)


def _ids(plan: PushPlan) -> list[str]:
    """The ids of the tasks the operations of the plan send, in order."""
    return [operation.task.id for operation in plan.operations]


class TestAStoreOfTasksChangedInTheirFields:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(_sendable())

    def test_each_changed_task_is_one_patch_in_the_order_of_punch_status(
        self, plan: PushPlan
    ) -> None:
        assert _ids(plan) == ["a", "b", "c", "f", "e"]

    def test_no_kind_is_left_unsent(self, plan: PushPlan) -> None:
        assert plan.unsent == ()

    def test_a_patch_names_its_task_list(self, plan: PushPlan) -> None:
        assert [operation.list_id for operation in plan.operations] == [
            "l1",
            "l1",
            "l1",
            "l2",
            "l2",
        ]

    def test_a_patch_holds_the_base_entry_of_its_task(self, plan: PushPlan) -> None:
        assert plan.operations[0].entry.title == "Alpha"

    def test_the_line_of_a_patch_is_the_line_of_punch_status(self, plan: PushPlan) -> None:
        assert operation_line(plan.operations[0]) == "~ Alpha now (Errands)"


class TestAStoreWithNothingToSend:
    def test_a_pulled_store_gives_an_empty_plan(self) -> None:
        assert push_plan(_PULLED) == PushPlan((), ())

    def test_a_store_never_pulled_gives_an_empty_plan(self) -> None:
        store = Store((StoredList(TaskList("l1", "Errands", ""), _ERRANDS),))
        assert push_plan(store) == PushPlan((), ())

    def test_a_change_given_back_gives_an_empty_plan(self) -> None:
        store = with_retitled_task(with_retitled_task(_PULLED, 0, 0, "Alpha now"), 0, 0, "Alpha")
        assert push_plan(store) == PushPlan((), ())


_KINDS: dict[UnsentKind, Callable[[Store], Store]] = {
    UnsentKind.TASK_ADDED: lambda store: with_added_task(
        store, 0, 0, title="Golf", task_id="local-golf", below=True
    ),
    UnsentKind.TASK_DELETED: lambda store: with_removed_task(store, 0, 2),
    UnsentKind.TASK_MOVED: lambda store: with_moved_down_task(store, 0, 0),
    UnsentKind.TASK_NESTED: lambda store: with_indented_task(store, 0, 1),
    UnsentKind.LIST_ADDED: lambda store: with_added_list(
        store, 0, title="Fresh", list_id="local-fresh", below=True
    ),
    UnsentKind.LIST_RENAMED: lambda store: with_retitled_list(store, 0, "Errands now"),
    UnsentKind.LIST_DELETED: lambda store: with_removed_list(store, 1),
}


class TestAChangeOfAKindNotBuiltYet:
    @pytest.mark.parametrize("kind", list(_KINDS))
    def test_it_is_named_as_its_kind(self, kind: UnsentKind) -> None:
        assert push_plan(_KINDS[kind](_PULLED)).unsent == (kind,)

    def test_a_task_retitled_and_moved_is_a_task_moved_and_no_patch(self) -> None:
        store = with_moved_down_task(with_retitled_task(_PULLED, 0, 0, "Alpha now"), 0, 0)
        assert push_plan(store) == PushPlan((), (UnsentKind.TASK_MOVED,))

    def test_a_task_made_a_subtask_is_not_also_a_task_moved(self) -> None:
        assert push_plan(with_indented_task(_PULLED, 0, 1)).unsent == (UnsentKind.TASK_NESTED,)

    def test_a_task_list_made_here_with_a_task_names_both_kinds(self) -> None:
        store = with_added_list(_PULLED, 0, title="Fresh", list_id="local-fresh", below=True)
        store = with_added_task(store, 1, 0, title="Golf", task_id="local-golf", below=True)
        assert push_plan(store).unsent == (UnsentKind.TASK_ADDED, UnsentKind.LIST_ADDED)

    def test_the_kinds_come_once_each_in_their_order(self) -> None:
        store = with_removed_task(with_removed_task(_PULLED, 0, 2), 0, 1)
        store = with_added_task(store, 1, 0, title="Golf", task_id="local-golf", below=True)
        assert push_plan(store).unsent == (UnsentKind.TASK_ADDED, UnsentKind.TASK_DELETED)


def _plan(*kinds: UnsentKind) -> PushPlan:
    """A plan with no operation that holds those kinds."""
    return PushPlan((), kinds)


class TestTheRefusalOfTheKindsNotBuiltYet:
    def test_a_plan_with_none_is_not_refused(self) -> None:
        assert unsent_refusal(push_plan(_sendable())) is None

    def test_one_kind_is_named_alone(self) -> None:
        assert unsent_refusal(_plan(UnsentKind.TASK_ADDED)) == (
            "Nothing pushed: sending a task added is not built yet."
        )

    def test_two_kinds_are_named_with_and(self) -> None:
        assert unsent_refusal(_plan(UnsentKind.TASK_ADDED, UnsentKind.TASK_MOVED)) == (
            "Nothing pushed: sending a task added and a task moved is not built yet."
        )

    def test_three_kinds_are_named_with_commas_and_and(self) -> None:
        plan = _plan(UnsentKind.TASK_DELETED, UnsentKind.LIST_RENAMED, UnsentKind.LIST_DELETED)
        assert unsent_refusal(plan) == (
            "Nothing pushed: sending a task deleted, a task list renamed and a task list deleted "
            "is not built yet."
        )


class TestThePatchOfOneTask:
    def test_it_is_built_of_the_task_list_the_task_and_its_entry(self) -> None:
        store = _sendable()
        entry = based_tasks(_LATER)[0]
        assert push_plan(store).operations[3] == PatchTask(
            "l2", "Later", store.lists[1].tasks[0], entry
        )
