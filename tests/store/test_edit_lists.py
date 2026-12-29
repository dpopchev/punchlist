"""The adding and the removing of a task list of a store: its place, its base, its count."""

import pytest

from punchlist.store import (
    RemovedList,
    Store,
    StoredList,
    local_change_count,
    pulled_store,
    store_from_text,
    store_to_text,
    with_added_list,
    with_added_task,
    with_removed_list,
    with_retitled_list,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(id: str) -> Task:
    """An invented open task whose title is its id."""
    return Task(id, id, "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())


_READ = Store(
    (
        StoredList(TaskList("l1", "One", ""), (_task("a"), _task("b"))),
        StoredList(TaskList("l2", "Two", ""), ()),
    )
)
_PULLED = pulled_store(Store(), _READ)


def _ids(store: Store) -> list[str]:
    """The ids of the task lists, in order."""
    return [stored.task_list.id for stored in store.lists]


def _added(store: Store = _PULLED, index: int = 0, *, below: bool = True) -> Store:
    """The store with the task list Fresh, of the id n1, beside the one at `index`."""
    return with_added_list(store, index, title="Fresh", list_id="n1", below=below)


class TestAnAddedTaskList:
    def test_below_it_stands_right_after_the_one_at_the_index(self) -> None:
        assert _ids(_added()) == ["l1", "n1", "l2"]

    def test_below_the_last_it_stands_last(self) -> None:
        assert _ids(_added(index=1)) == ["l1", "l2", "n1"]

    def test_above_it_stands_right_before_the_one_at_the_index(self) -> None:
        assert _ids(_added(below=False)) == ["n1", "l1", "l2"]

    def test_above_the_last_it_stands_before_it(self) -> None:
        assert _ids(_added(index=1, below=False)) == ["l1", "n1", "l2"]

    def test_it_has_the_title_and_no_updated_time(self) -> None:
        assert _added().lists[1].task_list == TaskList("n1", "Fresh", "")

    def test_it_holds_no_task(self) -> None:
        assert _added().lists[1].tasks == ()

    def test_it_holds_an_empty_base_and_no_base_title(self) -> None:
        added = _added().lists[1]
        assert (added.base, added.base_title) == ((), None)

    def test_every_other_task_list_is_as_it_was(self) -> None:
        added = _added()
        assert (added.lists[0], added.lists[2]) == (_PULLED.lists[0], _PULLED.lists[1])

    def test_the_task_lists_removed_are_kept(self) -> None:
        store = Store(_PULLED.lists, (RemovedList("l9", 1),))
        assert _added(store).removed == store.removed

    def test_it_counts_one_change(self) -> None:
        assert local_change_count(_added()) == 1

    def test_a_task_added_to_it_counts_one_more(self) -> None:
        store = with_added_task(_added(), 1, 0, title="T", task_id="t1", below=True)
        assert local_change_count(store) == 2

    def test_it_is_read_back_as_it_was(self) -> None:
        store = _added()
        assert store_from_text(store_to_text(store)) == store

    def test_a_store_with_no_task_list_gets_its_first_below(self) -> None:
        assert _ids(_added(Store())) == ["n1"]

    def test_a_store_with_no_task_list_gets_its_first_above(self) -> None:
        assert _ids(_added(Store(), below=False)) == ["n1"]

    def test_an_index_that_is_not_there_gives_the_very_same_store(self) -> None:
        assert _added(index=2) is _PULLED

    def test_a_negative_index_gives_the_very_same_store(self) -> None:
        assert _added(index=-1) is _PULLED

    def test_an_id_a_task_list_holds_gives_the_very_same_store(self) -> None:
        store = with_added_list(_PULLED, 0, title="Fresh", list_id="l2", below=True)
        assert store is _PULLED

    def test_an_id_of_a_task_list_removed_gives_the_very_same_store(self) -> None:
        store = Store(_PULLED.lists, (RemovedList("n1", 0),))
        assert _added(store) is store


class TestARemovedTaskList:
    def test_it_leaves_the_task_lists_in_their_order(self) -> None:
        assert _ids(with_removed_list(_PULLED, 0)) == ["l2"]

    def test_the_other_task_list_is_as_it_was(self) -> None:
        assert with_removed_list(_PULLED, 0).lists == (_PULLED.lists[1],)

    def test_the_last_place_goes_too(self) -> None:
        assert _ids(with_removed_list(_PULLED, 1)) == ["l1"]

    def test_the_last_task_list_leaves_the_store_with_none(self) -> None:
        store = Store((_PULLED.lists[0],), ())
        assert with_removed_list(store, 0).lists == ()

    def test_one_the_pull_brought_is_remembered_with_the_tasks_of_its_base(self) -> None:
        gone = RemovedList("l1", 2, "One", ("a", "b"), _PULLED.lists[0].base)
        assert with_removed_list(_PULLED, 0).removed == (gone,)

    def test_one_with_no_task_is_remembered_with_none(self) -> None:
        assert with_removed_list(_PULLED, 1).removed == (RemovedList("l2", 0, "Two", (), ()),)

    def test_it_counts_one_change_and_one_for_each_task_of_its_base(self) -> None:
        assert local_change_count(with_removed_list(_PULLED, 0)) == 3

    def test_it_counts_the_tasks_of_the_base_not_those_held(self) -> None:
        store = with_toggled_task(_PULLED, 0, 0)
        assert local_change_count(with_removed_list(store, 0)) == 3

    def test_two_removals_are_remembered_in_the_order_made(self) -> None:
        store = with_removed_list(with_removed_list(_PULLED, 1), 0)
        assert [gone.id for gone in store.removed] == ["l2", "l1"]

    def test_one_made_here_is_not_remembered(self) -> None:
        assert with_removed_list(_added(), 1).removed == ()

    def test_one_made_here_and_removed_counts_none(self) -> None:
        assert local_change_count(with_removed_list(_added(), 1)) == 0

    def test_one_made_here_and_removed_leaves_the_store_it_was(self) -> None:
        assert with_removed_list(_added(), 1) == _PULLED

    def test_one_a_pull_never_wrote_is_not_remembered(self) -> None:
        store = Store((StoredList(TaskList("l1", "One", ""), (_task("a"),)),))
        assert with_removed_list(store, 0).removed == ()

    def test_a_task_list_renamed_before_counts_as_one_removed_alone(self) -> None:
        store = with_retitled_list(_PULLED, 1, "Zed")
        assert local_change_count(with_removed_list(store, 1)) == 1

    def test_it_is_read_back_as_it_was(self) -> None:
        store = with_removed_list(_PULLED, 0)
        assert store_from_text(store_to_text(store)) == store

    def test_a_pull_that_goes_on_brings_it_back_and_forgets_it(self) -> None:
        pulled = pulled_store(with_removed_list(_PULLED, 0), _READ)
        assert (_ids(pulled), pulled.removed) == (["l2", "l1"], ())

    def test_an_index_that_is_not_there_gives_the_very_same_store(self) -> None:
        assert with_removed_list(_PULLED, 2) is _PULLED

    def test_a_negative_index_gives_the_very_same_store(self) -> None:
        assert with_removed_list(_PULLED, -1) is _PULLED

    def test_a_store_with_no_task_list_gives_the_very_same_store(self) -> None:
        assert with_removed_list(Store(), 0) == Store()
