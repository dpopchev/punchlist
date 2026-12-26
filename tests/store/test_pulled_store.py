"""The store a pull leaves: what Google gave, in the places the store held its task lists."""

import pytest

from punchlist.store import Store, StoredList, pulled_store
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str) -> Task:
    """An invented task."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())


def _store(*ids: str, title: str = "", task: str = "") -> Store:
    """A store of one task list per id, titled by `title` or by its id, with `task` if given."""
    return Store(
        tuple(StoredList(TaskList(i, title or i, ""), (_task(task),) if task else ()) for i in ids)
    )


def _ids(store: Store) -> list[str]:
    """The ids of the task lists of the store, in its order."""
    return [stored.task_list.id for stored in store.lists]


def test_the_task_lists_held_keep_their_places_whatever_order_google_gives() -> None:
    assert _ids(pulled_store(_store("b", "a", "c"), _store("a", "b", "c"))) == ["b", "a", "c"]


def test_a_task_list_new_at_google_is_put_last() -> None:
    assert _ids(pulled_store(_store("b", "a"), _store("a", "c", "b"))) == ["b", "a", "c"]


def test_two_new_task_lists_are_put_last_in_the_order_google_gives_them() -> None:
    assert _ids(pulled_store(_store("b"), _store("d", "b", "c"))) == ["b", "d", "c"]


def test_a_task_list_deleted_at_google_is_gone() -> None:
    assert _ids(pulled_store(_store("b", "a", "c"), _store("a", "c"))) == ["a", "c"]


def test_the_others_keep_their_places_beside_a_deleted_and_a_new_one() -> None:
    assert _ids(pulled_store(_store("c", "b", "a"), _store("d", "a", "c"))) == ["c", "a", "d"]


def test_no_task_list_read_gives_the_empty_store() -> None:
    assert pulled_store(_store("a", "b"), Store()) == Store()


def test_a_store_that_held_none_takes_the_order_google_gives() -> None:
    assert _ids(pulled_store(Store(), _store("b", "a"))) == ["b", "a"]


def test_a_task_list_kept_holds_the_title_and_the_tasks_google_gave() -> None:
    held = _store("a", title="held", task="old")
    read = _store("a", title="read", task="new")
    kept = pulled_store(held, read).lists[0]
    assert (kept.task_list, kept.tasks) == (read.lists[0].task_list, read.lists[0].tasks)
