"""The fields of the detail: the notes and the due date shown for every task, and where each
field that is selected starts."""

import pytest

from punchlist.detail import DetailField, detail_lines, due_day, field_line
from punchlist.task import Task, TaskStatus

pytestmark = pytest.mark.model


def _task(notes: str = "", due: str | None = None) -> Task:
    """An invented open task."""
    return Task(
        "t", "Plan trip", notes, TaskStatus.NEEDS_ACTION, due, None, "", None, "1", False, ()
    )


class TestTheFieldsShown:
    def test_a_task_with_no_notes_and_no_due_date_shows_both_empty(self) -> None:
        assert detail_lines(_task()) == ["Title: Plan trip", "Notes:", "Due:", "Status: open"]

    def test_a_task_with_notes_shows_them_under_their_name(self) -> None:
        assert detail_lines(_task("one\ntwo"))[1:4] == ["Notes:", "  one", "  two"]

    def test_a_task_with_a_due_date_shows_the_day(self) -> None:
        assert detail_lines(_task(due="2027-01-15T00:00:00.000Z"))[2] == "Due: 2027-01-15"

    def test_the_fields_are_in_the_order_the_detail_shows_them(self) -> None:
        assert list(DetailField) == [DetailField.TITLE, DetailField.NOTES, DetailField.DUE]


class TestTheDayOfTheDueDate:
    def test_it_is_the_first_ten_characters(self) -> None:
        assert due_day(_task(due="2027-01-15T00:00:00.000Z")) == "2027-01-15"

    def test_a_task_with_none_has_an_empty_day(self) -> None:
        assert due_day(_task()) == ""


class TestTheLineOfAField:
    @pytest.mark.parametrize(
        ("field", "line"), [(DetailField.TITLE, 0), (DetailField.NOTES, 1), (DetailField.DUE, 2)]
    )
    def test_a_task_with_no_notes(self, field: DetailField, line: int) -> None:
        assert field_line(_task(), field) == line

    def test_the_due_date_stands_under_every_line_of_the_notes(self) -> None:
        assert field_line(_task("one\ntwo\nthree"), DetailField.DUE) == 5

    @pytest.mark.parametrize("field", list(DetailField))
    def test_the_line_of_a_field_starts_with_its_name(self, field: DetailField) -> None:
        task = _task("one\ntwo", "2027-01-15T00:00:00.000Z")
        name = {DetailField.TITLE: "Title:", DetailField.NOTES: "Notes:", DetailField.DUE: "Due:"}
        assert detail_lines(task)[field_line(task, field)].startswith(name[field])
