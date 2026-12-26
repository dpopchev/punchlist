"""A store written before the base held titles is read as holding none changed."""

import json
from typing import Any

import pytest

from punchlist.store import (
    Store,
    StoredList,
    StoreError,
    local_change_count,
    pulled_store,
    store_from_text,
    store_to_text,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, title: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "10", False, ())


_TASKS = (_task("a", "Alpha"), _task("b", "Bravo"))
_STORE = pulled_store(Store(), Store((StoredList(TaskList("l1", "One", ""), _TASKS),)))


def _document() -> dict[str, Any]:
    """The document of the store as it is written now."""
    return json.loads(store_to_text(_STORE))


def _without_titles() -> str:
    """The text of the store as a version before the titles of the base wrote it."""
    document = _document()
    for entry in document["lists"][0]["base"]:
        entry.pop("title")
    return json.dumps(document)


class TestTheTextOfTheTitles:
    def test_every_entry_writes_its_title(self) -> None:
        entries = _document()["lists"][0]["base"]
        assert [entry["title"] for entry in entries] == ["Alpha", "Bravo"]

    def test_the_titles_are_read_back(self) -> None:
        assert store_from_text(store_to_text(_STORE)) == _STORE

    def test_a_title_that_is_no_text_is_refused(self) -> None:
        document = _document()
        document["lists"][0]["base"][0]["title"] = 3
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))


class TestAStoreWrittenBefore:
    def test_the_entries_take_the_titles_of_the_tasks(self) -> None:
        assert store_from_text(_without_titles()) == _STORE

    def test_it_holds_no_change(self) -> None:
        assert local_change_count(store_from_text(_without_titles())) == 0

    def test_a_task_retitled_since_is_one_change_against_what_it_was(self) -> None:
        document = json.loads(_without_titles())
        document["lists"][0]["tasks"][0]["title"] = "Zed"
        document["lists"][0]["base"][0]["title"] = "Alpha"
        assert local_change_count(store_from_text(json.dumps(document))) == 1

    def test_the_text_it_writes_after_holds_the_titles(self) -> None:
        text = store_to_text(store_from_text(_without_titles()))
        assert json.loads(text) == _document()
