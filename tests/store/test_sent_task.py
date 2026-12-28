"""The store after a task is sent to Google: the task as Google answered it, and its base entry."""

from dataclasses import replace

import pytest

from punchlist.store import (
    Change,
    Store,
    StoredList,
    list_is_made_here,
    list_is_renamed,
    local_changes,
    pulled_store,
    with_added_list,
    with_added_task,
    with_retitled_list,
    with_retitled_task,
    with_sent_task,
    with_toggled_task,
)
from punchlist.task import Mark, Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model

_SET_AT_GOOGLE = "2026-12-28T12:00:00.000Z"


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_TASKS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"))
_PULLED = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), _TASKS),
            StoredList(TaskList("l2", "Later", ""), (_task("c", "Charlie", "10"),)),
        )
    ),
)
_CHANGED = with_toggled_task(with_retitled_task(_PULLED, 0, 0, "Alpha now"), 0, 1)
_ANSWERED = replace(
    _TASKS[1], status=TaskStatus.COMPLETED, completed=_SET_AT_GOOGLE, updated=_SET_AT_GOOGLE
)


class TestATaskSent:
    @pytest.fixture
    def store(self) -> Store:
        return with_sent_task(_CHANGED, "l1", _ANSWERED)

    def test_the_store_holds_the_task_as_google_answered_it(self, store: Store) -> None:
        assert store.lists[0].tasks[1] == _ANSWERED

    def test_its_base_entry_is_the_entry_of_the_answered_task(self, store: Store) -> None:
        assert (store.lists[0].base or ())[1:] == based_tasks((_ANSWERED,))

    def test_its_change_is_gone_and_the_other_kept(self, store: Store) -> None:
        assert local_changes(store) == (Change(Mark.CHANGED, "Alpha now", "Errands"),)

    def test_the_other_task_list_is_as_it_was(self, store: Store) -> None:
        assert store.lists[1] == _CHANGED.lists[1]

    def test_the_task_keeps_its_place_in_the_tuple(self, store: Store) -> None:
        assert [task.id for task in store.lists[0].tasks] == ["a", "b"]


class TestAnAnswerThatDiffersFromWhatWasSent:
    def test_the_store_takes_what_google_holds_and_counts_no_change(self) -> None:
        trimmed = replace(_TASKS[0], title="Alpha now, as Google keeps it")
        store = with_sent_task(with_retitled_task(_PULLED, 0, 0, "Alpha now"), "l1", trimmed)
        assert local_changes(store) == ()


class TestWhatIsLeftAsItIs:
    def test_a_task_list_not_there_gives_the_very_same_store(self) -> None:
        assert with_sent_task(_CHANGED, "l9", _ANSWERED) is _CHANGED

    def test_a_task_list_with_no_base_gives_the_very_same_store(self) -> None:
        unpulled = Store((StoredList(TaskList("l1", "Errands", ""), _TASKS),))
        assert with_sent_task(unpulled, "l1", _ANSWERED) is unpulled

    def test_a_task_not_there_gives_the_very_same_store(self) -> None:
        assert with_sent_task(_CHANGED, "l1", replace(_ANSWERED, id="z")) is _CHANGED

    def test_a_task_added_here_with_no_entry_gives_the_very_same_store(self) -> None:
        added = with_added_task(_CHANGED, 0, 0, title="New", task_id="local-n", below=True)
        sent = _task("local-n", "New", "15")
        assert with_sent_task(added, "l1", sent) is added


class TestATaskListMadeHere:
    def test_one_added_here_is_made_here(self) -> None:
        store = with_added_list(_PULLED, 0, title="Fresh", list_id="local-f", below=True)
        assert list_is_made_here(store.lists[1])

    def test_one_a_pull_wrote_is_not(self) -> None:
        assert not list_is_made_here(_PULLED.lists[0])

    def test_one_with_no_base_is_not(self) -> None:
        assert not list_is_made_here(StoredList(TaskList("l1", "Errands", ""), _TASKS))


class TestATaskListRenamed:
    def test_one_given_another_title_here_is_renamed(self) -> None:
        assert list_is_renamed(with_retitled_list(_PULLED, 0, "Errands now").lists[0])

    def test_one_given_its_title_back_is_not(self) -> None:
        back = with_retitled_list(with_retitled_list(_PULLED, 0, "Errands now"), 0, "Errands")
        assert not list_is_renamed(back.lists[0])

    def test_one_made_here_is_not(self) -> None:
        store = with_added_list(_PULLED, 0, title="Fresh", list_id="local-f", below=True)
        assert not list_is_renamed(store.lists[1])
