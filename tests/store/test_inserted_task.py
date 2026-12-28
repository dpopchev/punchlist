"""The store after a task added here is made at Google: the task as Google answered it, in the place
of the local one, its base entry, and the subtasks added under it."""

from dataclasses import replace

import pytest

from punchlist.store import (
    Store,
    StoredList,
    local_changes,
    pulled_store,
    with_added_task,
    with_inserted_task,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model

_SET_AT_GOOGLE = "2026-12-28T12:00:00.000Z"


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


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
_ADDED = with_added_task(_PULLED, 0, 0, title="Golf", task_id="local-golf", below=True)
_ANSWERED = replace(
    _task("g1", "Golf", "15"), position="00000000000000000015", updated=_SET_AT_GOOGLE
)


class TestATaskInserted:
    @pytest.fixture
    def store(self) -> Store:
        return with_inserted_task(_ADDED, "l1", "local-golf", _ANSWERED)

    def test_the_store_holds_the_task_as_google_answered_it(self, store: Store) -> None:
        assert store.lists[0].tasks[-1] == _ANSWERED

    def test_the_local_task_is_gone(self, store: Store) -> None:
        assert "local-golf" not in [task.id for task in store.lists[0].tasks]

    def test_its_base_entry_is_the_entry_of_the_answered_task(self, store: Store) -> None:
        assert (store.lists[0].base or ())[-1:] == based_tasks((_ANSWERED,))

    def test_the_store_holds_no_change(self, store: Store) -> None:
        assert local_changes(store) == ()

    def test_the_other_task_list_is_as_it_was(self, store: Store) -> None:
        assert store.lists[1] == _ADDED.lists[1]

    def test_the_task_keeps_its_place_in_the_tuple(self, store: Store) -> None:
        assert [task.id for task in store.lists[0].tasks] == ["a", "b", "g1"]


class TestASubtaskAddedUnderATaskInserted:
    @pytest.fixture
    def store(self) -> Store:
        """Golf added below Alpha, and a task added right below it, then made its subtask by
        holding its parent as the id of Golf, as the view leaves a task indented."""
        child = _task("local-hotel", "Hotel", "5", "local-golf")
        added = replace(
            _ADDED,
            lists=(
                replace(_ADDED.lists[0], tasks=(*_ADDED.lists[0].tasks, child)),
                _ADDED.lists[1],
            ),
        )
        return with_inserted_task(added, "l1", "local-golf", _ANSWERED)

    def test_the_subtask_names_the_id_google_gave_its_parent(self, store: Store) -> None:
        assert store.lists[0].tasks[-1].parent == "g1"

    def test_the_subtask_is_still_a_task_added_here(self, store: Store) -> None:
        assert [change.title for change in local_changes(store)] == ["Hotel"]


class TestWhatIsLeftAsItIs:
    def test_a_task_list_not_there_gives_the_very_same_store(self) -> None:
        assert with_inserted_task(_ADDED, "l9", "local-golf", _ANSWERED) is _ADDED

    def test_a_task_list_with_no_base_gives_the_very_same_store(self) -> None:
        unpulled = Store((StoredList(TaskList("l1", "Errands", ""), _TASKS),))
        assert with_inserted_task(unpulled, "l1", "local-golf", _ANSWERED) is unpulled

    def test_a_task_not_there_gives_the_very_same_store(self) -> None:
        assert with_inserted_task(_ADDED, "l1", "local-zulu", _ANSWERED) is _ADDED

    def test_a_task_with_an_entry_gives_the_very_same_store(self) -> None:
        changed = with_retitled_task(_PULLED, 0, 0, "Alpha now")
        assert with_inserted_task(changed, "l1", "a", _ANSWERED) is changed

    def test_an_answer_with_the_id_of_another_task_gives_the_very_same_store(self) -> None:
        assert with_inserted_task(_ADDED, "l1", "local-golf", replace(_ANSWERED, id="b")) is _ADDED
