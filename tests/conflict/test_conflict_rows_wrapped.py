"""The lines that show each conflict of a pull wrap a value too long for its row under its first
row, so both versions are read whole and no row is wider than 80 columns (B-0032#2)."""

import unicodedata
from dataclasses import replace

import pytest

from punchlist.conflict import conflict_lines
from punchlist.store import Store, StoredList, merged_store, pulled_store
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.view

_BASE = (
    "Pack the car for the long drive to the lake house and the cabin up north, then check the map "
    "and the ropes"
)
_ALPHA = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "10", False, ())
_HERE = "  ~ title      this machine  "
_GOOGLE = "               Google        "
_BLANK = " " * 29


def _store(task: Task) -> Store:
    """What Google lists: the one task list with the task given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), (task,)),))


def _shown(held_task: Task, google_task: Task) -> list[str]:
    """The lines of the conflict of the task, held here as given and changed at Google."""
    held = pulled_store(Store(), _store(_ALPHA))
    here = Store((replace(held.lists[0], tasks=(held_task,)),))
    there = _store(google_task)
    return conflict_lines(here, there, merged_store(here, there).conflicts)


def _titled(title: str) -> list[str]:
    """The rows of the conflict of a task retitled here as given and retitled at Google."""
    return _shown(replace(_ALPHA, title=title), replace(_ALPHA, title="Alpha at Google"))[1:]


def _cells(line: str) -> int:
    """The terminal cells of a line: two for a wide character, none for a combining mark."""
    return sum(
        0 if unicodedata.combining(char) else 2 if unicodedata.east_asian_width(char) in "WF" else 1
        for char in line
    )


def test_a_long_value_goes_on_under_its_first_row_with_the_head_blank() -> None:
    held = replace(_ALPHA, title=f"{_BASE} on Monday")
    google = replace(_ALPHA, title=f"{_BASE} at Google")
    assert _shown(held, google) == [
        "Alpha (Errands): changed on this machine and at Google",
        f"{_HERE}Pack the car for the long drive to the lake house",
        f"{_BLANK}and the cabin up north, then check the map and the",
        f"{_BLANK}ropes on Monday",
        f"{_GOOGLE}Pack the car for the long drive to the lake house",
        f"{_BLANK}and the cabin up north, then check the map and the",
        f"{_BLANK}ropes at Google",
    ]


def test_a_row_breaks_at_a_space_right_after_its_last_column() -> None:
    assert _titled(f"{'x' * 25} {'y' * 25} zz")[:2] == [
        f"{_HERE}{'x' * 25} {'y' * 25}",
        f"{_BLANK}zz",
    ]


def test_a_word_longer_than_a_row_is_broken_inside_after_the_space_that_fits() -> None:
    assert _titled(f"ab {'x' * 60}")[:3] == [
        f"{_HERE}ab",
        f"{_BLANK}{'x' * 51}",
        f"{_BLANK}{'x' * 9}",
    ]


def test_a_value_that_fills_its_row_stays_on_one_row() -> None:
    assert _titled("x" * 51) == [f"{_HERE}{'x' * 51}", f"{_GOOGLE}Alpha at Google"]


def test_spaces_that_end_a_value_past_its_row_add_no_blank_row() -> None:
    assert _titled(f"{'x' * 50}   ") == [f"{_HERE}{'x' * 50}", f"{_GOOGLE}Alpha at Google"]


def test_spaces_that_open_a_value_before_a_long_word_leave_no_row_blank() -> None:
    held = replace(_ALPHA, notes="\n\n" + "x" * 60)
    lines = _shown(held, replace(_ALPHA, title="Alpha at Google"))
    assert lines[3] == f"  ~ notes      this machine    {'x' * 49}"


def test_a_row_of_wide_characters_is_no_wider_than_80_cells() -> None:
    lines = _titled("\u6f22" * 40)
    assert max(_cells(line) for line in lines) <= 80
