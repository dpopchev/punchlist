"""The pure lines of the detail of one task."""

import pytest

from punchlist.detail import detail_lines
from punchlist.task import Link, Task, TaskStatus

pytestmark = pytest.mark.view


def _task(
    *,
    title: str = "Plan trip",
    notes: str = "",
    due: str | None = None,
    status: TaskStatus = TaskStatus.NEEDS_ACTION,
    completed: str | None = None,
    links: tuple[Link, ...] = (),
) -> Task:
    """An invented task."""
    return Task("t1", title, notes, status, due, completed, "", None, "1", False, links)


def test_every_part_stands_in_its_order() -> None:
    task = _task(
        notes="Book the hotel",
        due="2026-12-31T00:00:00.000Z",
        links=(Link("email", "Mail", "http://x.test/m"),),
    )
    assert detail_lines(task) == [
        "Title: Plan trip",
        "Notes:",
        "  Book the hotel",
        "Due: 2026-12-31",
        "Status: open",
        "Links:",
        "  Mail: http://x.test/m",
    ]


def test_no_notes_shows_the_notes_with_no_line_under_them() -> None:
    assert detail_lines(_task())[:3] == ["Title: Plan trip", "Notes:", "Due:"]


def test_no_due_date_shows_the_due_date_with_no_day() -> None:
    assert [line for line in detail_lines(_task(notes="n")) if line.startswith("Due")] == ["Due:"]


def test_no_link_leaves_the_links_out() -> None:
    assert "Links:" not in detail_lines(_task())


def test_several_links_each_stand_on_a_line_of_their_own() -> None:
    task = _task(links=(Link("a", "One", "http://x.test/1"), Link("a", "Two", "http://x.test/2")))
    assert detail_lines(task)[-2:] == ["  1 One: http://x.test/1", "  2 Two: http://x.test/2"]


def test_a_link_with_no_description_shows_its_address_alone() -> None:
    assert detail_lines(_task(links=(Link("a", "", "http://x.test/1"),)))[-1] == (
        "  http://x.test/1"
    )


def test_notes_of_several_lines_are_each_indented() -> None:
    assert detail_lines(_task(notes="one\ntwo"))[1:4] == ["Notes:", "  one", "  two"]


def test_a_title_with_square_brackets_is_kept() -> None:
    assert detail_lines(_task(title="[x] done?"))[0] == "Title: [x] done?"


def test_the_due_date_is_cut_to_ten_characters() -> None:
    assert "Due: 2026-01-02" in detail_lines(_task(due="2026-01-02T00:00:00.000Z"))


def test_a_done_task_shows_its_completed_time() -> None:
    task = _task(status=TaskStatus.COMPLETED, completed="2026-01-03T10:00:00.000Z")
    assert detail_lines(task)[-1] == "Status: done, completed 2026-01-03T10:00:00.000Z"


def test_a_done_task_with_no_completed_time_shows_done_alone() -> None:
    assert detail_lines(_task(status=TaskStatus.COMPLETED))[-1] == "Status: done"
