"""The titles a removed task list keeps: its own and those of the tasks its base held."""

import json
from dataclasses import replace
from typing import Any

import pytest

from punchlist.store import (
    RemovedList,
    Store,
    StoredList,
    StoreError,
    pulled_store,
    store_from_text,
    store_to_text,
    with_removed_list,
    with_retitled_list,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, title: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())


_READ = Store(
    (StoredList(TaskList("l1", "Errands", ""), (_task("a", "Alpha"), _task("b", "Bravo"))),)
)
_PULLED = pulled_store(Store(), _READ)
_GONE = RemovedList("l1", 2, "Errands", ("Alpha", "Bravo"))


def _document(store: Store) -> dict[str, Any]:
    """The document of the store as it is written."""
    return json.loads(store_to_text(store))


class TestTheTitlesOfATaskListRemoved:
    def test_it_keeps_the_title_of_the_task_list(self) -> None:
        assert with_removed_list(_PULLED, 0).removed[0].title == "Errands"

    def test_it_keeps_the_titles_of_the_tasks_of_its_base_in_their_order(self) -> None:
        assert with_removed_list(_PULLED, 0).removed[0].task_titles == ("Alpha", "Bravo")

    def test_it_keeps_the_title_of_the_last_pull_when_it_was_renamed_here_before(self) -> None:
        store = with_retitled_list(_PULLED, 0, "Zed")
        assert with_removed_list(store, 0).removed[0].title == "Errands"

    def test_it_keeps_the_task_titles_of_the_last_pull_when_it_was_renamed_here_before(
        self,
    ) -> None:
        store = with_retitled_list(_PULLED, 0, "Zed")
        assert with_removed_list(store, 0).removed[0].task_titles == ("Alpha", "Bravo")

    def test_it_keeps_the_title_it_holds_when_the_pull_kept_no_base_title(self) -> None:
        pulled = replace(_PULLED.lists[0], base_title=None, task_list=TaskList("l1", "Zed", ""))
        assert with_removed_list(Store((pulled,)), 0).removed[0].title == "Zed"


class TestTheTextOfTheTitles:
    def test_the_key_holds_the_title(self) -> None:
        assert _document(Store((), (_GONE,)))["removed"][0]["title"] == "Errands"

    def test_the_key_holds_the_titles_of_the_tasks(self) -> None:
        assert _document(Store((), (_GONE,)))["removed"][0]["task_titles"] == ["Alpha", "Bravo"]

    def test_they_are_read_back(self) -> None:
        assert store_from_text(store_to_text(Store((), (_GONE,)))).removed == (_GONE,)

    def test_an_entry_of_a_store_written_before_reads_no_title_and_no_task_titles(self) -> None:
        document = _document(Store((), (_GONE,)))
        document["removed"] = [{"id": "l1", "tasks": 2}]
        assert store_from_text(json.dumps(document)).removed == (RemovedList("l1", 2),)

    def test_a_title_that_is_no_text_is_refused(self) -> None:
        document = _document(Store((), (_GONE,)))
        document["removed"][0]["title"] = 3
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))

    def test_task_titles_that_are_no_list_are_refused(self) -> None:
        document = _document(Store((), (_GONE,)))
        document["removed"][0]["task_titles"] = "Alpha"
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))

    def test_a_task_title_that_is_no_text_is_refused(self) -> None:
        document = _document(Store((), (_GONE,)))
        document["removed"][0]["task_titles"] = ["Alpha", 2]
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))
