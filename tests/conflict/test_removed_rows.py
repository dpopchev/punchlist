"""The rows of a task list removed here: one for each task Google changed in it."""

from dataclasses import replace

import pytest

from punchlist.conflict import conflict_lines
from punchlist.store import (
    RemovedList,
    Store,
    StoredList,
    merged_store,
    pulled_store,
    with_removed_list,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.view


def _task(key: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ALPHA = _task("a", "Alpha", "10")
_BRAVO = _task("b", "Bravo", "20")


def _google(*tasks: Task) -> Store:
    """What Google lists: the one task list with the tasks given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), tasks),))


_REMOVED = with_removed_list(pulled_store(Store(), _google(_ALPHA, _BRAVO)), 0)


def _rows(there: Store, held: Store = _REMOVED) -> list[str]:
    """The rows of the conflict below its header and the row of the task list."""
    return conflict_lines(held, there, merged_store(held, there).conflicts)[2:]


_CHANGED = {
    "a status": replace(_ALPHA, status=TaskStatus.COMPLETED),
    "a due date": replace(_ALPHA, due="2027-01-15T00:00:00.000Z"),
    "notes": replace(_ALPHA, notes="Two bags"),
    "a position": replace(_ALPHA, position="30"),
    "a parent": replace(_ALPHA, parent="b"),
}


@pytest.mark.parametrize("name", list(_CHANGED))
def test_a_task_changed_in_no_title_is_marked_as_changed(name: str) -> None:
    assert _rows(_google(_CHANGED[name], _BRAVO)) == ["  ~ task       Google        Alpha"]


def test_a_task_added_and_one_deleted_at_google_are_marked() -> None:
    assert _rows(_google(_ALPHA, _task("c", "Charlie", "30"))) == [
        "  + task       Google        Charlie",
        "  - task       Google        Bravo",
    ]


def test_a_task_retitled_and_done_is_marked_by_its_titles_alone() -> None:
    changed = replace(_ALPHA, title="Apple", status=TaskStatus.COMPLETED)
    assert _rows(_google(changed, _BRAVO)) == [
        "  + task       Google        Apple",
        "  - task       Google        Alpha",
    ]


def test_two_tasks_that_exchanged_titles_are_shown() -> None:
    there = _google(replace(_ALPHA, title="Bravo"), replace(_BRAVO, title="Alpha"))
    assert _rows(there) == [
        "  + task       Google        Bravo",
        "  + task       Google        Alpha",
        "  - task       Google        Alpha",
        "  - task       Google        Bravo",
    ]


def test_with_no_base_kept_a_title_is_marked_as_before() -> None:
    held = Store((), (RemovedList("l1", 2, "Errands", ("Alpha", "Bravo")),))
    there = _google(replace(_ALPHA, title="Apple"), _BRAVO)
    assert _rows(there, held) == [
        "  + task       Google        Apple",
        "  - task       Google        Alpha",
    ]
