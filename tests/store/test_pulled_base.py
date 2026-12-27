"""The store a pull leaves holds the base of each task list: the tasks as Google gave them."""

import pytest

from punchlist.store import (
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    with_moved_down_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, position: str, *, done: bool = False) -> Task:
    """An invented task whose title is its id."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, position, False, ())


_READ_TASKS = (_task("a", "1"), _task("b", "2", done=True))
_READ = Store(
    (
        StoredList(TaskList("l1", "One", ""), _READ_TASKS),
        StoredList(TaskList("l2", "Two", ""), (_task("x", "1"),)),
    )
)
_HELD_TASKS = (_task("a", "2"), _task("b", "1"))
_HELD = Store((StoredList(TaskList("l1", "One", ""), _HELD_TASKS, based_tasks(_HELD_TASKS)),))


class TestThePulledBase:
    def test_a_task_list_holds_the_base_of_the_tasks_google_gave(self) -> None:
        assert pulled_store(Store(), _READ).lists[0].base == based_tasks(_READ_TASKS)

    def test_every_task_list_holds_one(self) -> None:
        assert all(stored.base is not None for stored in pulled_store(Store(), _READ).lists)

    def test_a_task_list_with_no_task_holds_a_base_that_holds_none(self) -> None:
        read = Store((StoredList(TaskList("l1", "One", ""), ()),))
        assert pulled_store(Store(), read).lists[0].base == ()

    def test_a_task_list_held_takes_the_base_of_what_google_gave_not_the_held_one(self) -> None:
        assert pulled_store(_HELD, _READ).lists[0].base == based_tasks(_READ_TASKS)

    def test_a_task_list_keeps_the_tasks_google_gave(self) -> None:
        assert pulled_store(Store(), _READ).lists[0].tasks == _READ_TASKS


class TestAfterThePull:
    def test_the_store_holds_no_change(self) -> None:
        assert local_change_count(pulled_store(_HELD, _READ)) == 0

    def test_a_change_held_is_gone_from_the_count(self) -> None:
        held = with_toggled_task(_HELD, 0, 0)
        assert local_change_count(pulled_store(held, _READ)) == 0

    def test_a_task_marked_done_is_counted_until_the_next_pull(self) -> None:
        assert local_change_count(with_toggled_task(pulled_store(Store(), _READ), 0, 0)) == 1

    def test_a_task_moved_is_counted_as_two(self) -> None:
        open_pair = (_task("a", "1"), _task("b", "2"))
        read = Store((StoredList(TaskList("l1", "One", ""), open_pair),))
        assert local_change_count(with_moved_down_task(pulled_store(Store(), read), 0, 0)) == 2
