"""The base a removed task list keeps: the entries of its tasks as the last pull brought them."""

import json
from typing import Any

import pytest

from punchlist.side import Side, settled_conflict
from punchlist.store import (
    RemovedList,
    Store,
    StoredList,
    StoreError,
    merged_store,
    pulled_store,
    store_from_text,
    store_to_text,
    with_removed_list,
    with_removed_task,
)
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(key: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_TASKS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"))


def _google(title: str, *tasks: Task) -> Store:
    """What Google lists: the one task list with that title and the tasks given."""
    return Store((StoredList(TaskList("l1", title, ""), tasks),))


_PULLED = pulled_store(Store(), _google("Errands", *_TASKS))
_REMOVED = with_removed_list(_PULLED, 0)

# A store as version 0.1.0 wrote it: the removed task list holds no base.
_WITH_NO_BASE = """{
  "format": 1,
  "lists": [],
  "removed": [
    {
      "id": "l1",
      "tasks": 2,
      "title": "Errands",
      "task_titles": [
        "Alpha",
        "Bravo"
      ]
    }
  ]
}
"""


def _entry() -> dict[str, Any]:
    """The entry of the removed task list as the store writes it."""
    return json.loads(store_to_text(_REMOVED))["removed"][0]


def _read(entry: dict[str, Any]) -> Store:
    """The store read from a file that holds that entry of a removed task list."""
    return store_from_text(json.dumps({"format": 1, "lists": [], "removed": [entry]}))


class TestTheBaseOfATaskListRemoved:
    def test_it_is_the_base_of_the_task_list(self) -> None:
        assert _REMOVED.removed[0].base == based_tasks(_TASKS)

    def test_it_keeps_the_entry_of_a_task_removed_here_before(self) -> None:
        store = with_removed_list(with_removed_task(_PULLED, 0, 0), 0)
        assert store.removed[0].base == based_tasks(_TASKS)


class TestTheTextOfTheBase:
    def test_it_is_written_under_the_key_base(self) -> None:
        assert [each["id"] for each in _entry()["base"]] == ["a", "b"]

    def test_it_is_read_back(self) -> None:
        assert store_from_text(store_to_text(_REMOVED)) == _REMOVED

    def test_an_entry_written_with_no_base_reads_none(self) -> None:
        assert store_from_text(_WITH_NO_BASE).removed == (
            RemovedList("l1", 2, "Errands", ("Alpha", "Bravo")),
        )

    def test_a_store_with_no_base_is_written_back_byte_for_byte(self) -> None:
        assert store_to_text(store_from_text(_WITH_NO_BASE)) == _WITH_NO_BASE

    def test_a_base_that_is_no_list_is_refused(self) -> None:
        with pytest.raises(StoreError):
            _read({**_entry(), "base": "a"})

    def test_an_entry_of_the_base_that_is_refused_refuses_the_store(self) -> None:
        with pytest.raises(StoreError):
            _read({**_entry(), "base": [{"id": "a"}]})


class TestTheBaseOfATaskListKeptRemoved:
    def test_it_is_the_base_of_what_google_holds(self) -> None:
        there = _google("Chores", *_TASKS)
        (conflict,) = merged_store(_REMOVED, there).conflicts
        kept = settled_conflict(_REMOVED, there, conflict, Side.HERE)
        assert kept.removed[0].base == based_tasks(_TASKS)
