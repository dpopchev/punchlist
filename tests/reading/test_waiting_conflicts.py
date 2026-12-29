"""The conflicts that wait: those between the store and the reading a pull kept."""

from dataclasses import replace

import pytest

from punchlist.reading import waiting_conflicts
from punchlist.store import Store, StoredList, merged_store, pulled_store, with_retitled_task
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(key: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ALPHA, _BRAVO = _task("a", "Alpha", "1"), _task("b", "Bravo", "2")


def _google(*tasks: Task) -> Store:
    """What Google lists: Errands with the tasks given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), tasks),))


_PULLED = pulled_store(Store(), _google(_ALPHA, _BRAVO))
_READ = _google(replace(_ALPHA, title="Alpha at Google"), _BRAVO)
_HELD = with_retitled_task(_PULLED, 0, 0, "Alpha here")


def test_they_are_those_the_merge_with_the_reading_finds() -> None:
    assert waiting_conflicts(_HELD, _READ) == merged_store(_HELD, _READ).conflicts


def test_a_task_changed_on_both_sides_waits() -> None:
    assert [each.task_id for each in waiting_conflicts(_HELD, _READ)] == ["a"]


def test_with_no_reading_none_waits() -> None:
    assert waiting_conflicts(_HELD, None) == ()


def test_a_change_taken_back_here_waits_no_more() -> None:
    assert waiting_conflicts(with_retitled_task(_HELD, 0, 0, "Alpha"), _READ) == ()


def test_a_task_google_changed_that_is_changed_here_since_waits_too() -> None:
    read = _google(_ALPHA, replace(_BRAVO, title="Bravo at Google"))
    since = with_retitled_task(_HELD, 0, 1, "Bravo here")
    assert [each.task_id for each in waiting_conflicts(since, read)] == ["b"]
