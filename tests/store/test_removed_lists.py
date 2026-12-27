"""The memory of the task lists made and removed on this machine: their count, their text."""

import json
from typing import Any

import pytest

from punchlist.store import (
    RemovedList,
    Store,
    StoredList,
    StoreError,
    local_change_count,
    moved_down_store,
    moved_up_store,
    pulled_store,
    store_from_text,
    store_to_text,
    with_retitled_list,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())


_READ = Store(
    (
        StoredList(TaskList("l1", "One", ""), (_task("a"), _task("b"))),
        StoredList(TaskList("l2", "Two", ""), ()),
    )
)
_PULLED = pulled_store(Store(), _READ)
_ADDED = StoredList(TaskList("n1", "Fresh", ""), (), (), None)
_REMOVED = (RemovedList("l3", 2),)


def _with_removed(store: Store = _PULLED) -> Store:
    """The store with one removed task list that held two tasks."""
    return Store(store.lists, _REMOVED)


def _document(store: Store) -> dict[str, Any]:
    """The document of the store as it is written."""
    return json.loads(store_to_text(store))


class TestTheCountOfTheTaskListsRemoved:
    def test_one_with_no_task_counts_one(self) -> None:
        assert local_change_count(Store(_PULLED.lists, (RemovedList("l3", 0),))) == 1

    def test_one_with_two_tasks_counts_one_for_it_and_one_for_each_task(self) -> None:
        assert local_change_count(_with_removed()) == 3

    def test_two_count_the_sum(self) -> None:
        store = Store(_PULLED.lists, (RemovedList("l3", 2), RemovedList("l4", 0)))
        assert local_change_count(store) == 4

    def test_it_adds_to_the_changes_of_the_task_lists_held(self) -> None:
        store = with_toggled_task(_with_removed(), 0, 0)
        assert local_change_count(store) == 4

    def test_a_store_that_removed_none_counts_none(self) -> None:
        assert local_change_count(_PULLED) == 0


class TestTheCountOfTheTaskListsAdded:
    def test_one_counts_one(self) -> None:
        assert local_change_count(Store((*_PULLED.lists, _ADDED))) == 1

    def test_each_task_added_to_it_counts_one_more(self) -> None:
        added = StoredList(_ADDED.task_list, (_task("t"), _task("u")), (), None)
        assert local_change_count(Store((added,))) == 3

    def test_two_count_two(self) -> None:
        other = StoredList(TaskList("n2", "Other", ""), (), (), None)
        assert local_change_count(Store((_ADDED, other))) == 2

    def test_a_task_list_never_pulled_and_never_added_holds_none(self) -> None:
        assert local_change_count(Store((StoredList(TaskList("l1", "One", ""), ()),))) == 0

    def test_a_task_list_with_a_base_of_tasks_and_no_base_title_holds_none(self) -> None:
        stored = StoredList(TaskList("l1", "One", ""), (_task("a"),), based_tasks((_task("a"),)))
        assert local_change_count(Store((stored,))) == 0

    def test_a_task_list_a_pull_wrote_holds_none(self) -> None:
        assert local_change_count(Store((_PULLED.lists[1],))) == 0

    def test_a_rename_of_a_task_list_pulled_is_still_one(self) -> None:
        assert local_change_count(with_retitled_list(_PULLED, 0, "Zed")) == 1


class TestTheTextOfTheTaskListsRemoved:
    def test_a_store_that_removed_none_writes_no_such_key(self) -> None:
        assert "removed" not in _document(_PULLED)

    def test_the_key_holds_the_id_and_the_tasks_of_each(self) -> None:
        assert _document(_with_removed())["removed"] == [{"id": "l3", "tasks": 2}]

    def test_it_is_read_back(self) -> None:
        assert store_from_text(store_to_text(_with_removed())) == _with_removed()

    def test_a_store_written_before_reads_none(self) -> None:
        assert store_from_text(store_to_text(_PULLED)).removed == ()

    def test_the_number_of_the_format_stays_one(self) -> None:
        assert _document(_with_removed())["format"] == 1

    def test_a_key_that_is_no_list_is_refused(self) -> None:
        document = _document(_PULLED)
        document["removed"] = "l3"
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))

    def test_an_entry_with_no_id_is_refused(self) -> None:
        document = _document(_PULLED)
        document["removed"] = [{"tasks": 2}]
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))

    def test_an_entry_with_tasks_that_are_no_count_is_refused(self) -> None:
        document = _document(_PULLED)
        document["removed"] = [{"id": "l3", "tasks": -1}]
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))


class TestTheTextOfTheTaskListsAdded:
    def test_it_writes_an_empty_base(self) -> None:
        assert _document(Store((_ADDED,)))["lists"][0]["base"] == []

    def test_it_writes_the_base_title_as_null(self) -> None:
        assert _document(Store((_ADDED,)))["lists"][0]["base_title"] is None

    def test_it_is_read_back_with_no_base_title(self) -> None:
        assert store_from_text(store_to_text(Store((_ADDED,)))).lists[0].base_title is None

    def test_it_is_read_back_as_it_was(self) -> None:
        store = Store((*_PULLED.lists, _ADDED))
        assert store_from_text(store_to_text(store)) == store

    def test_it_still_counts_one_after_it_is_read_back(self) -> None:
        assert local_change_count(store_from_text(store_to_text(Store((_ADDED,))))) == 1

    def test_a_base_title_that_is_a_number_is_still_refused(self) -> None:
        document = _document(_PULLED)
        document["lists"][0]["base_title"] = 3
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))


class TestWhatKeepsThem:
    def test_moving_a_task_list_down_keeps_them(self) -> None:
        assert moved_down_store(_with_removed(), 0).removed == _REMOVED

    def test_moving_a_task_list_up_keeps_them(self) -> None:
        assert moved_up_store(_with_removed(), 1).removed == _REMOVED

    def test_retitling_a_task_list_keeps_them(self) -> None:
        assert with_retitled_list(_with_removed(), 0, "Zed").removed == _REMOVED

    def test_changing_a_task_keeps_them(self) -> None:
        assert with_toggled_task(_with_removed(), 0, 0).removed == _REMOVED

    def test_a_pull_that_goes_on_leaves_none(self) -> None:
        assert pulled_store(_with_removed(), _READ).removed == ()

    def test_a_pull_that_goes_on_leaves_no_task_list_added(self) -> None:
        store = Store((*_PULLED.lists, _ADDED))
        assert [stored.task_list.id for stored in pulled_store(store, _READ).lists] == ["l1", "l2"]
