"""What the pull and the push compare of a task list removed here: every field the base keeps."""

from dataclasses import replace

import pytest

from punchlist.store import (
    RemovedList,
    Store,
    StoredList,
    merged_store,
    pulled_store,
    unpulled_change_count,
    with_removed_list,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(key: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ALPHA = _task("a", "Alpha", "10")
_BRAVO = _task("b", "Bravo", "20")


def _google(*tasks: Task) -> Store:
    """What Google lists: the one task list with the tasks given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), tasks),))


_REMOVED = with_removed_list(pulled_store(Store(), _google(_ALPHA, _BRAVO)), 0)
_CHANGED = {
    "a status": replace(_ALPHA, status=TaskStatus.COMPLETED),
    "a due date": replace(_ALPHA, due="2027-01-15T00:00:00.000Z"),
    "notes": replace(_ALPHA, notes="Two bags"),
    "a position": replace(_ALPHA, position="30"),
    "a parent": replace(_ALPHA, parent="b"),
    "a title": replace(_ALPHA, title="Alpha at Google"),
}


@pytest.mark.parametrize("name", list(_CHANGED))
class TestAChangeOfATaskAtGoogle:
    def test_it_is_one_change_not_yet_pulled(self, name: str) -> None:
        assert unpulled_change_count(_REMOVED, _google(_CHANGED[name], _BRAVO)) == 1

    def test_it_is_a_conflict_of_the_task_list(self, name: str) -> None:
        merged = merged_store(_REMOVED, _google(_CHANGED[name], _BRAVO))
        assert [(each.list_id, each.task_id) for each in merged.conflicts] == [("l1", None)]


class TestTwoTasksThatExchangedTitles:
    def test_they_are_two_changes_not_yet_pulled(self) -> None:
        there = _google(replace(_ALPHA, title="Bravo"), replace(_BRAVO, title="Alpha"))
        assert unpulled_change_count(_REMOVED, there) == 2


class TestNoChangeAtGoogle:
    def test_it_holds_none(self) -> None:
        assert unpulled_change_count(_REMOVED, _google(_ALPHA, _BRAVO)) == 0

    def test_a_task_hidden_there_holds_none(self) -> None:
        hidden = replace(_ALPHA, hidden=True)
        assert unpulled_change_count(_REMOVED, _google(hidden, _BRAVO)) == 0


class TestATaskListKeptWithNoBase:
    def test_a_status_changed_at_google_is_not_seen(self) -> None:
        store = Store((), (RemovedList("l1", 2, "Errands", ("Alpha", "Bravo")),))
        done = _CHANGED["a status"]
        assert unpulled_change_count(store, _google(done, _BRAVO)) == 0
