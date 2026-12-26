"""The title of a task list: its change, the base title a pull writes, the count of the renames."""

import json
from typing import Any

import pytest

from punchlist.store import (
    Store,
    StoredList,
    StoreError,
    local_change_count,
    moved_down_store,
    pulled_store,
    store_from_text,
    store_to_text,
    with_retitled_list,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())


_READ = Store(
    (
        StoredList(TaskList("l1", "One", "2026-01-01T00:00:00.000Z"), (_task("a"), _task("b"))),
        StoredList(TaskList("l2", "Two", ""), (_task("x"),)),
    )
)
_PULLED = pulled_store(Store(), _READ)


def _document() -> dict[str, Any]:
    """The document of the pulled store as it is written."""
    return json.loads(store_to_text(_PULLED))


def _titles(store: Store) -> list[str]:
    """The titles of the task lists, in order."""
    return [stored.task_list.title for stored in store.lists]


class TestTheTaskListRetitled:
    def test_the_task_list_takes_the_title(self) -> None:
        assert _titles(with_retitled_list(_PULLED, 0, "Zed")) == ["Zed", "Two"]

    def test_the_second_task_list_is_reached(self) -> None:
        assert _titles(with_retitled_list(_PULLED, 1, "Zed")) == ["One", "Zed"]

    def test_the_id_and_the_updated_time_are_as_they_were(self) -> None:
        task_list = with_retitled_list(_PULLED, 0, "Zed").lists[0].task_list
        assert (task_list.id, task_list.updated) == ("l1", "2026-01-01T00:00:00.000Z")

    def test_the_tasks_the_base_and_the_base_title_are_as_they_were(self) -> None:
        stored = with_retitled_list(_PULLED, 0, "Zed").lists[0]
        before = _PULLED.lists[0]
        assert (stored.tasks, stored.base, stored.base_title) == (
            before.tasks,
            before.base,
            before.base_title,
        )

    def test_the_other_task_list_is_as_it_was(self) -> None:
        assert with_retitled_list(_PULLED, 0, "Zed").lists[1] == _PULLED.lists[1]

    def test_an_index_that_is_not_there_gives_the_same_store(self) -> None:
        assert with_retitled_list(_PULLED, 2, "Zed") is _PULLED

    def test_a_negative_index_gives_the_same_store(self) -> None:
        assert with_retitled_list(_PULLED, -1, "Zed") is _PULLED

    def test_the_title_it_holds_already_gives_the_same_store(self) -> None:
        assert with_retitled_list(_PULLED, 0, "One") is _PULLED


class TestTheBaseTitleOfAPull:
    def test_a_pulled_task_list_holds_its_title_as_google_gave_it(self) -> None:
        assert [stored.base_title for stored in _PULLED.lists] == ["One", "Two"]

    def test_a_task_list_held_takes_the_title_google_gave_not_the_held_one(self) -> None:
        held = with_retitled_list(_PULLED, 0, "Zed")
        assert pulled_store(held, _READ).lists[0].base_title == "One"

    def test_a_task_list_never_pulled_holds_none(self) -> None:
        assert StoredList(TaskList("l1", "One", ""), ()).base_title is None


class TestTheTextOfTheBaseTitle:
    def test_a_task_list_with_one_writes_the_key(self) -> None:
        assert _document()["lists"][0]["base_title"] == "One"

    def test_a_task_list_with_none_writes_no_such_key(self) -> None:
        text = store_to_text(Store((StoredList(TaskList("l1", "One", ""), ()),)))
        assert "base_title" not in json.loads(text)["lists"][0]

    def test_it_is_read_back(self) -> None:
        assert store_from_text(store_to_text(_PULLED)) == _PULLED

    def test_it_is_read_back_beside_a_title_changed(self) -> None:
        renamed = with_retitled_list(_PULLED, 0, "Zed")
        assert store_from_text(store_to_text(renamed)).lists[0].base_title == "One"

    def test_a_base_title_that_is_no_text_is_refused(self) -> None:
        document = _document()
        document["lists"][0]["base_title"] = 3
        with pytest.raises(StoreError):
            store_from_text(json.dumps(document))

    def test_the_number_of_the_format_stays_one(self) -> None:
        assert _document()["format"] == 1


class TestAStoreWrittenBefore:
    def _old(self) -> Store:
        """The pulled store as a version before the base title wrote it, read now."""
        document = _document()
        for stored in document["lists"]:
            del stored["base_title"]
        return store_from_text(json.dumps(document))

    def test_a_task_list_with_a_base_takes_its_title_as_the_base_title(self) -> None:
        assert [stored.base_title for stored in self._old().lists] == ["One", "Two"]

    def test_it_holds_no_change(self) -> None:
        assert local_change_count(self._old()) == 0

    def test_a_rename_after_it_is_read_is_one_change(self) -> None:
        assert local_change_count(with_retitled_list(self._old(), 0, "Zed")) == 1

    def test_a_task_list_with_no_base_holds_no_base_title(self) -> None:
        document = _document()
        del document["lists"][0]["base"]
        del document["lists"][0]["base_title"]
        assert store_from_text(json.dumps(document)).lists[0].base_title is None


class TestTheCountOfTheRenames:
    def test_a_store_as_it_was_pulled_holds_none(self) -> None:
        assert local_change_count(_PULLED) == 0

    def test_a_rename_is_one_change(self) -> None:
        assert local_change_count(with_retitled_list(_PULLED, 0, "Zed")) == 1

    def test_two_renames_are_two(self) -> None:
        store = with_retitled_list(with_retitled_list(_PULLED, 0, "Zed"), 1, "Yak")
        assert local_change_count(store) == 2

    def test_a_rename_twice_is_one(self) -> None:
        store = with_retitled_list(with_retitled_list(_PULLED, 0, "Zed"), 0, "Yak")
        assert local_change_count(store) == 1

    def test_a_rename_edited_back_is_none(self) -> None:
        store = with_retitled_list(with_retitled_list(_PULLED, 0, "Zed"), 0, "One")
        assert local_change_count(store) == 0

    def test_a_rename_and_a_task_marked_done_are_two(self) -> None:
        store = with_toggled_task(with_retitled_list(_PULLED, 0, "Zed"), 0, 0)
        assert local_change_count(store) == 2

    def test_a_task_list_with_no_base_holds_none(self) -> None:
        store = Store((StoredList(TaskList("l1", "One", ""), ()),))
        assert local_change_count(with_retitled_list(store, 0, "Zed")) == 0

    def test_a_task_list_moved_changes_no_count(self) -> None:
        assert local_change_count(moved_down_store(with_retitled_list(_PULLED, 0, "Zed"), 0)) == 1
