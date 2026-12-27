"""The completed tasks below the open ones: the order of the rows, the moves, the places they take.

Invented tasks whose title is their id; the positions are text, as Google gives them.
"""

from collections.abc import Sequence

import pytest

from punchlist.outline import outline_tasks
from punchlist.task import (
    Task,
    TaskStatus,
    added_tasks,
    based_tasks,
    changed_task_count,
    indented_tasks,
    moved_down_tasks,
    moved_up_tasks,
    outdented_tasks,
    toggled_tasks,
)

pytestmark = pytest.mark.model


def _task(
    id: str,
    position: str,
    parent: str | None = None,
    *,
    done: bool = False,
    hidden: bool = False,
) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", parent, position, hidden, ())


# Stored by position: a open, b done, h hidden, c open, d done, e open with e1 done and e2 open,
# f done with f1 open. Drawn: a c e e2 e1 b d f f1.
_TASKS = (
    _task("a", "10"),
    _task("b", "20", done=True),
    _task("h", "25", hidden=True),
    _task("c", "30"),
    _task("d", "40", done=True),
    _task("e", "50"),
    _task("e1", "10", "e", done=True),
    _task("e2", "20", "e"),
    _task("f", "60", done=True),
    _task("f1", "10", "f"),
)


def _drawn(tasks: Sequence[Task]) -> list[str]:
    """The ids of the tasks in the order of the rows."""
    return [task.id for task in outline_tasks(tasks)]


def _positions(tasks: Sequence[Task]) -> dict[str, str]:
    """The position of each task by id, hidden ones included."""
    return {task.id: task.position for task in tasks}


class TestTheOrderOfTheRows:
    def test_the_open_tasks_come_first_and_the_completed_ones_below_each_by_position(self) -> None:
        assert _drawn(_TASKS) == ["a", "c", "e", "e2", "e1", "b", "d", "f", "f1"]

    def test_the_order_does_not_depend_on_the_order_of_the_tuple(self) -> None:
        assert _drawn(tuple(reversed(_TASKS))) == _drawn(_TASKS)

    def test_a_completed_parent_stands_below_with_its_open_subtask(self) -> None:
        assert _drawn(_TASKS)[-2:] == ["f", "f1"]

    def test_a_subtask_of_a_hidden_parent_stands_at_the_top_level_among_the_groups(self) -> None:
        tasks = (_task("a", "10", done=True), _task("h", "20", hidden=True), _task("s", "30", "h"))
        assert _drawn(tasks) == ["s", "a"]


class TestMarkingATaskDone:
    def test_an_open_task_goes_down_among_the_completed_ones_by_its_position(self) -> None:
        assert _drawn(toggled_tasks(_TASKS, 0)) == [
            "c", "e", "e2", "e1", "a", "b", "d", "f", "f1"
        ]  # fmt: skip

    def test_a_completed_task_returns_among_the_open_ones_by_its_position(self) -> None:
        assert _drawn(toggled_tasks(_TASKS, 5)) == [
            "a", "b", "c", "e", "e2", "e1", "d", "f", "f1"
        ]  # fmt: skip

    def test_no_position_changes(self) -> None:
        assert _positions(toggled_tasks(_TASKS, 0)) == _positions(_TASKS)

    def test_the_change_counts_one(self) -> None:
        assert changed_task_count(toggled_tasks(_TASKS, 0), based_tasks(_TASKS)) == 1

    def test_the_grouping_alone_counts_none(self) -> None:
        assert changed_task_count(_TASKS, based_tasks(_TASKS)) == 0

    def test_marking_done_and_open_again_counts_none(self) -> None:
        again = toggled_tasks(toggled_tasks(_TASKS, 0), 4)
        assert changed_task_count(again, based_tasks(_TASKS)) == 0


class TestMovesAmongTheOwnGroup:
    def test_down_on_an_open_task_goes_below_the_next_open_one_past_a_completed_one(self) -> None:
        assert _drawn(moved_down_tasks(_TASKS, 0))[:2] == ["c", "a"]

    def test_the_completed_task_and_the_hidden_task_between_keep_their_positions(self) -> None:
        moved = _positions(moved_down_tasks(_TASKS, 0))
        assert (moved["b"], moved["h"]) == ("20", "25")

    def test_only_the_two_exchanged_change_their_positions(self) -> None:
        moved = _positions(moved_down_tasks(_TASKS, 0))
        assert moved == {**_positions(_TASKS), "a": "30", "c": "10"}

    def test_down_on_the_last_open_task_changes_nothing(self) -> None:
        assert moved_down_tasks(_TASKS, 2) == _TASKS

    def test_up_on_the_first_completed_task_changes_nothing(self) -> None:
        assert moved_up_tasks(_TASKS, 5) == _TASKS

    def test_up_on_a_completed_task_goes_above_the_completed_one_before_it(self) -> None:
        assert _drawn(moved_up_tasks(_TASKS, 6))[5:7] == ["d", "b"]

    def test_down_on_the_last_completed_task_changes_nothing(self) -> None:
        assert moved_down_tasks(_TASKS, 7) == _TASKS

    def test_down_on_the_last_open_subtask_changes_nothing(self) -> None:
        assert moved_down_tasks(_TASKS, 3) == _TASKS

    def test_up_on_the_first_completed_subtask_changes_nothing(self) -> None:
        assert moved_up_tasks(_TASKS, 4) == _TASKS

    def test_a_move_counts_two_changes(self) -> None:
        assert changed_task_count(moved_down_tasks(_TASKS, 0), based_tasks(_TASKS)) == 2


class TestTasksAddedAndNested:
    def test_a_task_added_below_a_completed_task_stands_among_the_open_ones(self) -> None:
        added = added_tasks(_TASKS, 5, title="n", task_id="n", below=True)
        assert _drawn(added)[:3] == ["a", "n", "c"]

    def test_a_task_added_above_a_completed_task_stands_among_the_open_ones(self) -> None:
        added = added_tasks(_TASKS, 6, title="n", task_id="n", below=False)
        assert _drawn(added)[:3] == ["a", "c", "n"]

    def test_a_task_added_below_the_last_open_task_stands_after_its_subtasks(self) -> None:
        added = added_tasks(_TASKS, 2, title="n", task_id="n", below=True)
        assert _drawn(added)[2:6] == ["e", "e2", "e1", "n"]

    def test_the_first_completed_task_goes_under_the_last_open_task_above_it(self) -> None:
        assert indented_tasks(_TASKS, 5)[1].parent == "e"

    def test_the_first_open_task_has_no_task_above_it(self) -> None:
        assert indented_tasks(_TASKS, 0) == _TASKS

    def test_an_open_subtask_made_top_level_stands_right_after_its_parent_and_its_subtasks(
        self,
    ) -> None:
        assert _drawn(outdented_tasks(_TASKS, 3))[2:5] == ["e", "e1", "e2"]

    def test_a_completed_subtask_made_top_level_stands_among_the_completed_ones_by_position(
        self,
    ) -> None:
        assert _drawn(outdented_tasks(_TASKS, 4))[4:7] == ["b", "d", "e1"]
