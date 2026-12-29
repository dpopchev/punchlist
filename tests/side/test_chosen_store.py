"""The store after the version of one side is chosen for one conflict: the others wait on, and with
the last one chosen the other changes of Google are merged, as a pull with a side leaves it."""

from dataclasses import dataclass, replace

import pytest

from punchlist.side import Side, chosen_store, settled_store
from punchlist.store import (
    Store,
    StoredList,
    merged_store,
    pulled_store,
    unpulled_change_count,
    with_added_task,
    with_indented_task,
    with_removed_list,
    with_removed_task,
    with_retitled_list,
    with_retitled_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.model


def _task(key: str, position: str, parent: str | None = None) -> Task:
    """An invented open task whose title is its id."""
    return Task(key, key, "", TaskStatus.NEEDS_ACTION, None, None, "u", parent, position, False, ())


_A, _B, _C = _task("a", "10"), _task("b", "20"), _task("c", "30")
_D, _K = _task("d", "10"), _task("k", "10")
_A_THERE, _C_THERE = replace(_A, title="a there"), replace(_C, title="c there")
_LATER = StoredList(TaskList("l2", "Later", ""), (_D,))
# Kilo, in a task list of its own, is retitled at Google in every case: the change with no conflict.
_SPARE = StoredList(TaskList("l3", "Spare", ""), (_K,))
_SPARE_THERE = replace(_SPARE, tasks=(replace(_K, title="k there"),))


def _google(*errands: Task, others: tuple[StoredList, ...] = (_LATER,)) -> Store:
    """What Google lists now: Errands with the tasks given, the others and Spare."""
    return Store((StoredList(TaskList("l1", "Errands", ""), errands), *others, _SPARE_THERE))


_PULLED = pulled_store(
    Store(), Store((StoredList(TaskList("l1", "Errands", ""), (_A, _B, _C)), _LATER, _SPARE))
)
_GOLF = with_indented_task(
    with_added_task(_PULLED, 0, 0, title="golf", task_id="local-golf", below=True), 0, 1
)


@dataclass(frozen=True)
class _Way:
    """One way of a conflict: the store changed here and what Google lists now."""

    held: Store
    read: Store


_WAYS = {
    "changed on both sides": _Way(
        with_retitled_task(_PULLED, 0, 0, "a here"), _google(_A_THERE, _B, _C)
    ),
    "changed here, deleted at Google": _Way(
        with_retitled_task(_PULLED, 0, 2, "c here"), _google(_A, _B)
    ),
    "deleted here, changed at Google": _Way(
        with_removed_task(_PULLED, 0, 2), _google(_A, _B, _C_THERE)
    ),
    "changed here in a task list deleted at Google": _Way(
        with_retitled_task(_PULLED, 1, 0, "d here"), _google(_A, _B, _C, others=())
    ),
    "added here under a task deleted at Google": _Way(_GOLF, _google(_B, _C)),
    "added at Google under a task deleted here": _Way(
        with_removed_task(_PULLED, 0, 0), _google(_A, _B, _C, _task("s", "10", "a"))
    ),
    "a task list renamed on both sides": _Way(
        with_retitled_list(_PULLED, 1, "Later here"),
        _google(_A, _B, _C, others=(replace(_LATER, task_list=TaskList("l2", "There", "")),)),
    ),
    "a task list deleted here, changed at Google": _Way(
        with_removed_list(_PULLED, 1),
        _google(_A, _B, _C, others=(replace(_LATER, tasks=(replace(_D, title="d there"),)),)),
    ),
    "a subtask on each side of a task the other deleted": _Way(
        with_indented_task(with_removed_task(_PULLED, 0, 1), 0, 1),
        _google(_B, replace(_C, parent="b", position="10")),
    ),
    "a subtask added on each side under a task the other deleted": _Way(
        with_removed_task(_GOLF, 0, 2), _google(_B, _C, _task("s", "10", "b"))
    ),
    "a task that is a conflict itself, with a task added here under it": _Way(
        with_retitled_task(_GOLF, 0, 0, "a here"), _google(_B, _C)
    ),
}


def _chosen_for_all(way: _Way, side: Side) -> Store:
    """The store with the side chosen for the first conflict that waits, one after the other, for
    as many as three."""
    held = way.held
    for _ in range(3):
        waiting = merged_store(held, way.read).conflicts
        if waiting:
            held = chosen_store(held, way.read, waiting[0], side)
    return held


@pytest.mark.parametrize("side", list(Side))
@pytest.mark.parametrize("way", _WAYS.values(), ids=_WAYS.keys())
class TestOneSideChosenForEachConflictInTurn:
    def test_it_leaves_the_store_a_pull_with_that_side_leaves(self, way: _Way, side: Side) -> None:
        assert _chosen_for_all(way, side) == settled_store(way.held, way.read, side).store

    def test_it_leaves_no_change_of_google_to_pull(self, way: _Way, side: Side) -> None:
        assert unpulled_change_count(_chosen_for_all(way, side), way.read) == 0


# Alpha retitled on both sides and Charlie retitled here and deleted at Google.
_TWO = _Way(
    with_retitled_task(with_retitled_task(_PULLED, 0, 0, "a here"), 0, 2, "c here"),
    _google(_A_THERE, _B),
)
_ALPHA, _CHARLIE = merged_store(_TWO.held, _TWO.read).conflicts


def _titles(store: Store) -> list[str]:
    """The titles of the tasks of Errands, then those of Spare."""
    return [task.title for index in (0, 2) for task in store.lists[index].tasks]


class TestAConflictChosenWhileAnotherWaits:
    @pytest.mark.parametrize("side", list(Side))
    def test_the_other_alone_waits_on(self, side: Side) -> None:
        chosen = chosen_store(_TWO.held, _TWO.read, _ALPHA, side)
        assert merged_store(chosen, _TWO.read).conflicts == (_CHARLIE,)

    def test_the_other_changes_of_google_are_not_merged_yet(self) -> None:
        chosen = chosen_store(_TWO.held, _TWO.read, _ALPHA, Side.GOOGLE)
        assert _titles(chosen) == ["a there", "b", "c here", "k"]


class TestADifferentSideForEach:
    def test_each_keeps_its_own_and_the_other_changes_are_merged(self) -> None:
        first = chosen_store(_TWO.held, _TWO.read, _ALPHA, Side.GOOGLE)
        last = chosen_store(first, _TWO.read, _CHARLIE, Side.HERE)
        assert _titles(last) == ["a there", "b", "c here", "k there"]


class TestATaskAddedHereUnderATaskThatIsAConflictItself:
    def test_it_waits_once_the_version_of_google_is_taken_for_its_parent(self) -> None:
        way = _WAYS["a task that is a conflict itself, with a task added here under it"]
        (parent,) = merged_store(way.held, way.read).conflicts
        chosen = chosen_store(way.held, way.read, parent, Side.GOOGLE)
        waiting = merged_store(chosen, way.read).conflicts
        assert [each.task_id for each in waiting] == ["local-golf"]
