"""The tasks shown by the setting show_completed: which a completed or hidden task is, the rows.

Every task is invented. The rule has one home, `shown_tasks`; the arrangement and every row
operation read it with the value of the setting.
"""

import pytest

from punchlist.task import (
    Task,
    TaskStatus,
    added_tasks,
    arranged_tasks,
    dated_tasks,
    indented_tasks,
    moved_down_tasks,
    moved_up_tasks,
    noted_tasks,
    outdented_tasks,
    removed_tasks,
    retitled_tasks,
    shown_tasks,
    toggled_task,
    toggled_tasks,
)

pytestmark = pytest.mark.model


def _task(
    id: str,
    position: str = "1",
    parent: str | None = None,
    *,
    done: bool = False,
    hidden: bool = False,
) -> Task:
    """An invented task whose title is its id; a completed one holds a completed time."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    completed = "2026-01-02T10:00:00.000Z" if done else None
    return Task(id, id, "", status, None, completed, "", parent, position, hidden, ())


def _ids(tasks: list[Task]) -> list[str]:
    """The ids of the tasks, in order."""
    return [task.id for task in tasks]


def _by_id(tasks: tuple[Task, ...], id: str) -> Task:
    """The task with that id."""
    return next(task for task in tasks if task.id == id)


# With the setting false the rows are a, a1 and b: c is completed and hidden, d is completed.
_TASKS = (
    _task("a", "1"),
    _task("c", "2", done=True, hidden=True),
    _task("b", "3"),
    _task("d", "4", done=True),
    _task("a1", "1", "a"),
)


class TestTheRuleOfTheShownTasks:
    def test_a_completed_task_is_shown_when_the_setting_is_true(self) -> None:
        assert _ids(shown_tasks([_task("d", done=True)], show_completed=True)) == ["d"]

    def test_a_completed_task_google_marks_hidden_is_shown_when_the_setting_is_true(self) -> None:
        assert _ids(shown_tasks([_task("c", done=True, hidden=True)], show_completed=True)) == ["c"]

    def test_a_completed_task_is_left_out_when_the_setting_is_false(self) -> None:
        assert shown_tasks([_task("d", done=True)], show_completed=False) == []

    def test_a_completed_task_google_marks_hidden_is_left_out_when_the_setting_is_false(
        self,
    ) -> None:
        assert shown_tasks([_task("c", done=True, hidden=True)], show_completed=False) == []

    def test_an_open_task_is_shown_when_the_setting_is_false(self) -> None:
        assert _ids(shown_tasks([_task("a")], show_completed=False)) == ["a"]

    def test_an_open_task_google_marks_hidden_is_left_out_when_the_setting_is_true(self) -> None:
        assert shown_tasks([_task("h", hidden=True)], show_completed=True) == []

    def test_an_open_task_google_marks_hidden_is_left_out_when_the_setting_is_false(self) -> None:
        assert shown_tasks([_task("h", hidden=True)], show_completed=False) == []

    def test_the_tasks_keep_the_order_given_when_the_setting_is_false(self) -> None:
        tasks = [_task("c"), _task("d", done=True), _task("a")]
        assert _ids(shown_tasks(tasks, show_completed=False)) == ["c", "a"]

    def test_with_no_value_given_a_completed_task_is_shown(self) -> None:
        assert _ids(shown_tasks([_task("d", done=True)])) == ["d"]


class TestTheArrangement:
    def test_with_true_the_completed_tasks_stand_below_the_open_ones(self) -> None:
        rows = [task.id for task, _ in arranged_tasks(_TASKS, show_completed=True)]
        assert rows == ["a", "a1", "b", "c", "d"]

    def test_with_false_the_rows_are_the_open_tasks(self) -> None:
        rows = [task.id for task, _ in arranged_tasks(_TASKS, show_completed=False)]
        assert rows == ["a", "a1", "b"]

    def test_with_false_the_open_subtask_of_a_completed_parent_stands_at_the_top_level(
        self,
    ) -> None:
        tasks = (_task("p", "1", done=True), _task("s", "1", "p"))
        assert arranged_tasks(tasks, show_completed=False)[0][1] == 0


class TestOpeningACompletedTaskGoogleMarkedHidden:
    def test_the_task_is_open(self) -> None:
        assert toggled_task(_task("c", done=True, hidden=True)).status is TaskStatus.NEEDS_ACTION

    def test_the_task_is_no_longer_hidden(self) -> None:
        assert not toggled_task(_task("c", done=True, hidden=True)).hidden

    def test_the_task_is_shown_with_the_setting_false(self) -> None:
        opened = toggled_task(_task("c", done=True, hidden=True))
        assert _ids(shown_tasks([opened], show_completed=False)) == ["c"]

    def test_a_task_that_was_never_hidden_stays_not_hidden_when_marked_done(self) -> None:
        assert not toggled_task(_task("a")).hidden


class TestRowsWithTheSettingFalse:
    def test_x_on_the_row_after_the_last_open_task_changes_nothing(self) -> None:
        assert toggled_tasks(_TASKS, 3, show_completed=False) == _TASKS

    def test_x_on_the_third_row_marks_the_third_open_task(self) -> None:
        done = toggled_tasks(_TASKS, 2, show_completed=False)
        assert _by_id(done, "b").status is TaskStatus.COMPLETED

    def test_x_on_a_row_leaves_a_completed_hidden_task_as_it_was(self) -> None:
        done = toggled_tasks(_TASKS, 2, show_completed=False)
        assert _by_id(done, "c") == _by_id(_TASKS, "c")

    def test_the_title_of_the_second_row_is_changed(self) -> None:
        titled = retitled_tasks(_TASKS, 1, "new", show_completed=False)
        assert _by_id(titled, "a1").title == "new"

    def test_the_notes_of_the_third_row_are_changed(self) -> None:
        noted = noted_tasks(_TASKS, 2, "text", show_completed=False)
        assert _by_id(noted, "b").notes == "text"

    def test_the_due_date_of_the_third_row_is_changed(self) -> None:
        dated = dated_tasks(_TASKS, 2, "2027-01-15T00:00:00.000Z", show_completed=False)
        assert _by_id(dated, "b").due == "2027-01-15T00:00:00.000Z"

    def test_deleting_the_first_row_takes_its_subtask_and_keeps_the_completed_tasks(self) -> None:
        left = removed_tasks(_TASKS, 0, show_completed=False)
        assert [task.id for task in left] == ["c", "b", "d"]

    def test_the_first_task_moves_down_past_the_second_open_task(self) -> None:
        moved = moved_down_tasks(_TASKS, 0, show_completed=False)
        assert (_by_id(moved, "a").position, _by_id(moved, "b").position) == ("3", "1")

    def test_the_second_open_task_moves_up_past_the_first(self) -> None:
        moved = moved_up_tasks(_TASKS, 2, show_completed=False)
        assert (_by_id(moved, "a").position, _by_id(moved, "b").position) == ("3", "1")

    def test_the_last_open_task_moves_nowhere_down(self) -> None:
        assert moved_down_tasks(_TASKS, 2, show_completed=False) == _TASKS

    def test_the_third_row_becomes_a_subtask_of_the_first(self) -> None:
        indented = indented_tasks(_TASKS, 2, show_completed=False)
        assert _by_id(indented, "b").parent == "a"

    def test_the_subtask_in_the_second_row_becomes_a_top_level_task(self) -> None:
        outdented = outdented_tasks(_TASKS, 1, show_completed=False)
        assert _by_id(outdented, "a1").parent is None

    def test_a_task_added_below_the_third_row_is_the_last_of_the_tuple_and_open(self) -> None:
        added = added_tasks(_TASKS, 2, title="n", task_id="n", below=True, show_completed=False)
        assert (added[-1].id, added[-1].parent, added[-1].status) == (
            "n",
            None,
            TaskStatus.NEEDS_ACTION,
        )
