"""The changes Google holds that the last pull did not bring: what Google lists now, held against
the base the store keeps, whatever was changed on this machine since."""

from dataclasses import replace

import pytest

from punchlist.store import (
    Store,
    StoredList,
    pulled_store,
    unpulled_change_count,
    with_added_list,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ERRANDS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"))
_LATER = (_task("e", "Delta", "10"),)
_GOOGLE = Store(
    (
        StoredList(TaskList("l1", "Errands", "t1"), _ERRANDS),
        StoredList(TaskList("l2", "Later", "t1"), _LATER),
    )
)
_PULLED = pulled_store(Store(), _GOOGLE)


def _google(*lists: StoredList) -> Store:
    """What Google lists: the task lists given, as a listing reads them, with no base."""
    return Store(lists)


def _errands(*tasks: Task, title: str = "Errands") -> StoredList:
    return StoredList(TaskList("l1", title, "t2"), tasks)


_LATER_AT_GOOGLE = StoredList(TaskList("l2", "Later", "t1"), _LATER)
_RETITLED_AT_GOOGLE = _google(
    _errands(replace(_ERRANDS[0], title="Other"), _ERRANDS[1]), _LATER_AT_GOOGLE
)


class TestGoogleHoldsWhatTheLastPullStored:
    def test_a_store_with_no_change_holds_none(self) -> None:
        assert unpulled_change_count(_PULLED, _GOOGLE) == 0

    def test_a_store_changed_here_holds_none(self) -> None:
        store = with_toggled_task(with_retitled_task(_PULLED, 0, 0, "Alpha now"), 0, 1)
        assert unpulled_change_count(store, _GOOGLE) == 0

    def test_a_task_deleted_here_holds_none(self) -> None:
        assert unpulled_change_count(with_removed_task(_PULLED, 0, 0), _GOOGLE) == 0

    def test_a_task_list_added_here_holds_none(self) -> None:
        store = with_added_list(_PULLED, 0, title="Fresh", list_id="local-fresh", below=True)
        assert unpulled_change_count(store, _GOOGLE) == 0

    def test_a_task_list_renamed_here_holds_none(self) -> None:
        assert unpulled_change_count(with_retitled_list(_PULLED, 0, "Zed"), _GOOGLE) == 0

    def test_a_task_list_deleted_here_holds_none(self) -> None:
        assert unpulled_change_count(with_removed_list(_PULLED, 0), _GOOGLE) == 0

    def test_an_updated_time_of_another_text_holds_none(self) -> None:
        google = _google(_errands(*_ERRANDS), _LATER_AT_GOOGLE)
        assert unpulled_change_count(_PULLED, google) == 0

    def test_a_task_hidden_at_google_holds_none(self) -> None:
        hidden = replace(_ERRANDS[0], hidden=True)
        google = _google(_errands(hidden, _ERRANDS[1]), _LATER_AT_GOOGLE)
        assert unpulled_change_count(_PULLED, google) == 0


class TestATaskChangedAtGoogle:
    def test_a_title_is_one(self) -> None:
        assert unpulled_change_count(_PULLED, _RETITLED_AT_GOOGLE) == 1

    def test_a_status_is_one(self) -> None:
        done = replace(_ERRANDS[0], status=TaskStatus.COMPLETED)
        google = _google(_errands(done, _ERRANDS[1]), _LATER_AT_GOOGLE)
        assert unpulled_change_count(_PULLED, google) == 1

    def test_notes_are_one(self) -> None:
        google = _google(_errands(replace(_ERRANDS[0], notes="n"), _ERRANDS[1]), _LATER_AT_GOOGLE)
        assert unpulled_change_count(_PULLED, google) == 1

    def test_a_due_date_is_one(self) -> None:
        due = replace(_ERRANDS[0], due="2027-01-01T00:00:00.000Z")
        google = _google(_errands(due, _ERRANDS[1]), _LATER_AT_GOOGLE)
        assert unpulled_change_count(_PULLED, google) == 1

    def test_a_parent_is_one(self) -> None:
        nested = replace(_ERRANDS[1], parent="a")
        google = _google(_errands(_ERRANDS[0], nested), _LATER_AT_GOOGLE)
        assert unpulled_change_count(_PULLED, google) == 1

    def test_two_positions_exchanged_are_two(self) -> None:
        swapped = (replace(_ERRANDS[0], position="20"), replace(_ERRANDS[1], position="10"))
        google = _google(_errands(*swapped), _LATER_AT_GOOGLE)
        assert unpulled_change_count(_PULLED, google) == 2

    def test_a_task_changed_on_both_sides_is_one(self) -> None:
        store = with_retitled_task(_PULLED, 0, 0, "Alpha here")
        assert unpulled_change_count(store, _RETITLED_AT_GOOGLE) == 1


class TestATaskAddedOrDeletedAtGoogle:
    def test_a_task_added_is_one(self) -> None:
        google = _google(_errands(*_ERRANDS, _task("n", "New", "30")), _LATER_AT_GOOGLE)
        assert unpulled_change_count(_PULLED, google) == 1

    def test_a_task_deleted_is_one(self) -> None:
        google = _google(_errands(_ERRANDS[0]), _LATER_AT_GOOGLE)
        assert unpulled_change_count(_PULLED, google) == 1

    def test_a_task_deleted_on_both_sides_is_one(self) -> None:
        google = _google(_errands(_ERRANDS[1]), _LATER_AT_GOOGLE)
        assert unpulled_change_count(with_removed_task(_PULLED, 0, 0), google) == 1


class TestATaskListChangedAtGoogle:
    def test_a_title_is_one(self) -> None:
        google = _google(_errands(*_ERRANDS, title="Chores"), _LATER_AT_GOOGLE)
        assert unpulled_change_count(_PULLED, google) == 1

    def test_one_added_is_one_and_one_for_each_of_its_tasks(self) -> None:
        added = StoredList(TaskList("l3", "New", "t1"), (_task("x", "X", "10"),))
        google = _google(_errands(*_ERRANDS), _LATER_AT_GOOGLE, added)
        assert unpulled_change_count(_PULLED, google) == 2

    def test_one_deleted_is_one_and_one_for_each_task_of_its_base(self) -> None:
        assert unpulled_change_count(_PULLED, _google(_LATER_AT_GOOGLE)) == 3

    def test_one_deleted_here_and_retitled_there_is_one(self) -> None:
        google = _google(_errands(*_ERRANDS, title="Chores"), _LATER_AT_GOOGLE)
        assert unpulled_change_count(with_removed_list(_PULLED, 0), google) == 1

    def test_one_renamed_and_deleted_here_with_nothing_changed_there_is_none(self) -> None:
        store = with_removed_list(with_retitled_list(_PULLED, 0, "Chores"), 0)
        assert unpulled_change_count(store, _GOOGLE) == 0

    def test_one_renamed_and_deleted_here_and_retitled_there_is_one(self) -> None:
        google = _google(_errands(*_ERRANDS, title="Other"), _LATER_AT_GOOGLE)
        store = with_removed_list(with_retitled_list(_PULLED, 0, "Chores"), 0)
        assert unpulled_change_count(store, google) == 1

    def test_one_deleted_here_with_a_task_added_there_is_one(self) -> None:
        google = _google(_errands(*_ERRANDS, _task("n", "New", "30")), _LATER_AT_GOOGLE)
        assert unpulled_change_count(with_removed_list(_PULLED, 0), google) == 1

    def test_one_deleted_on_both_sides_is_one_and_one_for_each_task_of_its_base(self) -> None:
        store = with_removed_list(_PULLED, 0)
        assert unpulled_change_count(store, _google(_LATER_AT_GOOGLE)) == 3
