"""The side kept for a conflict -- the version of this machine or the version of Google, and the
store the merge leaves once each conflict is settled: by a pull with one side for all of them, by
the view one at a time with a side for each.

A conflict is settled in the store held, before the merge: with the version of this machine the
base takes what Google holds, so the change made here stays a change, now against what Google
holds; with the version of Google the store takes it with its base, so no change is left. The merge
(`merged_store`) then finds nothing changed on both sides there and does the rest, so the changes
with no conflict are merged as without a side.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from enum import Enum
from typing import assert_never

from punchlist.store import MergeConflict, RemovedList, Store, StoredList, merged_store
from punchlist.task import BaseTask, Task, based_tasks, position_between, subtree_ids


class Side(Enum):
    """The two sides of a conflict, each as the lines of a pull name it."""

    HERE = "this machine"
    GOOGLE = "Google"


@dataclass(frozen=True)
class SettledStore:
    """The store a pull leaves with every conflict settled with the version of one side, and the
    conflicts it settled, each task and task list once, none when there was none."""

    store: Store
    conflicts: tuple[MergeConflict, ...] = ()


def _without_entries(base: Sequence[BaseTask], ids: Collection[str]) -> tuple[BaseTask, ...]:
    """The base without the entries of those ids."""
    return tuple(entry for entry in base if entry.id not in ids)


def _with_entry(base: Sequence[BaseTask], google: Task) -> tuple[BaseTask, ...]:
    """The base with the entry of the task Google holds, in its place or at the end."""
    (entry,) = based_tasks((google,))
    if entry.id not in {each.id for each in base}:
        return (*base, entry)
    return tuple(entry if each.id == entry.id else each for each in base)


def _deleted_there(task: Task, held: Collection[str], there: Collection[str]) -> str | None:
    """The id of what the other side deleted of a task one side holds, `held` the ids of that side
    and `there` those of the other: its parent, else the task itself, None for neither."""
    if task.parent in held and task.parent not in there:
        return task.parent
    return None if task.id in there else task.id


def _task_kept(stored: StoredList, now: StoredList, task_id: str) -> StoredList:
    """The task list with the version of this machine of one task: its entry is that of the task
    Google holds, none where Google deleted it, so what differs here is a change made here.

    Where Google deleted the task or its parent, that deletion is undone: the task deleted there and
    each task below it that Google holds no more lose their entries, so they are as added here. A
    task under a parent neither side holds becomes a top-level task, as the view draws it.
    """
    here = {task.id: task for task in stored.tasks}
    there = {task.id: task for task in now.tasks}
    base = tuple(stored.base or ())
    if task_id in there:
        base = _with_entry(base, there[task_id])
    task = here.get(task_id)
    if task is None:
        return replace(stored, base=base)
    gone = _deleted_there(task, here, there)
    if gone is not None:
        base = _without_entries(base, subtree_ids(stored.tasks, gone) - there.keys())
    if task.parent is not None and task.parent not in here and task.parent not in there:
        top = replace(task, parent=None)
        tasks = tuple(top if each.id == task_id else each for each in stored.tasks)
        return replace(stored, tasks=tasks, base=base)
    return replace(stored, base=base)


def _task_taken(stored: StoredList, now: StoredList, task_id: str) -> StoredList:
    """The task list with the version of Google of one task: the task with its entry as Google holds
    it, neither where Google deleted it, so it is no change made here. The entry of a task Google
    deleted stays while a task held names it as its parent, until the merge drops it.

    Where the task or its parent was deleted here, that deletion is undone: the task deleted here
    and each task below it at Google that is not held here lose their entries, so the merge takes
    them as tasks added at Google.
    """
    here = {task.id for task in stored.tasks}
    there = {task.id: task for task in now.tasks}
    base = tuple(stored.base or ())
    google = there.get(task_id)
    if google is None:
        tasks = tuple(task for task in stored.tasks if task.id != task_id)
        if any(task.parent == task_id for task in tasks):
            # The entry says to the merge that this parent is deleted and not one never listed.
            return replace(stored, tasks=tasks, base=base)
        return replace(stored, tasks=tasks, base=_without_entries(base, (task_id,)))
    if task_id in here:
        base = _with_entry(base, google)
    gone = _deleted_there(google, there, here)
    if gone is not None:
        base = _without_entries(base, subtree_ids(now.tasks, gone) - here)
    tasks = tuple(google if task.id == task_id else task for task in stored.tasks)
    return replace(stored, tasks=tasks, base=base)


def _list_kept(stored: StoredList, now: StoredList | None) -> StoredList:
    """The task list with the version of this machine: its base title is the title Google gives it,
    and where Google deleted it, it is as made here with each of its tasks added, a task under a
    parent it does not hold a top-level one."""
    if now is not None:
        return replace(stored, base_title=now.task_list.title)
    ids = {task.id for task in stored.tasks}
    tasks = tuple(
        task if task.parent is None or task.parent in ids else replace(task, parent=None)
        for task in stored.tasks
    )
    return replace(stored, tasks=tasks, base=(), base_title=None)


def _list_taken(stored: StoredList, now: StoredList | None) -> StoredList | None:
    """The task list with the title Google gives it, None where Google deleted it."""
    if now is None:
        return None
    return replace(stored, task_list=now.task_list, base_title=now.task_list.title)


def _settled_task(stored: StoredList, now: StoredList, task_id: str, side: Side) -> StoredList:
    """The task list, held here and at Google, with the version of the side of one task."""
    match side:
        case Side.HERE:
            return _task_kept(stored, now, task_id)
        case Side.GOOGLE:
            return _task_taken(stored, now, task_id)
        case _:
            assert_never(side)


def _settled_list(
    stored: StoredList, now: StoredList | None, task_id: str | None, side: Side
) -> StoredList | None:
    """The task list with the version of the side of the task of that id, or of the task list itself
    for None; None for a task list that is gone."""
    if task_id is not None and now is not None:
        return _settled_task(stored, now, task_id, side)
    match side:
        case Side.HERE:
            return _list_kept(stored, now)
        case Side.GOOGLE:
            return _list_taken(stored, now)
        case _:
            assert_never(side)


def _settled_removed(gone: RemovedList, now: StoredList, side: Side) -> tuple[RemovedList, ...]:
    """What is kept of a task list removed here that Google changed: with the version of this
    machine it stays removed, remembered as Google holds it now, with that of Google it is
    forgotten, so the merge takes it as a task list added at Google."""
    match side:
        case Side.HERE:
            titles = tuple(task.title for task in now.tasks)
            base = based_tasks(now.tasks)
            return (RemovedList(gone.id, len(titles), now.task_list.title, titles, base),)
        case Side.GOOGLE:
            return ()
        case _:
            assert_never(side)


def _out_from_below(
    before: StoredList, settled: StoredList, now: StoredList, conflict: MergeConflict, side: Side
) -> StoredList:
    """The task list `settled` with no subtask of `conflict.below` under the task of the conflict
    where the version of the side makes that task a subtask itself, `before` the task list as it
    was held.

    Each of those subtasks takes the parent and the position the side gives it; one the side does
    not hold, or holds under that task too, becomes a top-level task after the new parent. Its
    other fields are those a merge keeps: as held where changed here, else as Google holds it.
    """
    chosen = {task.id: task for task in (before.tasks if side is Side.HERE else now.tasks)}
    nested = chosen.get(conflict.task_id or "")
    if nested is None or nested.parent not in chosen:
        return settled
    above = chosen[nested.parent].position
    tops = sorted(task.position for task in chosen.values() if task.parent is None)
    following = next((position for position in tops if position > above), None)
    entries = {entry.id: entry for entry in before.base or ()}
    here = {task.id: task for task in before.tasks}
    there = {task.id: task for task in now.tasks}
    tasks = {task.id: task for task in settled.tasks}
    base = tuple(settled.base or ())
    for task_id in conflict.below:
        mine = here.get(task_id)
        changed = mine is not None and based_tasks((mine,)) != (entries.get(task_id),)
        task = mine if changed else there.get(task_id, mine)
        if task is None:
            continue
        placed = chosen.get(task_id)
        if placed is None or placed.parent == nested.id:
            above = position_between(above, following) or task.position
            tasks[task_id] = replace(task, parent=None, position=above)
        else:
            tasks[task_id] = replace(task, parent=placed.parent, position=placed.position)
        if task_id in there:
            base = _with_entry(base, there[task_id])
    return replace(settled, tasks=tuple(tasks.values()), base=base)


def settled_conflict(held: Store, read: Store, conflict: MergeConflict, side: Side) -> Store:
    """The store held with one conflict of its merge with what Google lists, `read`, settled with
    the version of the side; everything else stays as it was, but for the subtasks that would be a
    second level under the task (`_out_from_below`)."""
    listed = {stored.task_list.id: stored for stored in read.lists}
    lists: list[StoredList] = []
    for stored in held.lists:
        if stored.task_list.id != conflict.list_id:
            lists.append(stored)
            continue
        now = listed.get(conflict.list_id)
        settled = _settled_list(stored, now, conflict.task_id, side)
        if conflict.below and settled is not None and now is not None:
            settled = _out_from_below(stored, settled, now, conflict, side)
        lists.extend(() if settled is None else (settled,))
    removed: list[RemovedList] = []
    for gone in held.removed:
        if gone.id != conflict.list_id:
            removed.append(gone)
            continue
        removed.extend(_settled_removed(gone, listed[gone.id], side))
    return Store(tuple(lists), tuple(removed))


def chosen_store(held: Store, read: Store, conflict: MergeConflict, side: Side) -> Store:
    """The store after the version of the side is chosen for one conflict of its merge with what
    Google lists, `read`, as the view settles them, one at a time and each with a side of its own.

    While another conflict waits the store is the one `settled_conflict` leaves, and no other change
    of Google is in it. With none left it is the one the merge leaves, so the other changes of
    Google are in it and Google holds none it did not bring, as after `settled_store`. The merge is
    made once and nothing is tried again, so a conflict that stayed one would be found again by the
    next merge and wait on.
    """
    settled = settled_conflict(held, read, conflict, side)
    merged = merged_store(settled, read)
    return settled if merged.conflicts else merged.store


def settled_store(held: Store, read: Store, side: Side) -> SettledStore:
    """The store a pull leaves that settles every conflict with the version of one side: `held` the
    store with its base and `read` what Google lists now.

    Each conflict of the merge is settled in the store held (`settled_conflict`) and the merge is
    made again, until it finds none: a task under a parent that was a conflict itself is one only
    once its parent is settled. A task or a task list settled is not changed on both sides again, so
    this ends. The store left is the one `merged_store` leaves, with every change that is no
    conflict, and Google holds no change it did not bring.
    """
    settled: dict[tuple[str, str | None], MergeConflict] = {}
    merged = merged_store(held, read)
    while merged.conflicts:
        for conflict in merged.conflicts:
            settled.setdefault((conflict.list_id, conflict.task_id), conflict)
            held = settled_conflict(held, read, conflict, side)
        merged = merged_store(held, read)
    return SettledStore(merged.store, tuple(settled.values()))
