"""The store after a push sent a task list: one made here takes the id Google made, one renamed
here takes the title Google answered, and one removed here and deleted at Google is forgotten."""

import pytest

from punchlist.store import (
    Change,
    RemovedList,
    Store,
    StoredList,
    list_is_made_here,
    local_changes,
    pulled_store,
    store_from_text,
    store_to_text,
    with_added_list,
    with_added_task,
    with_deleted_list,
    with_inserted_list,
    with_removed_list,
    with_retitled_list,
    with_sent_list,
)
from punchlist.task import Mark, Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_PULLED = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), (_task("a", "Alpha", "10"),)),
            StoredList(TaskList("l2", "Later", ""), (_task("b", "Bravo", "10"),)),
            StoredList(TaskList("l3", "Old", ""), (_task("c", "Charlie", "10"),)),
        )
    ),
)
_ADDED = with_added_task(
    with_added_list(_PULLED, 0, title="Fresh", list_id="local-fresh", below=True),
    1,
    0,
    title="Golf",
    task_id="local-golf",
    below=True,
)
_MADE = TaskList("g-list", "Fresh", "2026-12-28T12:00:00.000Z")


class TestATaskListMadeAtGoogle:
    @pytest.fixture
    def store(self) -> Store:
        return with_inserted_list(_ADDED, "local-fresh", _MADE)

    def test_it_takes_the_task_list_google_answered_in_its_place(self, store: Store) -> None:
        assert store.lists[1].task_list == _MADE

    def test_it_is_no_longer_made_here(self, store: Store) -> None:
        assert not list_is_made_here(store.lists[1])

    def test_it_is_no_longer_made_here_once_saved_and_read_again(self, store: Store) -> None:
        assert not list_is_made_here(store_from_text(store_to_text(store)).lists[1])

    def test_its_base_title_is_the_title_google_answered(self, store: Store) -> None:
        assert store.lists[1].base_title == "Fresh"

    def test_its_base_stays_empty(self, store: Store) -> None:
        assert store.lists[1].base == ()

    def test_its_tasks_are_left_as_tasks_added_to_it(self, store: Store) -> None:
        assert local_changes(store) == (Change(Mark.ADDED, "Golf", "Fresh"),)

    def test_the_other_task_lists_are_as_they_were(self, store: Store) -> None:
        assert (store.lists[0], store.lists[2:]) == (_ADDED.lists[0], _ADDED.lists[2:])


class TestATaskListMadeAtGoogleThatIsLeftAsItIs:
    def test_a_task_list_not_there_gives_the_very_same_store(self) -> None:
        assert with_inserted_list(_ADDED, "local-other", _MADE) is _ADDED

    def test_a_task_list_a_pull_wrote_gives_the_very_same_store(self) -> None:
        assert with_inserted_list(_ADDED, "l1", _MADE) is _ADDED

    def test_an_answer_of_the_id_of_another_task_list_gives_the_very_same_store(self) -> None:
        assert with_inserted_list(_ADDED, "local-fresh", TaskList("l2", "Fresh", "")) is _ADDED

    def test_an_answer_of_the_id_of_a_task_list_removed_gives_the_very_same_store(self) -> None:
        removed = with_removed_list(_ADDED, 3)
        assert with_inserted_list(removed, "local-fresh", TaskList("l3", "Fresh", "")) is removed


_RENAMED = with_retitled_list(_PULLED, 1, "Later on")
_SENT = TaskList("l2", "Later on", "2026-12-28T12:00:00.000Z")


class TestATaskListRenamedAtGoogle:
    @pytest.fixture
    def store(self) -> Store:
        return with_sent_list(_RENAMED, _SENT)

    def test_it_takes_the_task_list_google_answered(self, store: Store) -> None:
        assert store.lists[1].task_list == _SENT

    def test_its_base_title_is_the_title_google_answered(self, store: Store) -> None:
        assert store.lists[1].base_title == "Later on"

    def test_the_store_holds_no_change(self, store: Store) -> None:
        assert local_changes(store) == ()

    def test_its_tasks_and_its_base_are_as_they_were(self, store: Store) -> None:
        assert (store.lists[1].tasks, store.lists[1].base) == (
            _RENAMED.lists[1].tasks,
            _RENAMED.lists[1].base,
        )

    def test_the_other_task_lists_are_as_they_were(self, store: Store) -> None:
        assert (store.lists[0], store.lists[2]) == (_RENAMED.lists[0], _RENAMED.lists[2])

    def test_a_title_google_keeps_otherwise_is_taken_with_no_change(self) -> None:
        store = with_sent_list(_RENAMED, TaskList("l2", "Later on, trimmed", ""))
        assert local_changes(store) == ()


class TestATaskListRenamedThatIsLeftAsItIs:
    def test_a_task_list_not_there_gives_the_very_same_store(self) -> None:
        assert with_sent_list(_RENAMED, TaskList("l9", "Later on", "")) is _RENAMED

    def test_a_task_list_made_here_gives_the_very_same_store(self) -> None:
        assert with_sent_list(_ADDED, TaskList("local-fresh", "Fresh", "")) is _ADDED


_REMOVED = with_removed_list(with_removed_list(_PULLED, 2), 1)


class TestATaskListDeletedAtGoogle:
    @pytest.fixture
    def store(self) -> Store:
        return with_deleted_list(_REMOVED, "l3")

    def test_it_is_no_longer_kept_as_removed(self, store: Store) -> None:
        gone = RemovedList("l2", 1, "Later", ("Bravo",), _PULLED.lists[1].base)
        assert store.removed == (gone,)

    def test_the_store_holds_no_change_of_it(self, store: Store) -> None:
        assert local_changes(store) == (
            Change(Mark.DELETED, "Later", None),
            Change(Mark.DELETED, "Bravo", "Later"),
        )

    def test_the_task_lists_held_are_as_they_were(self, store: Store) -> None:
        assert store.lists == _REMOVED.lists

    def test_an_id_no_task_list_removed_holds_gives_the_very_same_store(self) -> None:
        assert with_deleted_list(_REMOVED, "l1") is _REMOVED
