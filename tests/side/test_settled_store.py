"""The store a pull leaves with every task and task list changed on both sides settled with the
version of one side, this machine or Google."""

from dataclasses import replace

import pytest

from punchlist.side import SettledStore, Side, settled_store
from punchlist.store import (
    RemovedList,
    Store,
    StoredList,
    list_is_made_here,
    local_changes,
    merged_store,
    pulled_store,
    unpulled_change_count,
    with_removed_list,
    with_retitled_list,
)
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(key: str, position: str, parent: str | None = None) -> Task:
    """An invented open task whose title is its id."""
    return Task(key, key, "", TaskStatus.NEEDS_ACTION, None, None, "u", parent, position, False, ())


_A, _A1, _B, _B1 = (
    _task("a", "10"),
    _task("a1", "10", "a"),
    _task("b", "20"),
    _task("b1", "10", "b"),
)
_ERRANDS = (_A, _A1, _B, _B1)
_LATER = (_task("d", "10"),)


def _google(errands: tuple[Task, ...] = _ERRANDS, *others: StoredList) -> Store:
    """What Google lists: Errands with the tasks given, then the other task lists given."""
    return Store((StoredList(TaskList("l1", "Errands", ""), errands), *others))


_LATER_AT_GOOGLE = StoredList(TaskList("l2", "Later", ""), _LATER)
_PULLED = pulled_store(Store(), _google(_ERRANDS, _LATER_AT_GOOGLE))


def _here(errands: tuple[Task, ...]) -> Store:
    """The store of the last pull with the tasks given in the place of those of Errands."""
    return replace(_PULLED, lists=(replace(_PULLED.lists[0], tasks=errands), _PULLED.lists[1]))


def _marks(settled: SettledStore) -> list[str]:
    """Each change made here the store left holds, as its mark and its title."""
    return [f"{change.mark} {change.title}" for change in local_changes(settled.store)]


def _ids(settled: SettledStore) -> list[str]:
    """The ids of the tasks of the first task list of the store left, sorted."""
    return sorted(task.id for task in settled.store.lists[0].tasks)


def _named(settled: SettledStore) -> list[str | None]:
    """The ids of the tasks of the conflicts settled."""
    return [conflict.task_id for conflict in settled.conflicts]


class TestATaskChangedOnBothSides:
    _HERE = _here((replace(_A, title="A here"), _A1, _B, _B1))
    _THERE = _google((replace(_A, title="A there", notes="n"), _A1, _B, _B1), _LATER_AT_GOOGLE)

    def test_the_version_of_this_machine_is_kept_whole(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.HERE)
        assert settled.store.lists[0].tasks[0] == replace(_A, title="A here")

    def test_its_entry_is_that_of_google_so_it_is_a_change_against_it(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.HERE)
        assert settled.store.lists[0].base == based_tasks(self._THERE.lists[0].tasks)

    def test_the_version_of_google_is_taken_whole(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.GOOGLE)
        assert settled.store == pulled_store(self._HERE, self._THERE)

    def test_the_conflict_settled_is_the_one_of_the_merge(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.GOOGLE)
        assert settled.conflicts == merged_store(self._HERE, self._THERE).conflicts


class TestATaskWithASubtaskChangedHereAndDeletedAtGoogleWithIt:
    _HERE = _here((replace(_A, title="A here"), _A1, _B, _B1))
    _THERE = _google((_B, _B1), _LATER_AT_GOOGLE)

    def test_kept_it_and_its_subtask_are_as_added_here(self) -> None:
        assert _marks(settled_store(self._HERE, self._THERE, Side.HERE)) == ["+ A here", "+ a1"]

    def test_taken_from_google_both_are_gone(self) -> None:
        assert _ids(settled_store(self._HERE, self._THERE, Side.GOOGLE)) == ["b", "b1"]


class TestATaskWithASubtaskDeletedHereAndChangedAtGoogle:
    _HERE = _here((_B, _B1))
    _THERE = _google((replace(_A, title="A there"), _A1, _B, _B1), _LATER_AT_GOOGLE)

    def test_kept_deleted_it_and_its_subtask_are_still_deleted_here(self) -> None:
        assert _marks(settled_store(self._HERE, self._THERE, Side.HERE)) == ["- A there", "- a1"]

    def test_taken_from_google_it_comes_back_with_its_subtask(self) -> None:
        assert settled_store(self._HERE, self._THERE, Side.GOOGLE).store.lists[0].tasks == (
            _B,
            _B1,
            replace(_A, title="A there"),
            _A1,
        )

    def test_taken_from_google_no_change_is_left(self) -> None:
        assert _marks(settled_store(self._HERE, self._THERE, Side.GOOGLE)) == []


class TestASubtaskDeletedAtGoogleAloneUnderATaskChangedOnBothSides:
    def test_it_stays_deleted_with_the_version_of_this_machine(self) -> None:
        here = _here((replace(_A, title="A here"), _A1, _B, _B1))
        there = _google((replace(_A, title="A there"), _B, _B1), _LATER_AT_GOOGLE)
        assert _ids(settled_store(here, there, Side.HERE)) == ["a", "b", "b1"]


class TestASubtaskDeletedHereAloneUnderATaskChangedOnBothSides:
    def test_it_stays_deleted_with_the_version_of_google(self) -> None:
        here = _here((replace(_A, title="A here"), _B, _B1))
        there = _google((replace(_A, title="A there"), _A1, _B, _B1), _LATER_AT_GOOGLE)
        assert _marks(settled_store(here, there, Side.GOOGLE)) == ["- a1"]


class TestATaskAddedHereUnderATaskDeletedAtGoogle:
    _HERE = _here((*_ERRANDS, _task("local-g", "20", "a")))
    _THERE = _google((_B, _B1), _LATER_AT_GOOGLE)

    def test_kept_its_parent_is_as_added_here_with_every_subtask(self) -> None:
        assert _marks(settled_store(self._HERE, self._THERE, Side.HERE)) == [
            "+ a",
            "+ a1",
            "+ local-g",
        ]

    def test_with_the_version_of_google_it_is_gone(self) -> None:
        assert _ids(settled_store(self._HERE, self._THERE, Side.GOOGLE)) == ["b", "b1"]


class TestATaskAddedAtGoogleUnderATaskDeletedHere:
    _HERE = _here((_B, _B1))
    _THERE = _google((*_ERRANDS, _task("g", "20", "a")), _LATER_AT_GOOGLE)

    def test_with_the_version_of_this_machine_it_is_deleted_here_too(self) -> None:
        assert _marks(settled_store(self._HERE, self._THERE, Side.HERE)) == ["- a", "- a1", "- g"]

    def test_taken_from_google_its_parent_comes_back_with_every_subtask(self) -> None:
        assert _ids(settled_store(self._HERE, self._THERE, Side.GOOGLE)) == [
            "a",
            "a1",
            "b",
            "b1",
            "g",
        ]


class TestATaskEachSidePutUnderATaskTheOtherSideDeleted:
    _C = _task("c", "30")
    _BASE = pulled_store(Store(), _google((_A, _B, _C)))
    _HERE = replace(
        _BASE, lists=(replace(_BASE.lists[0], tasks=(_A, replace(_C, parent="a", position="5"))),)
    )
    _THERE = _google((_B, replace(_C, parent="b", position="5")))

    def test_it_is_one_conflict(self) -> None:
        assert _named(settled_store(self._HERE, self._THERE, Side.HERE)) == ["c"]

    def test_kept_it_stays_under_its_parent_here_which_is_as_added(self) -> None:
        assert _marks(settled_store(self._HERE, self._THERE, Side.HERE)) == ["+ a", "~ c", "- b"]

    def test_taken_from_google_it_stands_under_its_parent_there_which_comes_back(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.GOOGLE)
        assert {task.id: task.parent for task in settled.store.lists[0].tasks} == {
            "b": None,
            "c": "b",
        }


class TestATaskAddedHereUnderATaskThatIsAConflictItself:
    _HERE = _here((replace(_A, title="A here"), _A1, _B, _B1, _task("local-g", "20", "a")))

    def test_it_is_settled_too_where_its_parent_is_gone(self) -> None:
        settled = settled_store(self._HERE, _google((_B, _B1), _LATER_AT_GOOGLE), Side.GOOGLE)
        assert _named(settled) == ["a", "local-g"]

    def test_it_is_no_conflict_where_its_parent_is_kept(self) -> None:
        settled = settled_store(self._HERE, _google((_B, _B1), _LATER_AT_GOOGLE), Side.HERE)
        assert _named(settled) == ["a"]


class TestATaskChangedHereUnderAParentNeitherSideHolds:
    """A subtask Google lists under a parent it does not list, which a pull stores as it is."""

    _LOST = _task("o", "30", "nowhere")
    _BASE = pulled_store(Store(), _google((_A, _LOST)))
    _HERE = replace(
        _BASE, lists=(replace(_BASE.lists[0], tasks=(_A, replace(_LOST, title="o here"))),)
    )
    _THERE = _google((replace(_A, title="A there"), _LOST))

    @pytest.mark.parametrize("side", Side)
    def test_it_is_no_conflict_to_settle(self, side: Side) -> None:
        assert settled_store(self._HERE, self._THERE, side).conflicts == ()

    @pytest.mark.parametrize("side", Side)
    def test_the_change_made_here_stays_whatever_the_side(self, side: Side) -> None:
        settled = settled_store(self._HERE, self._THERE, side)
        assert settled.store.lists[0].tasks[1] == replace(self._LOST, title="o here")


class TestATaskChangedOnBothSidesUnderAParentNeitherSideHolds:
    _LOST = _task("o", "30", "nowhere")
    _BASE = pulled_store(Store(), _google((_A, _LOST)))
    _HERE = replace(
        _BASE, lists=(replace(_BASE.lists[0], tasks=(_A, replace(_LOST, title="o here"))),)
    )
    _THERE = _google((_A, replace(_LOST, title="o there")))

    def test_kept_it_becomes_a_top_level_task(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.HERE)
        assert settled.store.lists[0].tasks[1] == replace(self._LOST, title="o here", parent=None)

    def test_the_version_of_google_is_taken_as_google_holds_it(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.GOOGLE)
        assert settled.store.lists[0].tasks[1] == replace(self._LOST, title="o there")


class TestATaskListRenamedOnBothSidesWithATaskChangedOnBothSides:
    _HERE = with_retitled_list(_here((replace(_A, title="A here"), _A1, _B, _B1)), 0, "E here")
    _THERE = Store(
        (
            StoredList(
                TaskList("l1", "E there", "t"), (replace(_A, title="A there"), _A1, _B, _B1)
            ),
            _LATER_AT_GOOGLE,
        )
    )

    def test_kept_both_are_still_changes(self) -> None:
        assert _marks(settled_store(self._HERE, self._THERE, Side.HERE)) == ["~ E here", "~ A here"]

    def test_taken_from_google_both_are_as_google_holds_them(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.GOOGLE)
        assert settled.store == pulled_store(self._HERE, self._THERE)


class TestATaskListRenamedHereAndDeletedAtGoogle:
    _HERE = with_retitled_list(_PULLED, 1, "Later here")
    _THERE = _google()

    def test_kept_it_is_as_made_here(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.HERE)
        assert list_is_made_here(settled.store.lists[1]) is True

    def test_kept_each_of_its_tasks_is_added(self) -> None:
        assert _marks(settled_store(self._HERE, self._THERE, Side.HERE)) == ["+ Later here", "+ d"]

    def test_with_the_version_of_google_it_is_gone(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.GOOGLE)
        assert [stored.task_list.id for stored in settled.store.lists] == ["l1"]


class TestATaskListKeptWithATaskUnderAParentItDoesNotHold:
    def test_that_task_becomes_a_top_level_one(self) -> None:
        lost = StoredList(TaskList("l2", "Later", ""), (_task("o", "10", "nowhere"),))
        here = with_retitled_list(pulled_store(Store(), _google(_ERRANDS, lost)), 1, "Later here")
        settled = settled_store(here, _google(), Side.HERE)
        assert settled.store.lists[1].tasks == (_task("o", "10"),)


class TestATaskListDeletedHereAndChangedAtGoogle:
    _HERE = with_removed_list(_PULLED, 1)
    _THERE = _google(
        _ERRANDS,
        StoredList(TaskList("l2", "Later there", ""), (replace(_LATER[0], title="D"), _B)),
    )

    def test_kept_deleted_it_is_remembered_as_google_holds_it(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.HERE)
        base = based_tasks(self._THERE.lists[1].tasks)
        assert settled.store.removed == (RemovedList("l2", 2, "Later there", ("D", "b"), base),)

    def test_taken_from_google_it_comes_back_whole(self) -> None:
        settled = settled_store(self._HERE, self._THERE, Side.GOOGLE)
        assert settled.store == pulled_store(self._HERE, self._THERE)


class TestAChangeWithNoConflictBesideOne:
    """A changed on both sides, while b was retitled here alone and d at Google alone."""

    _HERE = _here((replace(_A, title="A here"), _A1, replace(_B, title="B here"), _B1))
    _THERE = _google(
        (replace(_A, title="A there"), _A1, _B, _B1),
        StoredList(TaskList("l2", "Later", ""), (replace(_LATER[0], title="D there"),)),
    )

    @pytest.mark.parametrize(
        ("side", "left"), [(Side.HERE, ["~ A here", "~ B here"]), (Side.GOOGLE, ["~ B here"])]
    )
    def test_the_other_change_made_here_is_kept(self, side: Side, left: list[str]) -> None:
        assert _marks(settled_store(self._HERE, self._THERE, side)) == left

    @pytest.mark.parametrize("side", Side)
    def test_the_other_change_of_google_is_taken(self, side: Side) -> None:
        settled = settled_store(self._HERE, self._THERE, side)
        assert settled.store.lists[1].tasks[0].title == "D there"

    @pytest.mark.parametrize("side", Side)
    def test_google_holds_no_change_the_store_left_did_not_bring(self, side: Side) -> None:
        settled = settled_store(self._HERE, self._THERE, side)
        assert unpulled_change_count(settled.store, self._THERE) == 0


class TestAMergeWithNoConflict:
    @pytest.mark.parametrize("side", Side)
    def test_the_store_is_the_one_the_merge_leaves(self, side: Side) -> None:
        here = _here((replace(_A, title="A here"), _A1, _B, _B1))
        there = _google((_A, _A1, replace(_B, title="B there"), _B1), _LATER_AT_GOOGLE)
        assert settled_store(here, there, side) == SettledStore(merged_store(here, there).store)
