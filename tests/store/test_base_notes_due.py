"""A store written before the base held notes and due dates is read as holding none changed."""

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

_DUE = "2027-01-15T00:00:00.000Z"


def _task(id: str, notes: str, due: str | None) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, notes, TaskStatus.NEEDS_ACTION, due, None, "", None, "10", False, ())


_TASKS = (_task("a", "First\nSecond", _DUE), _task("b", "", None))
_STORE = pulled_store(Store(), Store((StoredList(TaskList("l1", "One", ""), _TASKS),)))


def _document() -> dict[str, Any]:
    """The document of the store as it is written now."""
    return json.loads(store_to_text(_STORE))


def _without(*keys: str) -> dict[str, Any]:
    """The document of the store as a version before the base held those keys wrote it."""
    document = _document()
    for entry in document["lists"][0]["base"]:
        for key in keys:
            entry.pop(key, None)
    return document


class TestTheTextOfTheNotesAndTheDueDates:
    def test_every_entry_writes_its_notes(self) -> None:
        entries = _document()["lists"][0]["base"]
        assert [entry.get("notes") for entry in entries] == ["First\nSecond", ""]

    def test_every_entry_writes_its_due_date(self) -> None:
        entries = _document()["lists"][0]["base"]
        assert [entry.get("due", "absent") for entry in entries] == [_DUE, None]

    def test_they_are_read_back(self) -> None:
        assert store_from_text(store_to_text(_STORE)) == _STORE

    def test_notes_that_are_no_text_are_refused(self) -> None:
        document = _document()
        document["lists"][0]["base"][0]["notes"] = 3
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))

    def test_a_due_date_that_is_no_text_is_refused(self) -> None:
        document = _document()
        document["lists"][0]["base"][0]["due"] = 3
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))

    def test_the_format_of_the_store_stays_1(self) -> None:
        assert _document()["format"] == 1


class TestAStoreWrittenBefore:
    def test_the_entries_take_the_notes_and_the_due_dates_of_the_tasks(self) -> None:
        assert store_from_text(json.dumps(_without("notes", "due"))) == _STORE

    def test_it_holds_no_change(self) -> None:
        assert local_change_count(store_from_text(json.dumps(_without("notes", "due")))) == 0

    def test_one_written_before_the_titles_too_holds_no_change(self) -> None:
        text = json.dumps(_without("title", "notes", "due"))
        assert local_change_count(store_from_text(text)) == 0

    def test_notes_changed_since_count_one_against_what_they_were(self) -> None:
        document = _without("notes", "due")
        document["lists"][0]["tasks"][0]["notes"] = "Other"
        document["lists"][0]["base"][0]["notes"] = "First\nSecond"
        assert local_change_count(store_from_text(json.dumps(document))) == 1

    def test_a_due_date_changed_since_counts_one_against_what_it_was(self) -> None:
        document = _without("notes", "due")
        document["lists"][0]["tasks"][0]["due"] = None
        document["lists"][0]["base"][0]["due"] = _DUE
        assert local_change_count(store_from_text(json.dumps(document))) == 1

    def test_the_text_it_writes_after_holds_the_notes_and_the_due_dates(self) -> None:
        text = store_to_text(store_from_text(json.dumps(_without("notes", "due"))))
        assert json.loads(text) == _document()
