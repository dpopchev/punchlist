"""The plan of a push for the tasks moved here: which task is moved, after which sibling, in what
order with the tasks added, and the move Google refuses."""

from collections.abc import Sequence
from dataclasses import replace

import pytest

from punchlist.push import (
    InsertTask,
    MoveTask,
    Operation,
    PatchTask,
    PushPlan,
    operation_line,
    push_plan,
    refused_line,
    with_given_id,
)
from punchlist.store import (
    Change,
    Store,
    StoredList,
    pulled_store,
    with_added_task,
    with_indented_task,
    with_moved_down_task,
    with_moved_up_task,
    with_outdented_task,
    with_removed_task,
    with_retitled_task,
)
from punchlist.task import Mark, Task, TaskStatus, arranged_tasks, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(
    id: str,
    title: str,
    position: str,
    parent: str | None = None,
    status: TaskStatus = TaskStatus.NEEDS_ACTION,
    hidden: bool = False,
) -> Task:
    """An invented task."""
    return Task(id, title, "", status, None, None, "", parent, position, hidden, ())


def _pulled(*tasks: Task) -> Store:
    """A store as a pull leaves it, with one task list of those tasks."""
    return pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))


_PULLED = _pulled(
    _task("a", "Alpha", "10"),
    _task("b", "Bravo", "20"),
    _task("c", "Charlie", "30"),
    _task("d", "Delta", "40"),
    _task("d1", "Delta one", "10", "d"),
    _task("d2", "Delta two", "20", "d"),
)


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the first task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _moves(operations: Sequence[Operation]) -> list[MoveTask]:
    """The moves among the operations, in order."""
    return [operation for operation in operations if isinstance(operation, MoveTask)]


def _kinds(operations: Sequence[Operation]) -> list[str]:
    """The class name of each operation, in order."""
    return [type(operation).__name__ for operation in operations]


class TestATaskMovedDown:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(with_moved_down_task(_PULLED, 0, _row(_PULLED, "a")))

    def test_it_is_one_move(self, plan: PushPlan) -> None:
        assert _kinds(plan.operations) == ["MoveTask"]

    def test_the_task_moved_is_the_one_below_after_the_exchange(self, plan: PushPlan) -> None:
        assert _moves(plan.operations)[0].task.id == "a"

    def test_it_follows_the_sibling_it_went_below(self, plan: PushPlan) -> None:
        assert _moves(plan.operations)[0].previous == "b"

    def test_it_holds_the_base_entry_of_its_task(self, plan: PushPlan) -> None:
        assert _moves(plan.operations)[0].entry.position == "10"

    def test_the_line_is_the_line_of_punch_status(self, plan: PushPlan) -> None:
        assert operation_line(plan.operations[0]) == "~ Alpha (Errands)"

    def test_no_kind_is_left_not_built_yet(self, plan: PushPlan) -> None:
        assert plan.unsent == ()

    def test_no_move_is_refused(self, plan: PushPlan) -> None:
        assert plan.refused == ()


class TestATaskMovedUp:
    def test_the_task_that_went_below_is_the_one_moved(self) -> None:
        moved = with_moved_up_task(_PULLED, 0, _row(_PULLED, "b"))
        assert [(m.task.id, m.previous) for m in _moves(push_plan(moved).operations)] == [
            ("a", "b")
        ]


class TestATaskMovedToTheFirstPlace:
    @pytest.fixture
    def plan(self) -> PushPlan:
        store = with_moved_up_task(_PULLED, 0, _row(_PULLED, "c"))
        return push_plan(with_moved_up_task(store, 0, _row(store, "c")))

    def test_it_is_the_one_move_of_that_task(self, plan: PushPlan) -> None:
        assert [move.task.id for move in _moves(plan.operations)] == ["c"]

    def test_it_follows_no_sibling(self, plan: PushPlan) -> None:
        assert _moves(plan.operations)[0].previous is None


class TestATaskMovedPastSeveralSiblings:
    def test_it_is_the_one_move_and_the_others_stay(self) -> None:
        store = with_moved_down_task(_PULLED, 0, _row(_PULLED, "a"))
        store = with_moved_down_task(store, 0, _row(store, "a"))
        assert [(m.task.id, m.previous) for m in _moves(push_plan(store).operations)] == [
            ("a", "c")
        ]


class TestTwoPairsOfTasksExchanged:
    def test_each_pair_is_one_move_and_no_more(self) -> None:
        store = with_moved_down_task(_PULLED, 0, _row(_PULLED, "a"))
        store = with_moved_down_task(store, 0, _row(store, "c"))
        assert [m.task.id for m in _moves(push_plan(store).operations)] == ["a", "c"]


class TestATaskExchangedPastATaskOfTheOtherGroup:
    """Alpha and Bravo are open and Xray between them is completed, so the exchange of the two
    open ones puts Xray between them in reverse: it is the one task that stays, and both open
    tasks are moved."""

    def test_the_two_open_tasks_are_moved_and_the_one_unchanged_stays(self) -> None:
        pulled = _pulled(
            _task("a", "Alpha", "10"),
            _task("x", "Xray", "20", status=TaskStatus.COMPLETED),
            _task("b", "Bravo", "30"),
        )
        store = with_moved_down_task(pulled, 0, _row(pulled, "a"))
        assert sorted(m.task.id for m in _moves(push_plan(store).operations)) == ["a", "b"]


class TestATaskMadeASubtask:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(with_indented_task(_PULLED, 0, _row(_PULLED, "b")))

    def test_it_is_one_move(self, plan: PushPlan) -> None:
        assert _kinds(plan.operations) == ["MoveTask"]

    def test_it_names_the_task_above_as_its_parent(self, plan: PushPlan) -> None:
        assert _moves(plan.operations)[0].task.parent == "a"

    def test_it_follows_no_subtask_of_that_parent(self, plan: PushPlan) -> None:
        assert _moves(plan.operations)[0].previous is None

    def test_it_follows_the_last_subtask_the_parent_holds(self) -> None:
        pulled = _pulled(
            _task("a", "Alpha", "10"),
            _task("a1", "Alpha one", "10", "a"),
            _task("b", "Bravo", "20"),
        )
        store = with_indented_task(pulled, 0, _row(pulled, "b"))
        assert _moves(push_plan(store).operations)[0].previous == "a1"


class TestASubtaskMadeATopLevelTaskAgain:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(with_outdented_task(_PULLED, 0, _row(_PULLED, "d1")))

    def test_it_is_one_move(self, plan: PushPlan) -> None:
        assert _kinds(plan.operations) == ["MoveTask"]

    def test_it_names_no_parent(self, plan: PushPlan) -> None:
        assert _moves(plan.operations)[0].task.parent is None

    def test_it_follows_its_former_parent(self, plan: PushPlan) -> None:
        assert _moves(plan.operations)[0].previous == "d"


class TestATaskMovedAndChanged:
    def test_the_move_comes_before_the_patch(self) -> None:
        store = with_moved_down_task(_PULLED, 0, _row(_PULLED, "a"))
        retitled = with_retitled_task(store, 0, _row(store, "a"), "Alpha now")
        assert _kinds(push_plan(retitled).operations) == ["MoveTask", "PatchTask"]

    def test_the_patch_is_of_the_task_moved(self) -> None:
        store = with_moved_down_task(_PULLED, 0, _row(_PULLED, "a"))
        retitled = with_retitled_task(store, 0, _row(store, "a"), "Alpha now")
        patches = [op for op in push_plan(retitled).operations if isinstance(op, PatchTask)]
        assert [patch.task.id for patch in patches] == ["a"]


class TestATaskMovedAndATaskAddedAndATaskDeleted:
    @pytest.fixture
    def plan(self) -> PushPlan:
        store = with_moved_down_task(_PULLED, 0, _row(_PULLED, "a"))
        store = with_added_task(
            store, 0, _row(store, "a"), title="Golf", task_id="local-golf", below=True
        )
        return push_plan(with_removed_task(store, 0, _row(store, "c")))

    def test_the_move_and_the_insert_come_before_the_delete(self, plan: PushPlan) -> None:
        assert _kinds(plan.operations) == ["MoveTask", "InsertTask", "DeleteTask"]

    def test_the_task_added_follows_the_task_moved(self, plan: PushPlan) -> None:
        inserts = [op for op in plan.operations if isinstance(op, InsertTask)]
        assert [insert.previous for insert in inserts] == ["a"]


class TestATaskMadeASubtaskOfATaskAdded:
    @pytest.fixture
    def operations(self) -> tuple[Operation, ...]:
        store = with_added_task(
            _PULLED, 0, _row(_PULLED, "a"), title="Golf", task_id="local-golf", below=True
        )
        return push_plan(with_indented_task(store, 0, _row(store, "b"))).operations

    def test_the_insert_comes_first_and_the_move_after_it(
        self, operations: tuple[Operation, ...]
    ) -> None:
        assert _kinds(operations) == ["InsertTask", "MoveTask"]

    def test_the_move_names_the_id_made_here_as_its_parent(
        self, operations: tuple[Operation, ...]
    ) -> None:
        assert _moves(operations)[0].task.parent == "local-golf"

    def test_it_names_the_id_google_made_once_given(
        self, operations: tuple[Operation, ...]
    ) -> None:
        given = with_given_id(operations[1:], "local-golf", "made-1")
        assert _moves(given)[0].task.parent == "made-1"


class TestATaskAddedUnderATaskMoved:
    @pytest.fixture
    def operations(self) -> tuple[Operation, ...]:
        store = with_moved_down_task(_PULLED, 0, _row(_PULLED, "a"))
        store = with_indented_task(store, 0, _row(store, "c"))
        store = with_added_task(
            store, 0, _row(store, "c"), title="Golf", task_id="local-golf", below=True
        )
        return push_plan(store).operations

    def test_the_task_moved_comes_first_then_its_subtask_and_the_task_added(
        self, operations: tuple[Operation, ...]
    ) -> None:
        assert _kinds(operations) == ["MoveTask", "MoveTask", "InsertTask"]

    def test_the_task_added_names_the_task_moved_as_its_parent_and_follows_the_subtask(
        self, operations: tuple[Operation, ...]
    ) -> None:
        inserts = [op for op in operations if isinstance(op, InsertTask)]
        assert [(insert.task.parent, insert.previous) for insert in inserts] == [("a", "c")]


class TestATaskMovedBelowATaskAdded:
    def test_the_move_follows_the_id_google_made_once_given(self) -> None:
        moved = replace(_PULLED.lists[0].tasks[0], position="25")
        entry = based_tasks(_PULLED.lists[0].tasks)[0]
        operations = (MoveTask("l1", "Errands", moved, entry, "local-golf"),)
        assert _moves(with_given_id(operations, "local-golf", "made-1"))[0].previous == "made-1"


_HIDDEN = _pulled(
    _task("a", "Alpha", "10"),
    _task("b", "Bravo", "20", status=TaskStatus.COMPLETED, hidden=True),
    _task("c", "Charlie", "30", status=TaskStatus.COMPLETED),
    _task("d", "Delta", "40", status=TaskStatus.COMPLETED, hidden=True),
)


class TestATaskBothCompletedAndHiddenThatWasMoved:
    @pytest.fixture
    def plan(self) -> PushPlan:
        return push_plan(with_moved_down_task(_HIDDEN, 0, _row(_HIDDEN, "b")))

    def test_it_is_refused_by_its_change(self, plan: PushPlan) -> None:
        assert plan.refused == (Change(Mark.CHANGED, "Bravo", "Errands"),)

    def test_the_line_names_it_and_its_task_list(self, plan: PushPlan) -> None:
        assert refused_line(plan) == (
            "Nothing pushed: a task both completed and hidden by Google cannot be moved or made "
            "a subtask: Bravo (Errands)."
        )


class TestATaskBothCompletedAndHiddenThatWasMadeASubtask:
    def test_it_is_refused(self) -> None:
        plan = push_plan(with_indented_task(_HIDDEN, 0, _row(_HIDDEN, "b")))
        assert plan.refused == (Change(Mark.CHANGED, "Bravo", "Errands"),)


class TestTwoTasksBothCompletedAndHiddenThatWereMoved:
    def test_the_line_names_both_with_and(self) -> None:
        plan = push_plan(with_moved_down_task(_HIDDEN, 0, _row(_HIDDEN, "b")))
        assert refused_line(
            replace(plan, refused=(*plan.refused, Change(Mark.CHANGED, "Delta", "Errands")))
        ) == (
            "Nothing pushed: a task both completed and hidden by Google cannot be moved or made "
            "a subtask: Bravo (Errands) and Delta (Errands)."
        )


class TestATaskBothCompletedAndHiddenThatStayed:
    def test_nothing_is_refused_and_the_line_is_none(self) -> None:
        plan = push_plan(with_moved_down_task(_HIDDEN, 0, _row(_HIDDEN, "a")))
        assert refused_line(plan) is None
