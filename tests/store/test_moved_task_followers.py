"""The store after a task moved here is moved at Google while tasks added right after it are still
to send (B-0024): the position Google answered is on another scale than the positions made here, so
those tasks take positions after it, before the next sibling, and are drawn after it still."""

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
    with_moved_down_task,
    with_moved_task,
    with_outdented_task,
)
from punchlist.task import Mark, Task, TaskStatus, arranged_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model

_SET_AT_GOOGLE = "2026-12-28T12:00:00.000Z"


def _task(id: str, title: str, position: str, parent: str | None = None) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", parent, position, False, ())


_TASKS = (
    _task("a", "Alpha", "00000000000000000010"),
    _task("b", "Bravo", "00000000000000000020"),
    _task("c", "Charlie", "00000000000000000030"),
)
_PULLED = pulled_store(
    Store(),
    Store(
        (
            StoredList(TaskList("l1", "Errands", ""), _TASKS),
            StoredList(
                TaskList("l2", "Later", ""), (_task("f", "Foxtrot", "00000000000000000010"),)
            ),
        )
    ),
)
# Google places Alpha moved after Bravo between the positions of Bravo and Charlie.
_ANSWERED = replace(_TASKS[0], position="00000000000000000025", updated=_SET_AT_GOOGLE)


def _row(store: Store, task_id: str) -> int:
    """The row of the task in the column of the first task list."""
    return [task.id for task, _ in arranged_tasks(store.lists[0].tasks)].index(task_id)


def _moved() -> Store:
    """The pulled store with Alpha moved down below Bravo, made the way the view makes it."""
    return with_moved_down_task(_PULLED, 0, 0)


def _added(store: Store, above: str, title: str) -> Store:
    """The store with a task of that title added below the task `above`, made as the view does."""
    return with_added_task(
        store, 0, _row(store, above), title=title, task_id=f"local-{title.lower()}", below=True
    )


def _drawn(store: Store) -> list[str]:
    """The titles of the first task list in the order the column draws them."""
    return [task.title for task, _ in arranged_tasks(store.lists[0].tasks)]


def _position(store: Store, task_id: str) -> str:
    """The position of the task in the first task list."""
    return next(task for task in store.lists[0].tasks if task.id == task_id).position


class TestATaskMovedWithATaskAddedRightAfterIt:
    @pytest.fixture
    def store(self) -> Store:
        return with_moved_task(_added(_moved(), "a", "Golf"), "l1", _ANSWERED)

    def test_the_column_draws_the_task_added_after_the_task_moved(self, store: Store) -> None:
        assert _drawn(store) == ["Bravo", "Alpha", "Golf", "Charlie"]

    def test_the_task_added_sorts_after_the_position_google_answered(self, store: Store) -> None:
        assert _position(store, "local-golf") > _ANSWERED.position

    def test_the_task_added_sorts_before_the_next_sibling(self, store: Store) -> None:
        assert _position(store, "local-golf") < "00000000000000000030"

    def test_the_task_it_exchanged_places_with_and_the_next_one_keep_their_positions(
        self, store: Store
    ) -> None:
        assert [(task.id, task.position) for task in store.lists[0].tasks if task.id in "bc"] == [
            ("b", "00000000000000000010"),
            ("c", "00000000000000000030"),
        ]

    def test_the_task_still_to_send_is_the_task_added_and_the_task_exchanged_with(
        self, store: Store
    ) -> None:
        assert local_changes(store) == (
            Change(Mark.ADDED, "Golf", "Errands"),
            Change(Mark.CHANGED, "Bravo", "Errands"),
        )

    def test_the_other_task_list_is_as_it_was(self, store: Store) -> None:
        assert store.lists[1] == _PULLED.lists[1]


class TestATaskMovedWithTwoTasksAddedInARowAfterIt:
    @pytest.fixture
    def store(self) -> Store:
        added = _added(_added(_moved(), "a", "Golf"), "local-golf", "Hotel")
        return with_moved_task(added, "l1", _ANSWERED)

    def test_the_column_draws_them_in_the_order_they_were_added(self, store: Store) -> None:
        assert _drawn(store) == ["Bravo", "Alpha", "Golf", "Hotel", "Charlie"]

    def test_the_second_sorts_after_the_first(self, store: Store) -> None:
        assert _position(store, "local-hotel") > _position(store, "local-golf")

    def test_the_second_sorts_before_the_next_sibling(self, store: Store) -> None:
        assert _position(store, "local-hotel") < "00000000000000000030"


class TestATaskMovedWithATaskAddedAboveIt:
    def test_the_task_above_keeps_its_position(self) -> None:
        moved = _moved()
        store = with_added_task(
            moved, 0, _row(moved, "a"), title="Foxtrot", task_id="f1", below=False
        )
        sent = with_moved_task(store, "l1", _ANSWERED)
        assert _position(sent, "f1") == _position(store, "f1")


class TestATaskMovedWithASubtaskAddedUnderIt:
    def test_the_subtask_keeps_its_position(self) -> None:
        added = _added(_moved(), "a", "Golf")
        store = with_indented_task(added, 0, _row(added, "local-golf"))
        assert _position(with_moved_task(store, "l1", _ANSWERED), "local-golf") == _position(
            store, "local-golf"
        )


class TestAnAnswerThatPutsTheTaskUnderAnotherParent:
    def test_the_task_added_after_it_keeps_its_position(self) -> None:
        store = _added(_moved(), "a", "Golf")
        under_bravo = replace(_ANSWERED, parent="b")
        assert _position(with_moved_task(store, "l1", under_bravo), "local-golf") == _position(
            store, "local-golf"
        )

    def test_the_task_takes_the_parent_google_answered(self) -> None:
        store = _added(_moved(), "a", "Golf")
        under_bravo = replace(_ANSWERED, parent="b")
        task = next(
            task
            for task in with_moved_task(store, "l1", under_bravo).lists[0].tasks
            if task.id == "a"
        )
        assert task.parent == "b"


class TestAnAnswerThatSortsAtOrAfterTheNextSibling:
    def test_the_task_added_after_it_keeps_its_position(self) -> None:
        store = _added(_moved(), "a", "Golf")
        late = replace(_ANSWERED, position="00000000000000000035")
        assert _position(with_moved_task(store, "l1", late), "local-golf") == _position(
            store, "local-golf"
        )


class TestATaskMovedWithNoTaskAddedAfterIt:
    def test_no_position_changes_but_that_of_the_task(self) -> None:
        store = with_moved_task(_moved(), "l1", _ANSWERED)
        assert [task.position for task in store.lists[0].tasks if task.id != "a"] == [
            task.position for task in _moved().lists[0].tasks if task.id != "a"
        ]


class TestATaskMovedWithAMovedTaskRightAfterIt:
    """The run of tasks that follow ends at a task that has an entry, one moved here included, so
    a task moved to follow a task moved keeps the position made here: the task moved is not placed
    again by the answer for the task before it."""

    @pytest.fixture
    def moved(self) -> Store:
        # Alpha has a subtask, made a top-level task below Alpha after Alpha moved below Bravo.
        tasks = (_task("a1", "Alpha one", "00000000000000000010", "a"), *_TASKS)
        pulled = pulled_store(Store(), Store((StoredList(TaskList("l1", "Errands", ""), tasks),)))
        down = with_moved_down_task(pulled, 0, _row(pulled, "a"))
        return with_outdented_task(down, 0, _row(down, "a1"))

    def test_the_task_moved_after_it_keeps_the_position_made_here(self, moved: Store) -> None:
        sent = with_moved_task(moved, "l1", _ANSWERED)
        assert _position(sent, "a1") == _position(moved, "a1")

    def test_the_task_added_after_the_task_moved_after_it_keeps_its_position(
        self, moved: Store
    ) -> None:
        added = _added(moved, "a1", "Golf")
        sent = with_moved_task(added, "l1", _ANSWERED)
        assert _position(sent, "local-golf") == _position(added, "local-golf")
