"""The store after a task added here is made at Google while tasks added or moved right after it
are still to send (B-0021, B-0029): the position Google gave is on another scale than the positions
made here, so those tasks take positions after it, before the next sibling, and are drawn after it
still."""

from dataclasses import replace

import pytest

from punchlist.store import (
    Change,
    Store,
    StoredList,
    local_changes,
    pulled_store,
    with_added_task,
    with_indented_task,
    with_inserted_task,
    with_moved_down_task,
    with_outdented_task,
)
from punchlist.task import Mark, Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model

_SET_AT_GOOGLE = "2026-12-28T12:00:00.000Z"


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


def _made(id: str, title: str, position: str) -> Task:
    """The task Google answers to an insert, its position as wide as the ones Google gives."""
    return replace(_task(id, title, position), updated=_SET_AT_GOOGLE)


_TASKS = (_task("a", "Alpha", "00000000000000000010"), _task("b", "Bravo", "00000000000000000020"))
_PULLED = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), _TASKS),
            StoredList(
                TaskList("l2", "Later", ""), (_task("c", "Charlie", "00000000000000000010"),)
            ),
        )
    ),
)
_GOLF = _made("g1", "Golf", "00000000000000000015")
_HOTEL = _made("h1", "Hotel", "00000000000000000017")


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the first task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _added(titles: tuple[str, ...]) -> Store:
    """The pulled store with each title added below the one before it, the first below Alpha, each
    made the way the view makes it."""
    store, above = _PULLED, "a"
    for title in titles:
        task_id = f"local-{title.lower()}"
        store = with_added_task(
            store, 0, _row(store, above), title=title, task_id=task_id, below=True
        )
        above = task_id
    return store


def _drawn(store: Store) -> list[str]:
    """The titles of the first task list in the order the column draws them."""
    return [task.title for task, _ in arranged_tasks(store.lists[0].tasks)]


def _position(store: Store, task_id: str, list_index: int = 0) -> str:
    """The position of the task in the task list."""
    return next(task for task in store.lists[list_index].tasks if task.id == task_id).position


_THREE = _added(("Golf", "Hotel", "India"))


class TestATaskInsertedWithTwoTasksAddedRightAfterIt:
    @pytest.fixture
    def store(self) -> Store:
        return with_inserted_task(_THREE, "l1", "local-golf", _GOLF)

    def test_the_column_draws_them_in_the_order_they_were_added(self, store: Store) -> None:
        assert _drawn(store) == ["Alpha", "Golf", "Hotel", "India", "Bravo"]

    def test_the_first_sorts_after_the_position_google_gave(self, store: Store) -> None:
        assert _position(store, "local-hotel") > _GOLF.position

    def test_the_second_sorts_after_the_first(self, store: Store) -> None:
        assert _position(store, "local-india") > _position(store, "local-hotel")

    def test_the_second_sorts_before_the_next_sibling(self, store: Store) -> None:
        assert _position(store, "local-india") < "00000000000000000020"

    def test_every_task_that_has_an_entry_keeps_its_position(self, store: Store) -> None:
        assert [(task.id, task.position) for task in store.lists[0].tasks if task.id in "ab"] == [
            ("a", "00000000000000000010"),
            ("b", "00000000000000000020"),
        ]

    def test_the_tasks_still_to_send_are_the_changes_added_here_and_no_other(
        self, store: Store
    ) -> None:
        assert local_changes(store) == (
            Change(Mark.ADDED, "Hotel", "Errands"),
            Change(Mark.ADDED, "India", "Errands"),
        )

    def test_the_other_task_list_is_as_it_was(self, store: Store) -> None:
        assert store.lists[1] == _THREE.lists[1]


class TestTheSecondOfThreeTasksInsertedAfterTheFirst:
    @pytest.fixture
    def store(self) -> Store:
        sent = with_inserted_task(_THREE, "l1", "local-golf", _GOLF)
        return with_inserted_task(sent, "l1", "local-hotel", _HOTEL)

    def test_the_column_draws_them_in_the_order_they_were_added(self, store: Store) -> None:
        assert _drawn(store) == ["Alpha", "Golf", "Hotel", "India", "Bravo"]

    def test_the_last_sorts_after_the_position_google_gave_the_second(self, store: Store) -> None:
        assert _position(store, "local-india") > _HOTEL.position

    def test_the_last_sorts_before_the_next_sibling(self, store: Store) -> None:
        assert _position(store, "local-india") < "00000000000000000020"


class TestATaskInsertedWithASubtaskAndASiblingAddedAfterIt:
    @pytest.fixture
    def added(self) -> Store:
        store = _added(("Golf", "Hotel"))
        store = with_indented_task(store, 0, _row(store, "local-hotel"))
        return with_added_task(
            store, 0, _row(store, "local-golf"), title="India", task_id="local-india", below=True
        )

    def test_the_column_draws_the_sibling_after_the_task_and_its_subtask(
        self, added: Store
    ) -> None:
        assert _drawn(with_inserted_task(added, "l1", "local-golf", _GOLF)) == [
            "Alpha",
            "Golf",
            "Hotel",
            "India",
            "Bravo",
        ]

    def test_the_subtask_names_the_id_google_made(self, added: Store) -> None:
        store = with_inserted_task(added, "l1", "local-golf", _GOLF)
        subtask = next(task for task in store.lists[0].tasks if task.id == "local-hotel")
        assert subtask.parent == "g1"

    def test_the_subtask_keeps_its_position(self, added: Store) -> None:
        store = with_inserted_task(added, "l1", "local-golf", _GOLF)
        assert _position(store, "local-hotel") == _position(added, "local-hotel")


class TestATaskInsertedWithATaskAddedAboveIt:
    def test_the_task_above_keeps_its_position(self) -> None:
        store = _added(("Golf",))
        store = with_added_task(
            store,
            0,
            _row(store, "local-golf"),
            title="Foxtrot",
            task_id="local-foxtrot",
            below=False,
        )
        sent = with_inserted_task(store, "l1", "local-golf", _GOLF)
        assert _position(sent, "local-foxtrot") == _position(store, "local-foxtrot")


class TestAnAnswerThatSortsAtOrAfterTheNextSibling:
    def test_the_task_added_after_it_keeps_its_position(self) -> None:
        store = _added(("Golf", "Hotel"))
        late = _made("g1", "Golf", "00000000000000000025")
        sent = with_inserted_task(store, "l1", "local-golf", late)
        assert _position(sent, "local-hotel") == _position(store, "local-hotel")


class TestATaskInsertedWithNoTaskAddedAfterIt:
    def test_no_position_changes_but_that_of_the_task(self) -> None:
        store = _added(("Golf",))
        sent = with_inserted_task(store, "l1", "local-golf", _GOLF)
        assert [task.position for task in sent.lists[0].tasks if task.id != "g1"] == [
            task.position for task in store.lists[0].tasks if task.id != "local-golf"
        ]

    def test_it_holds_no_change_but_the_ones_it_held(self) -> None:
        store = _added(("Golf",))
        assert local_changes(with_inserted_task(store, "l1", "local-golf", _GOLF)) == ()


class TestATaskInsertedWithAMovedTaskRightAfterIt:
    def test_the_column_draws_the_task_moved_after_the_task_made(self) -> None:
        tasks = (_task("a1", "Alpha one", "00000000000000000010", "a"), *_TASKS)
        store = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))
        store = with_added_task(
            store, 0, _row(store, "a"), title="Golf", task_id="local-golf", below=True
        )
        # The subtask made a top-level task stands above Golf, and is moved down below it.
        store = with_outdented_task(store, 0, _row(store, "a1"))
        store = with_moved_down_task(store, 0, _row(store, "a1"))
        sent = with_inserted_task(store, "l1", "local-golf", _GOLF)
        assert _drawn(sent) == ["Alpha", "Golf", "Alpha one", "Bravo"]
