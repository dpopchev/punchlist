"""The plan of a push: the operations it sends in order, and the kinds of change it cannot send."""

from collections.abc import Callable, Sequence
from dataclasses import replace

import pytest

from punchlist.push import (
    DeleteTask,
    InsertTask,
    Operation,
    PatchTask,
    PushPlan,
    UnsentKind,
    operation_line,
    push_plan,
    unsent_refusal,
    with_given_id,
)
from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    with_added_list,
    with_added_task,
    with_dated_task,
    with_indented_task,
    with_inserted_task,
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
    return [
        operation.entry.id if isinstance(operation, DeleteTask) else operation.task.id
        for operation in plan.operations
    ]


def _patch(plan: PushPlan, index: int) -> PatchTask:
    """The operation at that place, which is a patch."""
    operation = plan.operations[index]
    if not isinstance(operation, PatchTask):
        raise TypeError(f"not a patch: {operation}")
    return operation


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
        assert _patch(plan, 0).entry.title == "Alpha"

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

    def test_a_task_list_made_here_with_a_task_is_that_kind_alone_and_sends_no_insert(self) -> None:
        store = with_added_list(_PULLED, 0, title="Fresh", list_id="local-fresh", below=True)
        store = with_added_task(store, 1, 0, title="Golf", task_id="local-golf", below=True)
        assert push_plan(store) == PushPlan((), (UnsentKind.LIST_ADDED,))

    def test_the_kinds_come_once_each_in_their_order(self) -> None:
        store = with_moved_down_task(_PULLED, 0, 0)
        store = with_removed_list(with_retitled_list(store, 0, "Errands now"), 1)
        assert push_plan(store).unsent == (
            UnsentKind.TASK_MOVED,
            UnsentKind.LIST_RENAMED,
            UnsentKind.LIST_DELETED,
        )

    def test_a_task_added_and_a_task_deleted_are_no_kind_not_built_yet(self) -> None:
        store = with_added_task(
            with_removed_task(_PULLED, 0, 2), 0, 0, title="Golf", task_id="local-golf", below=True
        )
        assert push_plan(store).unsent == ()


def _plan(*kinds: UnsentKind) -> PushPlan:
    """A plan with no operation that holds those kinds."""
    return PushPlan((), kinds)


class TestTheRefusalOfTheKindsNotBuiltYet:
    def test_a_plan_with_none_is_not_refused(self) -> None:
        assert unsent_refusal(push_plan(_sendable())) is None

    def test_one_kind_is_named_alone(self) -> None:
        assert unsent_refusal(_plan(UnsentKind.TASK_MOVED)) == (
            "Nothing pushed: sending a task moved is not built yet."
        )

    def test_two_kinds_are_named_with_and(self) -> None:
        assert unsent_refusal(_plan(UnsentKind.TASK_MOVED, UnsentKind.TASK_NESTED)) == (
            "Nothing pushed: sending a task moved and a task made a subtask or a top-level task "
            "again is not built yet."
        )

    def test_three_kinds_are_named_with_commas_and_and(self) -> None:
        plan = _plan(UnsentKind.TASK_MOVED, UnsentKind.LIST_RENAMED, UnsentKind.LIST_DELETED)
        assert unsent_refusal(plan) == (
            "Nothing pushed: sending a task moved, a task list renamed and a task list deleted "
            "is not built yet."
        )


class TestThePatchOfOneTask:
    def test_it_is_built_of_the_task_list_the_task_and_its_entry(self) -> None:
        store = _sendable()
        entry = based_tasks(_LATER)[0]
        assert push_plan(store).operations[3] == PatchTask(
            "l2", "Later", store.lists[1].tasks[0], entry
        )


def _with_golf(store: Store, row: int = 0, *, below: bool = True) -> Store:
    """The store with a task `local-golf` added beside the row of the first task list."""
    return with_added_task(store, 0, row, title="Golf", task_id="local-golf", below=below)


def _with_hotel_under_golf(store: Store) -> Store:
    """The store with a task `local-hotel` added, then made a subtask of `local-golf` by the
    parent it names, which is how the view leaves a task added under a task added."""
    store = with_added_task(store, 0, 1, title="Hotel", task_id="local-hotel", below=True)
    tasks = tuple(
        replace(task, parent="local-golf") if task.id == "local-hotel" else task
        for task in store.lists[0].tasks
    )
    return replace(store, lists=(replace(store.lists[0], tasks=tasks), *store.lists[1:]))


def _insert_at(operations: Sequence[Operation], index: int) -> InsertTask:
    """The operation at that place, which is an insert."""
    operation = operations[index]
    if not isinstance(operation, InsertTask):
        raise TypeError(f"not an insert: {operation}")
    return operation


def _insert(plan: PushPlan, index: int) -> InsertTask:
    """The operation of the plan at that place, which is an insert."""
    return _insert_at(plan.operations, index)


class TestATaskAddedHere:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(_with_golf(_PULLED, 1))

    def test_it_is_one_insert(self, plan: PushPlan) -> None:
        assert _ids(plan) == ["local-golf"]

    def test_no_kind_is_left_unsent(self, plan: PushPlan) -> None:
        assert plan.unsent == ()

    def test_it_follows_the_sibling_above_it(self, plan: PushPlan) -> None:
        assert _insert(plan, 0).previous == "b"

    def test_its_line_is_the_line_of_a_task_added(self, plan: PushPlan) -> None:
        assert operation_line(plan.operations[0]) == "+ Golf (Errands)"

    def test_it_names_its_task_list(self, plan: PushPlan) -> None:
        assert _insert(plan, 0).list_id == "l1"


class TestTheSiblingAnAddedTaskFollows:
    def test_a_task_above_the_first_follows_no_task(self) -> None:
        assert _insert(push_plan(_with_golf(_PULLED, 0, below=False)), 0).previous is None

    def test_a_task_below_the_last_follows_the_last(self) -> None:
        assert _insert(push_plan(_with_golf(_PULLED, 2)), 0).previous == "c"

    def test_a_hidden_sibling_is_passed(self) -> None:
        hidden = replace(_ERRANDS[1], hidden=True)
        listed = StoredList(TaskList("l1", "Errands", ""), (_ERRANDS[0], hidden, _ERRANDS[2]))
        pulled = pulled_store(Store(), Store((listed,)))
        assert _insert(push_plan(_with_golf(pulled, 0)), 0).previous == "a"

    def test_a_task_added_in_an_empty_task_list_follows_no_task(self) -> None:
        pulled = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), ()),)))
        assert _insert(push_plan(_with_golf(pulled, 0)), 0).previous is None


class TestTasksAddedOneAfterTheOther:
    @pytest.fixture
    def plan(self) -> PushPlan:
        """Golf below Alpha, then Hotel below Golf, then India above Golf: by position the
        order is Alpha, India, Golf, Hotel, Bravo, Charlie."""
        store = _with_golf(_PULLED, 0)
        store = with_added_task(store, 0, 1, title="Hotel", task_id="local-hotel", below=True)
        return push_plan(
            with_added_task(store, 0, 1, title="India", task_id="local-india", below=False)
        )

    def test_they_are_sent_in_the_order_of_their_positions(self, plan: PushPlan) -> None:
        assert _ids(plan) == ["local-india", "local-golf", "local-hotel"]

    def test_each_follows_the_one_before_it_by_the_id_it_holds_here(self, plan: PushPlan) -> None:
        assert [_insert(plan, index).previous for index in range(3)] == [
            "a",
            "local-india",
            "local-golf",
        ]


class TestASubtaskAddedUnderATaskAddedHere:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(_with_hotel_under_golf(_with_golf(_PULLED, 0)))

    def test_the_parent_is_sent_before_its_subtask(self, plan: PushPlan) -> None:
        assert _ids(plan) == ["local-golf", "local-hotel"]

    def test_the_subtask_names_the_parent_by_the_id_made_here(self, plan: PushPlan) -> None:
        assert _insert(plan, 1).task.parent == "local-golf"

    def test_the_subtask_follows_no_sibling(self, plan: PushPlan) -> None:
        assert _insert(plan, 1).previous is None


class TestATaskDeletedHere:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(with_removed_task(_PULLED, 0, 1))

    def test_it_is_one_delete(self, plan: PushPlan) -> None:
        assert _ids(plan) == ["b"]

    def test_no_kind_is_left_unsent(self, plan: PushPlan) -> None:
        assert plan.unsent == ()

    def test_its_line_is_the_line_of_a_task_deleted(self, plan: PushPlan) -> None:
        assert operation_line(plan.operations[0]) == "- Bravo (Errands)"

    def test_it_holds_the_entry_of_the_task_and_its_task_list(self, plan: PushPlan) -> None:
        assert plan.operations[0] == DeleteTask("l1", "Errands", based_tasks(_ERRANDS)[1])


class TestATaskDeletedWithItsSubtasks:
    @pytest.fixture
    def plan(self) -> PushPlan:
        """Alpha with two subtasks, as a pull brings them, then Alpha deleted with its subtasks."""
        tasks = (
            _task("a", "Alpha", "10"),
            replace(_task("s1", "Sub one", "10"), parent="a"),
            replace(_task("s2", "Sub two", "20"), parent="a"),
        )
        pulled = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))
        return push_plan(with_removed_task(pulled, 0, 0))

    def test_each_task_is_one_delete_and_the_subtasks_come_before_their_parent(
        self, plan: PushPlan
    ) -> None:
        assert _ids(plan) == ["s1", "s2", "a"]

    def test_no_kind_is_left_unsent(self, plan: PushPlan) -> None:
        assert plan.unsent == ()


class TestTasksAddedChangedAndDeletedInTwoTaskLists:
    def test_they_come_task_list_by_task_list_each_added_changed_then_deleted(self) -> None:
        store = with_retitled_task(_PULLED, 0, 0, "Alpha now")
        store = with_removed_task(_with_golf(store, 1), 0, 3)
        plan = push_plan(with_retitled_task(store, 1, 0, "Foxtrot now"))
        assert [operation_line(operation) for operation in plan.operations] == [
            "+ Golf (Errands)",
            "~ Alpha now (Errands)",
            "- Charlie (Errands)",
            "~ Foxtrot now (Later)",
        ]


class TestAnAddedTaskThatFollowsAnAddedTaskAlreadySent:
    """The limit of a push that stopped between two tasks added one after the other, as it is.

    Golf and Hotel are added with positions of the kind the view makes, then Golf is sent and the
    store holds the task as Google made it, with the position Google gave and an entry. Hotel
    still holds its position made here, which sorts below that of Golf as text, so the plan names
    as the sibling Hotel follows the task above Golf, not Golf: Google would place Hotel before
    Golf. The test records what the plan gives, to show the limit; it is no wish.
    """

    @pytest.fixture
    def plan(self) -> PushPlan:
        tasks = (
            _task("a", "Alpha", "00000000000000000010"),
            _task("b", "Bravo", "00000000000000000020"),
        )
        pulled = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))
        store = with_added_task(pulled, 0, 0, title="Golf", task_id="local-golf", below=True)
        store = with_added_task(store, 0, 1, title="Hotel", task_id="local-hotel", below=True)
        made = replace(_task("g1", "Golf", "00000000000000000015"), updated="u")
        return push_plan(with_inserted_task(store, "l1", "local-golf", made))

    def test_only_the_second_task_is_left_to_send(self, plan: PushPlan) -> None:
        assert _ids(plan) == ["local-hotel"]

    def test_the_second_follows_the_task_above_the_first_not_the_first(
        self, plan: PushPlan
    ) -> None:
        assert _insert(plan, 0).previous == "a"


class TestTheIdMadeAtGoogleGivenToTheOperationsAfter:
    @pytest.fixture
    def given(self) -> tuple[Operation, ...]:
        plan = push_plan(_with_hotel_under_golf(_with_golf(_PULLED, 0)))
        return with_given_id(plan.operations[1:], "local-golf", "g1")

    def test_the_parent_of_a_subtask_is_the_id_google_made(
        self, given: tuple[Operation, ...]
    ) -> None:
        assert _insert_at(given, 0).task.parent == "g1"

    def test_the_sibling_a_task_follows_is_the_id_google_made(self) -> None:
        store = with_added_task(
            _with_golf(_PULLED, 0), 0, 1, title="Hotel", task_id="local-hotel", below=True
        )
        given = with_given_id(push_plan(store).operations[1:], "local-golf", "g1")
        assert _insert_at(given, 0).previous == "g1"

    def test_a_patch_and_a_delete_are_as_they_were(self) -> None:
        plan = push_plan(with_removed_task(with_retitled_task(_PULLED, 0, 0, "Alpha now"), 0, 2))
        assert with_given_id(plan.operations, "local-golf", "g1") == plan.operations
