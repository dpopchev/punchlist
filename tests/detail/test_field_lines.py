"""The lines of the detail that belong to each field that is selected."""

import pytest

from punchlist.detail import DetailField, field_lines
from punchlist.task import Link, Task, TaskStatus

pytestmark = pytest.mark.model


def _task(notes: str = "", links: tuple[Link, ...] = ()) -> Task:
    """An invented open task with a due date."""
    return Task(
        "t",
        "Plan trip",
        notes,
        TaskStatus.NEEDS_ACTION,
        "2027-01-15T00:00:00.000Z",
        None,
        "",
        None,
        "1",
        False,
        links,
    )


class TestTheLinesOfAField:
    def test_the_title_has_the_first_line(self) -> None:
        assert field_lines(_task("one\ntwo"), DetailField.TITLE) == range(0, 1)

    def test_the_notes_have_their_name_and_each_line_of_them(self) -> None:
        assert field_lines(_task("one\ntwo"), DetailField.NOTES) == range(1, 4)

    def test_the_notes_of_a_task_with_none_have_their_name_alone(self) -> None:
        assert field_lines(_task(), DetailField.NOTES) == range(1, 2)

    def test_the_due_date_has_its_line_and_the_status(self) -> None:
        assert field_lines(_task("one\ntwo"), DetailField.DUE) == range(4, 6)

    def test_the_due_date_has_the_links_that_follow_the_status_too(self) -> None:
        links = (Link("email", "a link", "https://example.invalid"),)
        assert field_lines(_task(links=links), DetailField.DUE) == range(2, 6)
