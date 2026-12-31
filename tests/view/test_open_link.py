"""What g then x does with the link of a number: the address to open, or the line that says why
none is opened."""

import pytest

from punchlist.store import Store, StoredList
from punchlist.task import Link, Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.view import NO_LINK_LINE, Column, LinkToOpen, View, link_to_open

pytestmark = pytest.mark.view


def _store(notes: str = "", *addresses: str) -> Store:
    """A store of one task list with one invented task, its links those Google gave it."""
    links = tuple(Link("email", "", address) for address in addresses)
    task = Task(
        "t", "Alpha", notes, TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, links
    )
    return Store((StoredList(TaskList("l1", "Errands", ""), (task,)),))


_TASKS = View(focus=Column.TASKS)
_TWO = _store("https://a.invalid", "https://b.invalid")


@pytest.mark.parametrize("focus", [Column.TASKS, Column.DETAIL])
def test_the_first_link_is_opened_from_the_tasks_and_the_detail(focus: Column) -> None:
    assert link_to_open(View(focus=focus), _TWO, 1) == LinkToOpen("https://a.invalid")


def test_the_number_chooses_the_link() -> None:
    assert link_to_open(_TASKS, _TWO, 2) == LinkToOpen("https://b.invalid")


def test_a_task_with_no_link_says_so() -> None:
    assert link_to_open(_TASKS, _store("nothing"), 1) == NO_LINK_LINE


def test_a_number_past_the_links_says_how_many_there_are() -> None:
    assert link_to_open(_TASKS, _TWO, 3) == "The task has 2 links, no link 3."


def test_one_link_is_said_in_the_singular() -> None:
    line = link_to_open(_TASKS, _store("https://a.invalid"), 2)
    assert line == "The task has 1 link, no link 2."


@pytest.mark.parametrize(
    "address", ["file:///invented", "javascript:alert(1)", "www.example.invalid"]
)
def test_an_address_that_is_not_http_or_https_is_refused(address: str) -> None:
    line = link_to_open(_TASKS, _store("", address), 1)
    assert line == f"Not opened, not http or https: {address}"


def test_the_line_of_a_refusal_holds_no_line_break() -> None:
    line = link_to_open(_TASKS, _store("", "file:///a\nb"), 1)
    assert line == "Not opened, not http or https: file:///a?b"


def test_with_the_focus_on_the_task_lists_nothing_is_done() -> None:
    assert link_to_open(View(focus=Column.LISTS), _TWO, 1) is None


def test_with_no_task_nothing_is_done() -> None:
    assert link_to_open(_TASKS, Store(), 1) is None
