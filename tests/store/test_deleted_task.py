"""The store after a task deleted here is deleted at Google: its entry in the base goes."""

import pytest

from punchlist.store import (
    Change,
    Store,
    StoredList,
    local_changes,
    pulled_store,
    with_deleted_task,
    with_removed_task,
    with_retitled_task,
)
from punchlist.task import Mark, Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_TASKS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("c", "Charlie", "30"))
_PULLED = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), _TASKS),
            StoredList(TaskList("l2", "Later", ""), (_task("d", "Delta", "10"),)),
        )
    ),
)
_DELETED = with_removed_task(with_removed_task(_PULLED, 0, 0), 0, 1)


class TestATaskDeleted:
    @pytest.fixture
    def store(self) -> Store:
        return with_deleted_task(_DELETED, "l1", "a")

    def test_its_entry_is_gone_from_the_base(self, store: Store) -> None:
        assert [entry.id for entry in store.lists[0].base or ()] == ["b", "c"]

    def test_the_other_deletion_is_kept(self, store: Store) -> None:
        assert local_changes(store) == (Change(Mark.DELETED, "Charlie", "Errands"),)

    def test_the_tasks_are_as_they_were(self, store: Store) -> None:
        assert store.lists[0].tasks == _DELETED.lists[0].tasks

    def test_the_other_task_list_is_as_it_was(self, store: Store) -> None:
        assert store.lists[1] == _DELETED.lists[1]


class TestWhatIsLeftAsItIs:
    def test_a_task_list_not_there_gives_the_very_same_store(self) -> None:
        assert with_deleted_task(_DELETED, "l9", "a") is _DELETED

    def test_a_task_list_with_no_base_gives_the_very_same_store(self) -> None:
        unpulled = Store((StoredList(TaskList("l1", "Errands", ""), _TASKS),))
        assert with_deleted_task(unpulled, "l1", "a") is unpulled

    def test_an_entry_not_there_gives_the_very_same_store(self) -> None:
        assert with_deleted_task(_DELETED, "l1", "z") is _DELETED

    def test_a_task_still_there_keeps_its_entry(self) -> None:
        changed = with_retitled_task(_PULLED, 0, 0, "Alpha now")
        assert with_deleted_task(changed, "l1", "a") is changed
