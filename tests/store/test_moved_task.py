"""The store after a task moved here is moved at Google: the parent and the position Google
answered, in the task and in its base entry, and the tasks kept in place at the position Google
holds them at.
"""

from dataclasses import replace

import pytest

from punchlist.store import (
    Store,
    StoredList,
    local_changes,
    pulled_store,
    with_added_task,
    with_indented_task,
    with_kept_positions,
    with_moved_down_task,
    with_moved_task,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model

_SET_AT_GOOGLE = "2026-12-28T12:00:00.000Z"


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_TASKS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("c", "Charlie", "30"))
_PULLED = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), _TASKS),
            StoredList(TaskList("l2", "Later", ""), (_task("f", "Foxtrot", "10"),)),
        )
    ),
)
# Alpha moved down below Bravo: the two exchanged their positions here.
_MOVED = with_moved_down_task(_PULLED, 0, 0)
_ANSWERED = replace(_TASKS[0], position="25", updated=_SET_AT_GOOGLE)


def _tasks(store: Store) -> dict[str, Task]:
    """The tasks of the first task list by id."""
    return {task.id: task for task in store.lists[0].tasks}


class TestATaskMoved:
    @pytest.fixture
    def store(self) -> Store:
        return with_moved_task(_MOVED, "l1", _ANSWERED)

    def test_the_task_takes_the_position_google_answered(self, store: Store) -> None:
        assert _tasks(store)["a"].position == "25"

    def test_the_task_takes_the_updated_time_google_answered(self, store: Store) -> None:
        assert _tasks(store)["a"].updated == _SET_AT_GOOGLE

    def test_its_base_entry_takes_the_position_google_answered(self, store: Store) -> None:
        assert [entry.position for entry in store.lists[0].base or () if entry.id == "a"] == ["25"]

    def test_the_task_it_exchanged_places_with_keeps_the_position_it_has_here(
        self, store: Store
    ) -> None:
        assert _tasks(store)["b"].position == "10"

    def test_the_task_it_exchanged_places_with_is_still_a_change(self, store: Store) -> None:
        assert [change.title for change in local_changes(store)] == ["Bravo"]

    def test_the_other_task_list_is_as_it_was(self, store: Store) -> None:
        assert store.lists[1] == _MOVED.lists[1]


class TestATaskMovedAndRetitled:
    @pytest.fixture
    def store(self) -> Store:
        retitled = with_retitled_task(_MOVED, 0, 1, "Alpha now")
        return with_moved_task(retitled, "l1", _ANSWERED)

    def test_the_task_keeps_the_title_it_has_here(self, store: Store) -> None:
        assert _tasks(store)["a"].title == "Alpha now"

    def test_its_entry_keeps_the_title_of_the_last_pull(self, store: Store) -> None:
        assert [e.title for e in store.lists[0].base or () if e.id == "a"] == ["Alpha"]


class TestATaskMadeASubtask:
    @pytest.fixture
    def store(self) -> Store:
        answered = replace(_TASKS[1], parent="a", position="50", updated=_SET_AT_GOOGLE)
        return with_moved_task(with_indented_task(_PULLED, 0, 1), "l1", answered)

    def test_the_task_takes_the_parent_google_answered(self, store: Store) -> None:
        assert _tasks(store)["b"].parent == "a"

    def test_its_entry_takes_the_parent_google_answered(self, store: Store) -> None:
        assert [e.parent for e in store.lists[0].base or () if e.id == "b"] == ["a"]

    def test_the_store_then_holds_no_change(self, store: Store) -> None:
        assert local_changes(store) == ()


class TestWhatIsLeftAsItIsByAMove:
    def test_a_task_list_not_there_gives_the_very_same_store(self) -> None:
        assert with_moved_task(_MOVED, "l9", _ANSWERED) is _MOVED

    def test_a_task_list_with_no_base_gives_the_very_same_store(self) -> None:
        unpulled = Store((StoredList(TaskList("l1", "Errands", ""), _TASKS),))
        assert with_moved_task(unpulled, "l1", _ANSWERED) is unpulled

    def test_a_task_not_there_gives_the_very_same_store(self) -> None:
        assert with_moved_task(_MOVED, "l1", replace(_ANSWERED, id="z")) is _MOVED

    def test_a_task_added_here_with_no_entry_gives_the_very_same_store(self) -> None:
        added = with_added_task(_PULLED, 0, 0, title="Golf", task_id="local-golf", below=True)
        assert with_moved_task(added, "l1", replace(_ANSWERED, id="local-golf")) is added


class TestTheTasksKeptInPlace:
    @pytest.fixture
    def store(self) -> Store:
        return with_kept_positions(with_moved_task(_MOVED, "l1", _ANSWERED))

    def test_the_task_that_exchanged_places_goes_back_to_the_position_google_holds(
        self, store: Store
    ) -> None:
        assert _tasks(store)["b"].position == "20"

    def test_the_store_then_holds_no_change(self, store: Store) -> None:
        assert local_changes(store) == ()

    def test_the_task_moved_keeps_the_position_google_answered(self, store: Store) -> None:
        assert _tasks(store)["a"].position == "25"

    def test_a_task_under_another_parent_than_its_entry_is_left_as_it_is(self) -> None:
        nested = with_indented_task(_PULLED, 0, 1)
        assert with_kept_positions(nested) is nested

    def test_a_task_added_here_is_left_as_it_is(self) -> None:
        added = with_added_task(_PULLED, 0, 0, title="Golf", task_id="local-golf", below=True)
        assert with_kept_positions(added) is added

    def test_a_task_list_with_no_base_gives_the_very_same_store(self) -> None:
        unpulled = Store((StoredList(TaskList("l1", "Errands", ""), _TASKS),))
        assert with_kept_positions(unpulled) is unpulled

    def test_a_store_with_no_position_changed_gives_the_very_same_store(self) -> None:
        assert with_kept_positions(_PULLED) is _PULLED
