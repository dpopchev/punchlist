"""The change of the notes and of the due date of one task, and the due date of Google of a day."""

from datetime import date

import pytest

from punchlist.task import Task, TaskStatus, dated_tasks, due_of_day, noted_tasks

pytestmark = pytest.mark.model

_DUE = "2027-01-15T00:00:00.000Z"


def _task(id: str, position: str, parent: str | None = None, *, hidden: bool = False) -> Task:
    """An invented open task whose title is its id, with notes and a due date."""
    return Task(id, id, "n", TaskStatus.NEEDS_ACTION, _DUE, None, "u", parent, position, hidden, ())


# Drawn as rows: a, a1, b; h is hidden and no row.
_TASKS = (_task("b", "3"), _task("h", "2", hidden=True), _task("a1", "1", "a"), _task("a", "1"))


class TestTheNotesOfATask:
    def test_the_task_of_the_row_takes_the_notes(self) -> None:
        assert [task.notes for task in noted_tasks(_TASKS, 1, "Zed")] == ["n", "n", "Zed", "n"]

    def test_no_other_field_of_the_task_changes(self) -> None:
        noted = noted_tasks(_TASKS, 1, "Zed")[2]
        assert (noted.title, noted.due, noted.position, noted.updated) == ("a1", _DUE, "1", "u")

    def test_empty_notes_are_taken(self) -> None:
        assert noted_tasks(_TASKS, 0, "")[3].notes == ""

    def test_the_notes_the_task_holds_leave_the_tasks(self) -> None:
        assert noted_tasks(_TASKS, 0, "n") == _TASKS

    @pytest.mark.parametrize("row", [3, -1])
    def test_a_row_that_is_not_there_leaves_the_tasks(self, row: int) -> None:
        assert noted_tasks(_TASKS, row, "Zed") == _TASKS


class TestTheDueDateOfATask:
    def test_the_task_of_the_row_takes_the_due_date(self) -> None:
        dated = dated_tasks(_TASKS, 2, "2027-02-01T00:00:00.000Z")
        assert [task.due for task in dated] == [
            "2027-02-01T00:00:00.000Z",
            _DUE,
            _DUE,
            _DUE,
        ]

    def test_none_takes_the_due_date_away(self) -> None:
        assert dated_tasks(_TASKS, 0, None)[3].due is None

    def test_no_other_field_of_the_task_changes(self) -> None:
        dated = dated_tasks(_TASKS, 1, None)[2]
        assert (dated.title, dated.notes, dated.due, dated.updated) == ("a1", "n", None, "u")

    def test_the_due_date_the_task_holds_leaves_the_tasks(self) -> None:
        assert dated_tasks(_TASKS, 0, _DUE) == _TASKS

    @pytest.mark.parametrize("row", [3, -1])
    def test_a_row_that_is_not_there_leaves_the_tasks(self, row: int) -> None:
        assert dated_tasks(_TASKS, row, None) == _TASKS


class TestTheDueDateOfADay:
    def test_it_is_midnight_utc_in_the_form_of_google(self) -> None:
        assert due_of_day(date(2027, 1, 15)) == _DUE

    def test_a_day_of_one_digit_is_written_with_two(self) -> None:
        assert due_of_day(date(2027, 3, 5)) == "2027-03-05T00:00:00.000Z"
