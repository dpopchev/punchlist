"""The changes a store holds that were made here since the last pull: the list that
`local_change_count` counts and `punch status` prints, and the store that holds no pull."""

import pytest

from punchlist.store import (
    Change,
    RemovedList,
    Store,
    StoredList,
    local_change_count,
    local_changes,
    moved_down_store,
    never_pulled,
    pulled_store,
    with_added_list,
    with_added_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
    with_toggled_task,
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
            StoredList(
                TaskList("l1", "Errands", ""),
                (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("c", "Charlie", "30")),
            ),
            StoredList(TaskList("l2", "Later", ""), (_task("e", "Delta", "10"),)),
        )
    ),
)


def _added(store: Store, *, title: str, list_index: int = 0) -> Store:
    """The store with the task `title` added below the first row of the task list."""
    return with_added_task(store, list_index, 0, title=title, task_id=f"local-{title}", below=True)


class TestNoChange:
    def test_a_store_a_pull_wrote_holds_none(self) -> None:
        assert local_changes(_PULLED) == ()

    def test_a_store_that_holds_no_task_list_holds_none(self) -> None:
        assert local_changes(Store()) == ()

    def test_a_task_marked_and_marked_back_holds_none(self) -> None:
        store = with_toggled_task(with_toggled_task(_PULLED, 0, 0), 0, 2)
        assert local_changes(store) == ()

    def test_a_task_list_moved_holds_none(self) -> None:
        assert local_changes(moved_down_store(_PULLED, 0)) == ()

    def test_a_task_list_renamed_and_renamed_back_holds_none(self) -> None:
        store = with_retitled_list(with_retitled_list(_PULLED, 0, "Zed"), 0, "Errands")
        assert local_changes(store) == ()


class TestOneChange:
    def test_a_task_added_is_marked_added_with_its_task_list(self) -> None:
        assert local_changes(_added(_PULLED, title="Echo")) == (
            Change(Mark.ADDED, "Echo", "Errands"),
        )

    def test_a_task_marked_done_is_marked_changed_with_its_task_list(self) -> None:
        store = with_toggled_task(_PULLED, 0, 1)
        assert local_changes(store) == (Change(Mark.CHANGED, "Bravo", "Errands"),)

    def test_a_task_retitled_is_marked_changed_with_its_new_title(self) -> None:
        store = with_retitled_task(_PULLED, 0, 0, "Alpha now")
        assert local_changes(store) == (Change(Mark.CHANGED, "Alpha now", "Errands"),)

    def test_a_task_deleted_is_marked_deleted_with_the_title_it_had(self) -> None:
        store = with_removed_task(_PULLED, 0, 2)
        assert local_changes(store) == (Change(Mark.DELETED, "Charlie", "Errands"),)

    def test_a_task_list_added_is_marked_added_with_no_task_list(self) -> None:
        store = with_added_list(_PULLED, 1, title="Fresh", list_id="n1", below=True)
        assert local_changes(store) == (Change(Mark.ADDED, "Fresh", None),)

    def test_a_task_list_renamed_is_marked_changed_with_its_new_title(self) -> None:
        store = with_retitled_list(_PULLED, 1, "Soon")
        assert local_changes(store) == (Change(Mark.CHANGED, "Soon", None),)


class TestATaskListDeleted:
    def test_it_is_marked_deleted_with_the_title_it_had_and_each_task_of_its_base(self) -> None:
        assert local_changes(with_removed_list(_PULLED, 0)) == (
            Change(Mark.DELETED, "Errands", None),
            Change(Mark.DELETED, "Alpha", "Errands"),
            Change(Mark.DELETED, "Bravo", "Errands"),
            Change(Mark.DELETED, "Charlie", "Errands"),
        )

    def test_a_task_changed_in_it_before_is_named_by_the_title_of_its_base(self) -> None:
        store = with_removed_list(with_retitled_task(_PULLED, 0, 0, "Alpha now"), 0)
        assert local_changes(store)[1] == Change(Mark.DELETED, "Alpha", "Errands")

    def test_a_task_list_made_here_and_deleted_holds_none(self) -> None:
        added = with_added_list(_PULLED, 1, title="Fresh", list_id="n1", below=True)
        assert local_changes(with_removed_list(added, 2)) == ()

    def test_an_entry_written_before_the_titles_were_kept_names_each_by_an_empty_title(
        self,
    ) -> None:
        store = Store(_PULLED.lists, (RemovedList("l9", 1),))
        assert local_changes(store) == (
            Change(Mark.DELETED, "", None),
            Change(Mark.DELETED, "", ""),
        )


class TestTheOrder:
    def test_the_task_lists_come_in_the_order_of_the_store(self) -> None:
        store = _added(_added(_PULLED, title="Echo", list_index=1), title="Foxtrot")
        assert [change.task_list for change in local_changes(store)] == ["Errands", "Later"]

    def test_in_a_task_list_the_added_come_first_then_the_changed_then_the_deleted(self) -> None:
        store = with_removed_task(with_toggled_task(_added(_PULLED, title="Echo"), 0, 2), 0, 2)
        assert [change.mark for change in local_changes(store)] == [
            Mark.ADDED,
            Mark.CHANGED,
            Mark.DELETED,
        ]

    def test_a_change_of_a_task_list_comes_before_the_tasks_of_its_mark(self) -> None:
        store = _added(
            with_added_list(_PULLED, 0, title="Fresh", list_id="n1", below=True),
            title="x",
            list_index=1,
        )
        assert local_changes(store) == (
            Change(Mark.ADDED, "Fresh", None),
            Change(Mark.ADDED, "x", "Fresh"),
        )

    def test_the_task_lists_deleted_come_after_those_held(self) -> None:
        store = with_toggled_task(with_removed_list(_PULLED, 0), 0, 0)
        assert [change.title for change in local_changes(store)][:1] == ["Delta"]


class TestTheCount:
    def test_it_is_the_number_of_the_changes(self) -> None:
        store = with_removed_list(_added(with_toggled_task(_PULLED, 1, 0), title="Echo"), 1)
        assert local_change_count(store) == len(local_changes(store))

    def test_a_task_list_deleted_with_two_tasks_counts_three(self) -> None:
        assert (
            local_change_count(Store(_PULLED.lists, (RemovedList("l9", 2, "Gone", ("a", "b")),)))
            == 3
        )


class TestNeverPulled:
    def test_a_store_no_pull_wrote_is_never_pulled(self) -> None:
        store = Store((StoredList(TaskList("l1", "One", ""), (_task("a", "Alpha", "1"),)),))
        assert never_pulled(store)

    def test_a_store_with_no_task_list_is_never_pulled(self) -> None:
        assert never_pulled(Store())

    def test_a_store_a_pull_wrote_is_not(self) -> None:
        assert not never_pulled(_PULLED)

    def test_a_pulled_store_with_all_its_task_lists_deleted_is_not(self) -> None:
        store = with_removed_list(with_removed_list(_PULLED, 0), 0)
        assert not never_pulled(store)

    def test_a_pulled_store_that_holds_a_task_list_made_here_is_not(self) -> None:
        added = with_added_list(_PULLED, 0, title="Fresh", list_id="n1", below=True)
        assert not never_pulled(added)
