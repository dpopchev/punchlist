"""The store a pull leaves that keeps the changes made on this machine and takes those of Google,
and the task lists changed on both sides."""

from dataclasses import replace

import pytest

from punchlist.store import (
    MergeConflict,
    MergedStore,
    Store,
    StoredList,
    list_is_renamed,
    local_changes,
    merged_store,
    pulled_store,
    unpulled_change_count,
    with_added_list,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
)
from punchlist.task import Conflict, Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(key: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(key, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


_ERRANDS = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"))
_LATER = (_task("d", "Delta", "10"),)
_OLD = (_task("f", "Foxtrot", "10"),)


def _list(key: str, title: str, tasks: tuple[Task, ...]) -> StoredList:
    """A task list as a listing of Google reads it, with no base."""
    return StoredList(TaskList(key, title, "t1"), tasks)


_GOOGLE = Store(
    (_list("l1", "Errands", _ERRANDS), _list("l2", "Later", _LATER), _list("l3", "Old", _OLD))
)
_PULLED = pulled_store(Store(), _GOOGLE)


def _google(*changed: StoredList, without: tuple[str, ...] = ()) -> Store:
    """What Google lists: the task lists of the pull with those given in the place of the ones of
    their ids, and without the ids given; one of another id comes last."""
    by_id = {stored.task_list.id: stored for stored in changed}
    lists = [by_id.pop(s.task_list.id, s) for s in _GOOGLE.lists if s.task_list.id not in without]
    return Store((*lists, *by_id.values()))


def _titles(merged: MergedStore) -> list[str]:
    """The titles of the task lists of the store the merge leaves, in its order."""
    return [stored.task_list.title for stored in merged.store.lists]


class TestATaskListRenamedAtGoogleAlone:
    @pytest.fixture
    def merged(self) -> MergedStore:
        here = with_retitled_task(_PULLED, 0, 0, "Alpha here")
        return merged_store(here, _google(_list("l2", "Later at Google", _LATER)))

    def test_it_takes_the_title_of_google(self, merged: MergedStore) -> None:
        assert _titles(merged) == ["Errands", "Later at Google", "Old"]

    def test_it_is_no_change_made_here(self, merged: MergedStore) -> None:
        assert list_is_renamed(merged.store.lists[1]) is False


class TestATaskListRenamedHereAlone:
    @pytest.fixture
    def merged(self) -> MergedStore:
        here = with_retitled_list(_PULLED, 1, "Later here")
        return merged_store(here, _google(_list("l1", "Errands", (_task("a", "A at G", "10"),))))

    def test_it_keeps_the_title_given_here(self, merged: MergedStore) -> None:
        assert _titles(merged) == ["Errands", "Later here", "Old"]

    def test_it_is_still_a_change_made_here(self, merged: MergedStore) -> None:
        assert list_is_renamed(merged.store.lists[1]) is True


class TestATaskListRenamedTheSameOnBothSides:
    def test_it_is_no_change_left(self) -> None:
        here = with_retitled_list(_PULLED, 1, "Later same")
        merged = merged_store(here, _google(_list("l2", "Later same", _LATER)))
        assert local_changes(merged.store) == ()


class TestATaskListRenamedOnBothSidesToTwoTitles:
    def test_it_is_a_conflict_named_by_its_title_here(self) -> None:
        here = with_retitled_list(_PULLED, 1, "Later here")
        merged = merged_store(here, _google(_list("l2", "Later at Google", _LATER)))
        assert merged.conflicts == (
            MergeConflict(Conflict.CHANGED_ON_BOTH_SIDES, "Later here", None, "l2", None),
        )


class TestATaskListDeletedAtGoogle:
    def test_it_is_gone_where_nothing_was_changed_in_it_here(self) -> None:
        here = with_retitled_task(_PULLED, 0, 0, "Alpha here")
        assert _titles(merged_store(here, _google(without=("l2",)))) == ["Errands", "Old"]

    def test_it_is_a_conflict_where_it_was_renamed_here(self) -> None:
        here = with_retitled_list(_PULLED, 1, "Later here")
        assert merged_store(here, _google(without=("l2",))).conflicts == (
            MergeConflict(Conflict.DELETED_AT_GOOGLE, "Later here", None, "l2", None),
        )

    def test_it_is_a_conflict_where_a_task_was_changed_in_it_here(self) -> None:
        here = with_retitled_task(_PULLED, 1, 0, "Delta here")
        assert merged_store(here, _google(without=("l2",))).conflicts == (
            MergeConflict(Conflict.DELETED_AT_GOOGLE, "Later", None, "l2", None),
        )


class TestATaskChangedOnBothSides:
    def test_it_is_a_conflict_named_with_the_title_of_its_task_list(self) -> None:
        here = with_retitled_task(_PULLED, 0, 0, "Alpha here")
        there = _google(_list("l1", "Errands", (_task("a", "A at G", "10"), _ERRANDS[1])))
        assert merged_store(here, there).conflicts == (
            MergeConflict(Conflict.CHANGED_ON_BOTH_SIDES, "Alpha here", "Errands", "l1", "a"),
        )


class TestATaskOfATaskListRenamedHereChangedOnBothSides:
    def test_it_is_named_with_the_title_its_task_list_holds_here(self) -> None:
        here = with_retitled_task(with_retitled_list(_PULLED, 1, "Later here"), 1, 0, "D here")
        there = _google(_list("l2", "Later", (_task("d", "D at G", "10"),)))
        assert merged_store(here, there).conflicts == (
            MergeConflict(Conflict.CHANGED_ON_BOTH_SIDES, "D here", "Later here", "l2", "d"),
        )


class TestATaskListMadeHere:
    def test_it_is_kept_as_it_is(self) -> None:
        here = with_added_list(_PULLED, 0, title="Fresh", list_id="local-fresh", below=True)
        assert merged_store(here, _GOOGLE).store.lists[1] == here.lists[1]


class TestATaskListAddedAtGoogle:
    @pytest.fixture
    def merged(self) -> MergedStore:
        here = with_retitled_task(_PULLED, 0, 0, "Alpha here")
        return merged_store(here, _google(_list("l9", "New", (_task("n", "Nine", "10"),))))

    def test_it_comes_after_the_task_lists_held(self, merged: MergedStore) -> None:
        assert _titles(merged) == ["Errands", "Later", "Old", "New"]

    def test_it_is_as_a_pull_gives_it_so_it_is_no_change(self, merged: MergedStore) -> None:
        added = Store((_list("l9", "New", (_task("n", "Nine", "10"),)),))
        assert merged.store.lists[3] == pulled_store(Store(), added).lists[0]


class TestATaskListRemovedHere:
    def test_it_stays_removed_while_google_holds_it_as_the_pull_brought_it(self) -> None:
        here = with_removed_list(_PULLED, 2)
        assert merged_store(here, _GOOGLE).store.removed == here.removed

    def test_it_is_forgotten_where_google_deleted_it_too(self) -> None:
        here = with_removed_list(_PULLED, 2)
        assert merged_store(here, _google(without=("l3",))).store.removed == ()

    def test_it_is_a_conflict_where_google_retitled_a_task_of_it(self) -> None:
        here = with_removed_list(_PULLED, 2)
        merged = merged_store(here, _google(_list("l3", "Old", (_task("f", "F at G", "10"),))))
        assert merged.conflicts == (MergeConflict(Conflict.DELETED_HERE, "Old", None, "l3", None),)

    def test_it_is_a_conflict_where_google_renamed_it(self) -> None:
        here = with_removed_list(_PULLED, 2)
        merged = merged_store(here, _google(_list("l3", "Old at Google", _OLD)))
        assert merged.conflicts == (MergeConflict(Conflict.DELETED_HERE, "Old", None, "l3", None),)


class TestATaskListWithNoBase:
    def test_it_is_google_s_as_a_pull_gives_it(self) -> None:
        held = Store((_list("l1", "Errands here", _ERRANDS), *_PULLED.lists[1:]))
        here = with_retitled_task(held, 1, 0, "Delta here")
        assert merged_store(here, _GOOGLE).store.lists[0] == _PULLED.lists[0]

    def test_it_is_gone_where_google_deleted_it(self) -> None:
        held = Store((_list("l1", "Errands here", _ERRANDS), *_PULLED.lists[1:]))
        here = with_retitled_task(held, 1, 0, "Delta here")
        assert _titles(merged_store(here, _google(without=("l1",)))) == ["Later", "Old"]


def _changed_on_both_sides_in_different_things() -> tuple[Store, Store]:
    """The pulled store with Alpha retitled, Bravo deleted, Fresh added and Old removed here, and
    Google with Delta retitled, Later renamed and a task list New added."""
    here = with_retitled_task(_PULLED, 0, 0, "Alpha here")
    here = with_removed_task(here, 0, 1)
    here = with_added_list(here, 0, title="Fresh", list_id="local-fresh", below=True)
    here = with_removed_list(here, 3)
    there = _google(
        _list("l2", "Later at Google", (replace(_LATER[0], title="Delta at Google"),)),
        _list("l9", "New", ()),
    )
    return here, there


class TestChangesOnBothSidesInDifferentThings:
    def test_there_is_no_conflict(self) -> None:
        here, there = _changed_on_both_sides_in_different_things()
        assert merged_store(here, there).conflicts == ()

    def test_the_store_left_holds_the_changes_made_here(self) -> None:
        here, there = _changed_on_both_sides_in_different_things()
        assert local_changes(merged_store(here, there).store) == local_changes(here)

    def test_google_holds_no_change_the_store_left_did_not_bring(self) -> None:
        here, there = _changed_on_both_sides_in_different_things()
        assert unpulled_change_count(merged_store(here, there).store, there) == 0

    def test_the_task_lists_keep_their_order_and_the_new_one_comes_last(self) -> None:
        here, there = _changed_on_both_sides_in_different_things()
        assert _titles(merged_store(here, there)) == ["Errands", "Fresh", "Later at Google", "New"]


class TestNoChangeOnEitherSide:
    def test_the_store_is_the_one_a_pull_leaves(self) -> None:
        assert merged_store(_PULLED, _GOOGLE) == MergedStore(pulled_store(_PULLED, _GOOGLE))
