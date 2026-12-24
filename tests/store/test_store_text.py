"""Tests for the text form of the Store -- counts, round trip and refusals; no file is touched."""

import json

import pytest

from punchlist.store import Store, StoredList, StoreError, store_from_text, store_to_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(identity: str) -> Task:
    return Task(
        id=identity,
        title=f"title {identity}",
        notes="",
        status=TaskStatus.NEEDS_ACTION,
        due=None,
        completed=None,
        updated="2026-01-02T03:04:05.000Z",
        parent=None,
        position="0001",
        hidden=False,
        links=(),
    )


_STORE = Store(
    (
        StoredList(TaskList("l1", "Home", "u1"), (_task("a"), _task("b"))),
        StoredList(TaskList("l2", "Work", "u2"), ()),
    )
)


def _text_with(**changes: object) -> str:
    return json.dumps({**json.loads(store_to_text(_STORE)), **changes})


def test_the_count_of_task_lists() -> None:
    assert _STORE.list_count == 2


def test_the_count_of_tasks_in_all_lists() -> None:
    assert _STORE.task_count == 2


def test_the_empty_store_holds_no_task_list() -> None:
    assert Store().list_count == 0


def test_the_text_builds_the_same_store_back() -> None:
    assert store_from_text(store_to_text(_STORE)) == _STORE


def test_the_text_ends_in_a_newline() -> None:
    assert store_to_text(_STORE).endswith("\n")


def test_the_same_store_gives_the_same_text() -> None:
    assert store_to_text(_STORE) == store_to_text(Store(_STORE.lists))


def test_the_text_carries_the_format_number_one() -> None:
    assert json.loads(store_to_text(_STORE))["format"] == 1


def test_text_that_is_no_json_is_refused() -> None:
    with pytest.raises(StoreError):
        store_from_text("not json")


def test_a_format_other_than_one_is_refused() -> None:
    with pytest.raises(StoreError):
        store_from_text(_text_with(format=2))


def test_text_with_no_lists_is_refused() -> None:
    with pytest.raises(StoreError):
        store_from_text(json.dumps({"format": 1}))


def test_a_list_with_no_tasks_key_is_refused() -> None:
    with pytest.raises(StoreError):
        store_from_text(json.dumps({"format": 1, "lists": [{"id": "l1"}]}))


def test_a_task_its_constructor_refuses_is_refused() -> None:
    raw = {"format": 1, "lists": [{"id": "l1", "title": "", "updated": "", "tasks": [{}]}]}
    with pytest.raises(StoreError):
        store_from_text(json.dumps(raw))
