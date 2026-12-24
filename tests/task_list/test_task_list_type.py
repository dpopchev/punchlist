"""Tests for the TaskList type -- built from one item of the lists answer of Google."""

import pytest

from punchlist.task_list import TaskList, TaskListError, task_list_from_json, task_list_to_json

pytestmark = pytest.mark.model

_ITEM: dict[str, object] = {
    "kind": "tasks#taskList",
    "id": "list-1",
    "etag": "e1",
    "title": "Home",
    "updated": "2026-01-02T03:04:05.000Z",
    "selfLink": "https://example.invalid/list-1",
}


def test_an_item_builds_a_task_list() -> None:
    assert task_list_from_json(_ITEM) == TaskList("list-1", "Home", "2026-01-02T03:04:05.000Z")


def test_an_absent_title_becomes_empty_text() -> None:
    assert task_list_from_json({"id": "list-1"}).title == ""


def test_an_absent_updated_becomes_empty_text() -> None:
    assert task_list_from_json({"id": "list-1"}).updated == ""


def test_a_value_that_is_no_object_is_refused() -> None:
    with pytest.raises(TaskListError):
        task_list_from_json(["list-1"])


def test_an_item_with_no_id_is_refused() -> None:
    with pytest.raises(TaskListError):
        task_list_from_json({"title": "Home"})


def test_a_title_that_is_no_text_is_refused() -> None:
    with pytest.raises(TaskListError):
        task_list_from_json({"id": "list-1", "title": 3})


def test_the_json_form_holds_the_keys_of_google() -> None:
    assert task_list_to_json(TaskList("list-1", "Home", "u")) == {
        "id": "list-1",
        "title": "Home",
        "updated": "u",
    }


def test_the_json_form_builds_the_same_task_list_back() -> None:
    task_list = TaskList("list-1", "Home", "2026-01-02T03:04:05.000Z")
    assert task_list_from_json(task_list_to_json(task_list)) == task_list
