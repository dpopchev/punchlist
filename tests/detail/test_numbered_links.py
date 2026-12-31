"""The detail numbers the links of a task that has several, those of its notes counted."""

import pytest

from punchlist.detail import detail_lines
from punchlist.task import Link, Task, TaskStatus

pytestmark = pytest.mark.view


def _task(notes: str = "", links: tuple[Link, ...] = ()) -> Task:
    """An invented open task."""
    return Task(
        "t", "Alpha", notes, TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, links
    )


def _below_status(task: Task) -> list[str]:
    """The lines of the detail after the status."""
    lines = detail_lines(task)
    return lines[lines.index("Status: open") + 1 :]


_MAIL = Link("email", "Mail", "https://b.invalid")


def test_several_links_are_numbered_the_notes_first() -> None:
    task = _task("https://a.invalid", (_MAIL,))
    assert _below_status(task) == [
        "Links:",
        "  1 https://a.invalid",
        "  2 Mail: https://b.invalid",
    ]


def test_several_addresses_of_the_notes_alone_are_listed_with_numbers() -> None:
    task = _task("https://a.invalid and https://c.invalid")
    assert _below_status(task) == ["Links:", "  1 https://a.invalid", "  2 https://c.invalid"]


def test_one_link_of_google_has_no_number() -> None:
    assert _below_status(_task(links=(_MAIL,))) == ["Links:", "  Mail: https://b.invalid"]


def test_one_address_of_the_notes_adds_no_line() -> None:
    assert _below_status(_task("https://a.invalid")) == []
