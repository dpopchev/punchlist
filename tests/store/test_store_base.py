"""The base of a stored task list: its text, its refusals, the count of the changes it shows."""

import json

import pytest

from punchlist.store import (
    Store,
    StoredList,
    StoreError,
    local_change_count,
    moved_down_store,
    moved_up_store,
    store_from_text,
    store_to_text,
    with_moved_down_task,
    with_moved_up_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, position: str, *, done: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, position, False, ())


def _based(id: str, tasks: tuple[Task, ...]) -> StoredList:
    """A task list whose base is its tasks as they stand."""
    return StoredList(TaskList(id, id, ""), tasks, based_tasks(tasks), id)


_ONE = (_task("a", "1"), _task("b", "2"))
_STORE = Store((_based("l1", _ONE), _based("l2", (_task("x", "1"),))))
_ENTRY = {
    "id": "a",
    "status": "needsAction",
    "parent": None,
    "position": "1",
    "title": "a",
    "notes": "",
    "due": None,
}


def _text_with_base(base: object) -> str:
    """The text of a store of one task list, whose key base is the given value."""
    document = json.loads(store_to_text(Store((StoredList(TaskList("l1", "One", ""), _ONE),))))
    document["lists"][0]["base"] = base
    return json.dumps(document)


class TestTheTextOfTheBase:
    def test_a_base_is_read_back(self) -> None:
        assert store_from_text(store_to_text(_STORE)) == _STORE

    def test_a_task_list_with_no_base_writes_no_such_key(self) -> None:
        text = store_to_text(Store((StoredList(TaskList("l1", "One", ""), _ONE),)))
        assert "base" not in json.loads(text)["lists"][0]

    def test_a_task_list_with_a_base_writes_one_entry_per_task(self) -> None:
        text = store_to_text(Store((_based("l1", _ONE),)))
        assert json.loads(text)["lists"][0]["base"][0] == _ENTRY

    def test_a_text_with_no_such_key_holds_no_base(self) -> None:
        text = store_to_text(Store((StoredList(TaskList("l1", "One", ""), _ONE),)))
        assert store_from_text(text).lists[0].base is None

    def test_an_empty_base_is_a_base_that_holds_no_task(self) -> None:
        assert store_from_text(_text_with_base([])).lists[0].base == ()

    def test_the_number_of_the_format_stays_one(self) -> None:
        assert json.loads(store_to_text(_STORE))["format"] == 1


class TestABadBaseIsRefused:
    @pytest.mark.parametrize(
        "base",
        [
            None,
            "a",
            {"id": "a"},
            ["a"],
            [{**_ENTRY, "id": None}],
            [{"status": "needsAction", "parent": None, "position": "1"}],
            [{**_ENTRY, "status": "done"}],
            [{**_ENTRY, "position": 1}],
            [{**_ENTRY, "parent": 3}],
        ],
    )
    def test_the_store_error_is_raised(self, base: object) -> None:
        with pytest.raises(StoreError):
            store_from_text(_text_with_base(base))


class TestTheCountOfTheLocalChanges:
    def test_a_store_with_no_base_holds_none(self) -> None:
        assert local_change_count(Store((StoredList(TaskList("l1", "One", ""), _ONE),))) == 0

    def test_a_store_as_it_was_pulled_holds_none(self) -> None:
        assert local_change_count(_STORE) == 0

    def test_a_task_marked_done_is_one(self) -> None:
        assert local_change_count(with_toggled_task(_STORE, 0, 0)) == 1

    def test_a_moved_pair_is_two(self) -> None:
        assert local_change_count(with_moved_down_task(_STORE, 0, 0)) == 2

    def test_the_changes_of_every_task_list_are_summed(self) -> None:
        store = with_toggled_task(with_toggled_task(_STORE, 0, 0), 1, 0)
        assert local_change_count(store) == 2

    def test_a_task_list_moved_changes_no_count(self) -> None:
        assert local_change_count(moved_down_store(_STORE, 0)) == 0


class TestTheBaseIsKept:
    def test_by_the_toggle(self) -> None:
        assert with_toggled_task(_STORE, 0, 0).lists[0].base == _STORE.lists[0].base

    def test_by_the_move_of_a_task_down(self) -> None:
        assert with_moved_down_task(_STORE, 0, 0).lists[0].base == _STORE.lists[0].base

    def test_by_the_move_of_a_task_up(self) -> None:
        assert with_moved_up_task(_STORE, 0, 1).lists[0].base == _STORE.lists[0].base

    def test_by_the_move_of_a_task_list_down(self) -> None:
        assert moved_down_store(_STORE, 0).lists[1].base == _STORE.lists[0].base

    def test_by_the_move_of_a_task_list_up(self) -> None:
        assert moved_up_store(_STORE, 1).lists[0].base == _STORE.lists[1].base
