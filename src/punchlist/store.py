"""The store of punchlist -- the copy of the task lists and tasks kept on this machine.

Its changes are the toggling, the moving, the retitling, the change of the notes and of the due
date, the making of a task a subtask or a top-level task again, the adding and the removing of a
task, and the adding and the removing of a task list; a pull writes its base, whole where it
replaces the store and for what it takes of Google where it merges the changes of both sides,
keeping the task lists removed here that Google still holds, and a push writes the base entry of
each task it sent, made or moved and takes away that of each task it deleted, the base title of
each task list it made or renamed, and forgets each task list removed that it deleted.
"""

import json
import os
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from enum import Enum
from functools import partial
from itertools import takewhile
from pathlib import Path

from punchlist.task import (
    BaseTask,
    Conflict,
    Mark,
    Task,
    TaskError,
    added_tasks,
    base_task_from_json,
    base_task_to_json,
    based_tasks,
    dated_tasks,
    indented_tasks,
    merged_tasks,
    moved_down_tasks,
    moved_up_tasks,
    noted_tasks,
    outdented_tasks,
    position_between,
    removed_tasks,
    retitled_tasks,
    task_changes,
    task_from_json,
    task_to_json,
    toggled_tasks,
)
from punchlist.task_list import TaskList, TaskListError, task_list_from_json, task_list_to_json
from punchlist.text_file import ReadText, read_text_file

_FORMAT = 1


class StoreFault(Enum):
    """The closed set of the reasons a store cannot be read."""

    NOT_A_STORE = "not a store"
    NOT_TEXT = "not text"
    FOLDER = "folder"
    NOT_READABLE = "not readable"
    CANNOT_OPEN = "cannot be opened"


class StoreError(ValueError):
    """A store cannot be read: its text holds no store, or its file cannot be read as text.

    `cause` says which; `path` names the file for every read cause and is None for a text.
    """

    def __init__(
        self,
        message: str,
        cause: StoreFault = StoreFault.NOT_A_STORE,
        path: Path | None = None,
    ) -> None:
        super().__init__(message)
        self.cause = cause
        self.path = path


@dataclass(frozen=True)
class StoredList:
    """A task list with its tasks.

    The tuple keeps the order the tasks were read in, the hidden ones too; the column of the tasks
    orders the shown ones by their positions, so the move of a task changes the positions of two
    tasks and nothing more. The base is the tasks as the last pull brought them, None for a task
    list that holds none; a pull writes it, and a push the entry of each task it sent, so a change
    made here is what differs from it.
    The base title is the title of the task list as that pull brought it, None where the base is
    and for a task list made on this machine, which holds an empty base and no base title.
    """

    task_list: TaskList
    tasks: tuple[Task, ...]
    base: tuple[BaseTask, ...] | None = None
    base_title: str | None = None


@dataclass(frozen=True)
class RemovedList:
    """A task list the last pull brought and this machine removed since: its id, the number of
    tasks its base held, its title, the titles of those tasks and that base.

    Its tasks are not kept, since the pull that goes on brings them back whole; the count is what
    the removal replaces, so it is told to the user before that pull, the titles are what the list
    of the changes names and the base is what the tasks Google lists are held against. An empty
    title and fewer titles than the count are what a store wrote before the titles were kept reads
    as, and no base is what one wrote before the base was kept reads as.
    """

    id: str
    task_count: int
    title: str = ""
    task_titles: tuple[str, ...] = ()
    base: tuple[BaseTask, ...] | None = None


@dataclass(frozen=True)
class Store:
    """The stored lists of the account, in the order of this machine.

    Google gives a task list no position, so the order of the tuple is the one place the order
    of the task lists lives; it is the order of the file, and the user moves it. The task lists
    removed on this machine since the last pull are kept apart, so the count of the changes holds
    them; a pull that replaces the store empties them, one that merges keeps those Google still
    holds, and a push forgets each it deleted.
    """

    lists: tuple[StoredList, ...] = ()
    removed: tuple[RemovedList, ...] = ()

    @property
    def list_count(self) -> int:
        """How many task lists the store holds."""
        return len(self.lists)

    @property
    def task_count(self) -> int:
        """How many tasks the store holds, in all its task lists."""
        return sum(len(stored.tasks) for stored in self.lists)


@dataclass(frozen=True)
class Change:
    """One change made on this machine since the last pull: a task or a task list added, changed
    or deleted.

    The title is that of the task or of the task list, and `task_list` the title of the task list
    the task is in, None when the change is of the task list itself.
    """

    mark: Mark
    title: str
    task_list: str | None


def local_changes(store: Store) -> tuple[Change, ...]:
    """The changes the store holds that were made on this machine since the last pull: the one
    home of what a change is, which `local_change_count` counts and `punch status` lists.

    The task lists come in the order of the store, and in each the added changes come first, then
    the changed, then the deleted, a change of the task list itself before those of its tasks of
    that mark. A change is a task that differs from its entry in the base of its list or has none,
    as one added here, and an entry that has no task (`task_changes`); a task list whose title
    differs from the base title is changed, one; a task list made here, which holds an empty base
    and no base title, is added, and so is each task added to it; a task list removed here is
    deleted, with one change for each task its base held, as a task removed with its subtasks is
    one for each, and comes after the task lists held, in the order they were removed. A task list
    with no base holds none, a rename edited back is none, and moving a task list changes nothing.
    A task list removed before its title was kept is named by an empty title.
    """
    changes: list[Change] = []
    for stored in store.lists:
        title = stored.task_list.title
        own = {
            Mark.ADDED: int(list_is_made_here(stored)),
            Mark.CHANGED: int(list_is_renamed(stored)),
        }
        tasks = task_changes(stored.tasks, stored.base)
        for mark in Mark:
            changes.extend([Change(mark, title, None)] * own.get(mark, 0))
            changes.extend(
                Change(mark, change.title, title) for change in tasks if change.mark is mark
            )
    for gone in store.removed:
        changes.append(Change(Mark.DELETED, gone.title, None))
        titles = (*gone.task_titles, *[""] * gone.task_count)[: gone.task_count]
        changes.extend(Change(Mark.DELETED, each, gone.title) for each in titles)
    return tuple(changes)


def local_change_count(store: Store) -> int:
    """How many changes the store holds that were made on this machine since the last pull.

    The number of the changes `local_changes` gives, so the count a pull keeps and names in its
    line and the lines `punch status` prints are one reading of the store.
    """
    return len(local_changes(store))


def never_pulled(store: Store) -> bool:
    """Whether the store holds no pull: none of its task lists holds a base and none is removed.

    The demo, a store written before the base was kept, a store with no task list and one that
    only holds task lists made here with no base to hold them against are as that, so there is
    nothing a change could be compared with. A store a pull wrote from an account with no task
    list is as that too.
    """
    return not store.removed and all(stored.base is None for stored in store.lists)


def _unpulled_in_tasks(base: Sequence[BaseTask], listed: Iterable[Task]) -> int:
    """How many tasks differ between the base and the tasks Google lists: one for each id on one
    side alone and one for each id on both whose entries differ."""
    held = {entry.id: entry for entry in base}
    now = {entry.id: entry for entry in based_tasks(listed)}
    return len(held.keys() ^ now.keys()) + sum(
        1 for key in held.keys() & now.keys() if held[key] != now[key]
    )


def _unpulled_in_removed(gone: RemovedList, listed: StoredList) -> int:
    """How many changes Google holds in a task list removed here: its title, when one is kept, and
    its tasks against the base kept of it, as those of a task list held (`_unpulled_in_tasks`).
    With no base kept, each title of a task that is more or fewer at Google than the titles the
    store keeps is one, and no other change of a task is seen."""
    retitled = int(bool(gone.title) and listed.task_list.title != gone.title)
    if gone.base is not None:
        return retitled + _unpulled_in_tasks(gone.base, listed.tasks)
    titles = Counter(task.title for task in listed.tasks)
    kept = Counter(gone.task_titles)
    return retitled + (titles - kept).total() + (kept - titles).total()


def unpulled_change_count(store: Store, read: Store) -> int:
    """How many changes Google holds that the last pull did not bring: what Google lists now,
    `read`, held against the base of the store, whatever was changed on this machine since.

    A task list a pull wrote counts one when Google gives it another title than its base title,
    and one for each task that differs from its entry in the base in a field the base keeps, one
    Google added and one it deleted; a task list Google deleted counts one and one for each entry
    of its base. A task list removed here counts as `_unpulled_in_removed` says, and one and one
    for each task it held when Google deleted it too. A task list Google holds that the store
    neither holds nor removed is one added there, one and one for each of its tasks. A task list
    made here and one with no base count none; the hidden flag, the completed time, the updated
    time and the links of a task are not kept in the base, so a change of them counts none.
    """
    listed = {stored.task_list.id: stored for stored in read.lists}
    count = 0
    for stored in store.lists:
        if stored.base is None or list_is_made_here(stored):
            continue
        now = listed.get(stored.task_list.id)
        if now is None:
            count += 1 + len(stored.base)
            continue
        renamed = stored.base_title is not None and now.task_list.title != stored.base_title
        count += int(renamed) + _unpulled_in_tasks(stored.base, now.tasks)
    for gone in store.removed:
        now = listed.get(gone.id)
        count += 1 + gone.task_count if now is None else _unpulled_in_removed(gone, now)
    known = {stored.task_list.id for stored in store.lists} | {gone.id for gone in store.removed}
    return count + sum(1 + len(now.tasks) for key, now in listed.items() if key not in known)


def list_is_made_here(stored: StoredList) -> bool:
    """Whether the task list was made on this machine: its base is empty and it has no base title.

    A task list a pull wrote holds the base title, and one with a base of tasks and no base title is
    one a version before the titles were kept wrote; neither is made here, and nor is one with no
    base.
    """
    return stored.base == () and stored.base_title is None


def list_is_renamed(stored: StoredList) -> bool:
    """Whether the task list holds a base title and its title is another."""
    return stored.base_title is not None and stored.task_list.title != stored.base_title


def _swapped(lists: tuple[StoredList, ...], first: int) -> tuple[StoredList, ...]:
    """The lists with the two at `first` and `first + 1` in each other's places."""
    return (*lists[:first], lists[first + 1], lists[first], *lists[first + 2 :])


def moved_down_store(store: Store, index: int) -> Store:
    """The store with the task list at `index` one place down, holding what it held.

    The last place, a place past it and a negative one leave the store as it is.
    """
    if not 0 <= index < store.list_count - 1:
        return store
    return replace(store, lists=_swapped(store.lists, index))


def moved_up_store(store: Store, index: int) -> Store:
    """The store with the task list at `index` one place up, holding what it held.

    The first place, a place past the last and a negative one leave the store as it is.
    """
    if not 1 <= index < store.list_count:
        return store
    return replace(store, lists=_swapped(store.lists, index - 1))


def _with_changed_task(
    store: Store,
    list_index: int,
    task_index: int,
    changed: Callable[[Sequence[Task], int], tuple[Task, ...]],
) -> Store:
    """The store with the tasks of the task list at `list_index` as `changed` gives them.

    The store itself comes back when the task list is not there or `changed` leaves its tasks as
    they were.
    """
    if not 0 <= list_index < store.list_count:
        return store
    stored = store.lists[list_index]
    tasks = changed(stored.tasks, task_index)
    if tasks == stored.tasks:
        return store
    return replace(
        store,
        lists=(
            *store.lists[:list_index],
            replace(stored, tasks=tasks),
            *store.lists[list_index + 1 :],
        ),
    )


def with_moved_down_task(
    store: Store, list_index: int, task_index: int, *, show_completed: bool = True
) -> Store:
    """The store with the task in the row `task_index` of the task list `list_index` one place down.

    The row is the row of the column of the tasks of that task list, which draws `shown_tasks`.
    The task goes one place down among its shown siblings of its own group, open or completed, its
    subtasks with it, by the positions the two exchange; every hidden task, every task of the other
    group, the order of the tasks in the tuple and every other task list stay as they were. A task
    list or a row that is not there, and a task with no shown sibling of its group below it, leave
    the store as it is.
    """
    return _with_changed_task(
        store, list_index, task_index, partial(moved_down_tasks, show_completed=show_completed)
    )


def with_moved_up_task(
    store: Store, list_index: int, task_index: int, *, show_completed: bool = True
) -> Store:
    """The store with the task in the row `task_index` of the task list `list_index` one place up.

    As `with_moved_down_task`, the first sibling of its group being the one it leaves alone.
    """
    return _with_changed_task(
        store, list_index, task_index, partial(moved_up_tasks, show_completed=show_completed)
    )


def with_toggled_task(
    store: Store, list_index: int, task_index: int, *, show_completed: bool = True
) -> Store:
    """The store with the task in the row `task_index` of the task list `list_index` toggled.

    The row is the row of the column of the tasks of that task list, which draws `shown_tasks`.
    The task is given the other status, open or completed, so the column draws it in the other
    group; every hidden task, the order of the tasks in the tuple, the positions and every other
    task list stay as they were. A task list or
    a row that is not there leaves the store as it is, the very same object.
    """
    return _with_changed_task(
        store, list_index, task_index, partial(toggled_tasks, show_completed=show_completed)
    )


def with_retitled_task(
    store: Store, list_index: int, task_index: int, title: str, *, show_completed: bool = True
) -> Store:
    """The store with the task in the row `task_index` of the task list `list_index` retitled.

    The row is the row of the column of the tasks of that task list, which draws `shown_tasks`.
    The task is given that title and no other field changes; every hidden task, the order of the
    tasks in the tuple, the positions, the base and every other task list stay as they were, so
    the retitled task differs from its entry in the base. A task list or a row that is not there
    and a title the task holds already leave the store as it is, the very same object.
    """
    return _with_changed_task(
        store,
        list_index,
        task_index,
        partial(retitled_tasks, title=title, show_completed=show_completed),
    )


def with_noted_task(
    store: Store, list_index: int, task_index: int, notes: str, *, show_completed: bool = True
) -> Store:
    """The store with the task in the row `task_index` of the task list `list_index` given notes.

    As `with_retitled_task`, the notes in place of the title: no other field changes, the base is
    kept, so the task differs from its entry in the base. A task list or a row that is not there
    and notes the task holds already leave the store as it is, the very same object.
    """
    return _with_changed_task(
        store,
        list_index,
        task_index,
        partial(noted_tasks, notes=notes, show_completed=show_completed),
    )


def with_dated_task(
    store: Store, list_index: int, task_index: int, due: str | None, *, show_completed: bool = True
) -> Store:
    """The store with the task in the row `task_index` of the task list `list_index` given a due.

    As `with_retitled_task`, the due date in place of the title, None taking it away. A task list
    or a row that is not there and a due date the task holds already leave the store as it is,
    the very same object.
    """
    return _with_changed_task(
        store,
        list_index,
        task_index,
        partial(dated_tasks, due=due, show_completed=show_completed),
    )


def with_indented_task(
    store: Store, list_index: int, task_index: int, *, show_completed: bool = True
) -> Store:
    """The store with the task in the row `task_index` of the task list `list_index` a subtask.

    The task becomes the last subtask of the top-level task above it and no other field changes;
    every other task, the order of the tuple, the base and every other task list stay as they were,
    so the task differs from its entry in the base by its parent and its position. A task list or
    a row that is not there, a task that cannot be one (`indented_tasks`) leave the store as it
    is, the very same object.
    """
    return _with_changed_task(
        store, list_index, task_index, partial(indented_tasks, show_completed=show_completed)
    )


def with_outdented_task(
    store: Store, list_index: int, task_index: int, *, show_completed: bool = True
) -> Store:
    """The store with the subtask in the row `task_index` of the task list `list_index` top-level.

    As `with_indented_task`: the task becomes a top-level task below its former parent
    (`outdented_tasks`), and a task list or a row that is not there and a task that is drawn at
    the top level leave the store as it is, the very same object.
    """
    return _with_changed_task(
        store, list_index, task_index, partial(outdented_tasks, show_completed=show_completed)
    )


def with_removed_task(
    store: Store, list_index: int, task_index: int, *, show_completed: bool = True
) -> Store:
    """The store with the task in the row `task_index` of the task list `list_index` removed.

    The row is the row of the column of the tasks of that task list, which draws `shown_tasks`.
    The task goes with every task below it, the hidden ones included, so none is left naming a
    parent that is gone; every other task, the order of the tuple, the positions, the base and
    every other task list stay as they were, so each task removed that the base holds is a change
    made on this machine. A task list or a row that is not there leaves the store as it is, the
    very same object.
    """
    return _with_changed_task(
        store, list_index, task_index, partial(removed_tasks, show_completed=show_completed)
    )


def with_retitled_list(store: Store, list_index: int, title: str) -> Store:
    """The store with the task list at `list_index` given that title and nothing else changed.

    Its tasks, its base, its base title and every other task list stay as they were, and so does
    the updated time of the task list, since the clock is not read on this machine; the task list
    differs from its base title until it is given the title back. An index that is not there and a
    title the task list holds already give the store as it is, the very same object.
    """
    if not 0 <= list_index < store.list_count:
        return store
    stored = store.lists[list_index]
    if stored.task_list.title == title:
        return store
    retitled = replace(stored, task_list=replace(stored.task_list, title=title))
    return replace(
        store, lists=(*store.lists[:list_index], retitled, *store.lists[list_index + 1 :])
    )


def with_added_task(
    store: Store,
    list_index: int,
    task_index: int,
    *,
    title: str,
    task_id: str,
    below: bool,
    show_completed: bool = True,
) -> Store:
    """The store with a new open task of that title and id beside the task in the row `task_index`.

    The row is the row of the column of the tasks of the task list `list_index`, which shows no
    hidden task. The new task is below that task and its subtasks, or above it (`below` false),
    under the same parent; a task list that shows no task gets its first task at row 0. It is the
    last of the tuple and no other task changes, no position and no hidden task; the base and
    every other task list stay as they were, so the new task has no entry in the base. A task list
    or a row that is not there, an id the task list holds, and a place that is none, give the
    store as it is, the very same object.
    """
    return _with_changed_task(
        store,
        list_index,
        task_index,
        partial(
            added_tasks, title=title, task_id=task_id, below=below, show_completed=show_completed
        ),
    )


def with_added_list(
    store: Store, list_index: int, *, title: str, list_id: str, below: bool
) -> Store:
    """The store with a new task list of that title and id beside the one at `list_index`.

    The new task list is right below that one, or right above it (`below` false), in the order of
    the store; a store with no task list gets its first, whatever the index. It holds no task, an
    empty base and no base title, which is what tells it from a task list a pull wrote, so it
    counts one change and each task added to it counts one more; its updated time is empty, since
    the clock is not read on this machine. Every other task list and the task lists removed stay
    as they were. An index that is not there in a store that holds a task list, and an id a task
    list or a removed one holds, give the store as it is, the very same object.
    """
    if any(stored.task_list.id == list_id for stored in store.lists) or any(
        gone.id == list_id for gone in store.removed
    ):
        return store
    if store.lists and not 0 <= list_index < store.list_count:
        return store
    at = 0 if not store.lists else list_index + int(below)
    added = StoredList(TaskList(list_id, title, ""), (), (), None)
    return replace(store, lists=(*store.lists[:at], added, *store.lists[at:]))


def with_removed_list(store: Store, list_index: int) -> Store:
    """The store with the task list at `list_index` removed, with its tasks.

    A task list a pull wrote is remembered as removed, with the number of tasks its base held, its
    title, their titles and that base, so punch status lists it and each task of it, and the base
    can be compared with what Google lists; a pull that merges keeps it removed while Google holds
    it as the store keeps it, and a push deletes it at Google and forgets it. One made on this
    machine and one a pull never wrote leave no trace. The title kept is the base title,
    the one of the last pull, whatever the task list was renamed to here since, so a task list
    renamed and removed here is not read as one Google renamed; where no base title is stored it
    is the title the task list holds. The order of the other task lists is kept. An index that is
    not there gives the store as it is, the very same object.
    """
    if not 0 <= list_index < store.list_count:
        return store
    stored = store.lists[list_index]
    gone = (
        ()
        if stored.base is None or list_is_made_here(stored)
        else (
            RemovedList(
                stored.task_list.id,
                len(stored.base),
                stored.task_list.title if stored.base_title is None else stored.base_title,
                tuple(entry.title for entry in stored.base),
                stored.base,
            ),
        )
    )
    return Store(
        (*store.lists[:list_index], *store.lists[list_index + 1 :]), (*store.removed, *gone)
    )


def _pulled_list(stored: StoredList) -> StoredList:
    """The task list as Google gave it, holding the base of its tasks and its title as the base
    title, so it holds no change made on this machine."""
    return replace(stored, base=based_tasks(stored.tasks), base_title=stored.task_list.title)


def pulled_store(held: Store, read: Store) -> Store:
    """The store a pull leaves that replaces the store: the task lists `read` from Google, in the
    places `held` has them.

    A task list is the same task list by its id. One the held store has stays in its place among
    the held ones; one it has not, new at Google, goes after them in the order Google gave; one
    held and not read, deleted at Google, is gone. A task list is whole as Google gave it, its
    title and its tasks included, and holds the base of those tasks and the base title, so the
    store holds no change made on this machine. After a pull the functions that write an entry of
    the base are those that take a task Google answered, made, moved or deleted, as
    `with_sent_task`, `with_inserted_task`, `with_moved_task` and `with_deleted_task` do; those that
    write the base title are those that take a task list Google made or renamed, as
    `with_inserted_list` and `with_sent_list` do; `pulled_store` and `merged_store` write both
    whole. The held store is the order alone.
    """
    place: dict[str, int] = {}
    for stored in held.lists:
        place.setdefault(stored.task_list.id, len(place))
    ordered = sorted(read.lists, key=lambda stored: place.get(stored.task_list.id, len(place)))
    return Store(tuple(_pulled_list(stored) for stored in ordered))


@dataclass(frozen=True)
class MergeConflict:
    """One task or task list changed on both sides since the last pull: the way, its title, as
    `TaskConflict` gives it for a task, `task_list` the title its task list holds here, None when
    the conflict is of the task list itself, the id of the task list and the id of the task, None
    too for a conflict of the task list; `below` is that of `TaskConflict`."""

    conflict: Conflict
    title: str
    task_list: str | None
    list_id: str
    task_id: str | None
    below: tuple[str, ...] = ()


@dataclass(frozen=True)
class MergedStore:
    """The store a pull leaves that keeps the changes made here and takes those of Google, with
    the conflicts, none when the two sides changed different things; with a conflict the store is
    not one to save."""

    store: Store
    conflicts: tuple[MergeConflict, ...] = ()


@dataclass(frozen=True)
class _MergedList:
    """What a merge keeps of a task list a pull wrote, None for none, with the conflicts of it and
    of its tasks."""

    stored: StoredList | None
    conflicts: tuple[MergeConflict, ...]


def _titled_list(stored: StoredList, now: StoredList) -> StoredList | None:
    """The task list held with the title and the base title a merge gives it, `now` the one Google
    lists of its id, None where it was renamed here and at Google to two titles.

    Google's task list and title, which becomes the base title, where it was not renamed here or
    Google holds the title given here; the task list held with its base title where Google keeps
    that title.
    """
    base_title = stored.task_list.title if stored.base_title is None else stored.base_title
    here, there = stored.task_list.title, now.task_list.title
    if here in (base_title, there):
        return replace(stored, task_list=now.task_list, base_title=there)
    if there == base_title:
        return replace(stored, base_title=base_title)
    return None


def _merged_list(
    stored: StoredList, base: Sequence[BaseTask], now: StoredList | None
) -> _MergedList:
    """What a merge keeps of a task list a pull wrote, `base` its base and `now` the one Google
    lists of its id, None for one Google deleted."""
    title, list_id = stored.task_list.title, stored.task_list.id
    if now is None:
        changed = list_is_renamed(stored) or bool(task_changes(stored.tasks, base))
        deleted = MergeConflict(Conflict.DELETED_AT_GOOGLE, title, None, list_id, None)
        return _MergedList(None, (deleted,) if changed else ())
    titled = _titled_list(stored, now)
    tasks = merged_tasks(stored.tasks, base, now.tasks)
    renamed = MergeConflict(Conflict.CHANGED_ON_BOTH_SIDES, title, None, list_id, None)
    conflicts = (
        *(() if titled is not None else (renamed,)),
        *(
            MergeConflict(each.conflict, each.title, title, list_id, each.task_id, each.below)
            for each in tasks.conflicts
        ),
    )
    if titled is None:
        return _MergedList(None, conflicts)
    return _MergedList(replace(titled, tasks=tasks.tasks, base=tasks.base), conflicts)


def merged_store(held: Store, read: Store) -> MergedStore:
    """The store a pull leaves that keeps the changes made on this machine and takes those of
    Google: `held` the store with its base and `read` what Google lists now.

    A task list is the same task list by its id. One made here is kept as it is, and one with no
    base, which holds no change, is Google's as `pulled_store` gives it, or gone. One a pull wrote
    keeps its title and its base title where it was renamed here and Google keeps the base title;
    else it takes the title of Google, which becomes its base title. Its tasks are merged as
    `merged_tasks` merges them. One Google deleted is gone where it holds no change made here, its
    title included. A task list removed here stays removed while Google holds it with the title
    and the tasks the store keeps of it, by the comparison `unpulled_change_count` uses, and
    is forgotten where Google deleted it too. A task list Google added comes after the task lists
    held, in the order Google gave, as `pulled_store` gives it. The task lists held keep their
    order, so `local_changes` of the store left lists the changes of the store held, a task list
    renamed at Google named by its new title, less those Google holds as they stand here. Every
    other task or task list changed on both sides is a conflict: a task list renamed here and at
    Google to two titles, one changed here and deleted at Google, one removed here while Google
    holds another title or other tasks of it, and each conflict of its tasks, two levels of
    subtasks among them, named with the title of the task list here; each names the id of its task
    list and that of its task, none for a conflict of a task list. They come in the order of the
    store, the task lists removed last.
    """
    listed = {stored.task_list.id: stored for stored in read.lists}
    lists: list[StoredList] = []
    conflicts: list[MergeConflict] = []
    for stored in held.lists:
        now = listed.get(stored.task_list.id)
        if list_is_made_here(stored):
            lists.append(stored)
        elif stored.base is None:
            lists.extend(() if now is None else (_pulled_list(now),))
        else:
            merged = _merged_list(stored, stored.base, now)
            lists.extend(() if merged.stored is None else (merged.stored,))
            conflicts.extend(merged.conflicts)
    removed: list[RemovedList] = []
    for gone in held.removed:
        now = listed.get(gone.id)
        if now is not None and _unpulled_in_removed(gone, now):
            conflicts.append(MergeConflict(Conflict.DELETED_HERE, gone.title, None, gone.id, None))
        elif now is not None:
            removed.append(gone)
    known = {stored.task_list.id for stored in held.lists} | {gone.id for gone in held.removed}
    lists.extend(_pulled_list(now) for key, now in listed.items() if key not in known)
    return MergedStore(Store(tuple(lists), tuple(removed)), tuple(conflicts))


def with_sent_task(store: Store, list_id: str, sent: Task) -> Store:
    """The store with the task Google answered to a push in the place of the task of its id.

    In the task list of that id the task becomes `sent`, the completed time and the updated time
    Google set included, and its entry in the base becomes the entry of `sent`, so the store holds
    no change of that task, even where Google keeps another text than the one sent. Every other
    task, entry and task list stays as it was, and so does the order of the tuple. A task list
    that is not there or holds no base, a task it does not hold and a task with no entry in the
    base, as one added here, give the store as it is, the very same object.
    """
    index = next((i for i, s in enumerate(store.lists) if s.task_list.id == list_id), None)
    if index is None:
        return store
    stored = store.lists[index]
    if stored.base is None or sent.id not in {entry.id for entry in stored.base}:
        return store
    if sent.id not in {task.id for task in stored.tasks}:
        return store
    (sent_entry,) = based_tasks((sent,))
    changed = replace(
        stored,
        tasks=tuple(sent if task.id == sent.id else task for task in stored.tasks),
        base=tuple(sent_entry if entry.id == sent.id else entry for entry in stored.base),
    )
    return replace(store, lists=(*store.lists[:index], changed, *store.lists[index + 1 :]))


def _is_to_place(task: Task, entry: BaseTask | None) -> bool:
    """Whether the task was added here, or holds another parent or position than its entry."""
    return entry is None or (task.parent, task.position) != (entry.parent, entry.position)


def _positions_after_sent(
    tasks: Sequence[Task], local_id: str, sent: Task, base: Sequence[BaseTask]
) -> dict[str, str]:
    """The new position of each task added or moved here that stands right after the task
    `local_id` among its siblings and would sort before the position Google answered, by the id of
    the task; none where no position fits.

    `sent` is the task Google answered for the task `local_id`, an insert or a move. The position
    Google gave it is on another scale than the positions made or exchanged here, so a task put
    below it can sort before it as text. Each of those, the run of tasks that follows it among the
    siblings under its parent, each with no entry in `base` or with another parent or position than
    its entry, and at or before the position of `sent`, takes a position made by `position_between`
    after the one before it in the run, the first after that of `sent`, and before the position of
    the first sibling that follows the run, None for no bound when the run ends the siblings. The
    run stops at a sibling that holds the parent and position of its entry, or that sorts after
    `sent` already. No position is given for an answer under another parent than the task had or
    for a position of `sent` that sorts at or after that bound.
    """
    local = next(task for task in tasks if task.id == local_id)
    if sent.parent != local.parent:
        return {}
    after = sorted(
        (
            task
            for task in tasks
            if task.parent == local.parent
            and task.id != local_id
            and (task.position, task.id) > (local.position, local.id)
        ),
        key=lambda task: (task.position, task.id),
    )
    entries = {entry.id: entry for entry in base}
    run = list(
        takewhile(
            lambda task: (
                task.position <= sent.position and _is_to_place(task, entries.get(task.id))
            ),
            after,
        )
    )
    bound = after[len(run)].position if len(run) < len(after) else None
    placed: dict[str, str] = {}
    lower = sent.position
    for task in run:
        position = position_between(lower, bound)
        if position is None:
            return {}
        placed[task.id] = lower = position
    return placed


def _positions_before_sent(
    tasks: Sequence[Task], local_id: str, sent: Task, base: Sequence[BaseTask]
) -> dict[str, str]:
    """The new position of each task added or moved here that stands right above the task
    `local_id` among its siblings and would sort at or after the position Google answered, by the
    id of the task; none where no position fits.

    A push sends a task before one that stands above it where the two wait for each other. Each of
    those, the run of tasks to place just above it, takes a position made by `position_between`
    after the one above it in the run, the first after the sibling above the run, None for no bound
    when the run starts the siblings, and before that of `sent`. No position is given for an answer
    under another parent than the task had.
    """
    local = next(task for task in tasks if task.id == local_id)
    if sent.parent != local.parent:
        return {}
    before = sorted(
        (
            task
            for task in tasks
            if task.parent == local.parent
            and task.id != local_id
            and (task.position, task.id) < (local.position, local.id)
        ),
        key=lambda task: (task.position, task.id),
        reverse=True,
    )
    entries = {entry.id: entry for entry in base}
    run = list(
        takewhile(
            lambda task: (
                task.position >= sent.position and _is_to_place(task, entries.get(task.id))
            ),
            before,
        )
    )
    lower = before[len(run)].position if len(run) < len(before) else None
    placed: dict[str, str] = {}
    for task in reversed(run):
        position = position_between(lower, sent.position)
        if position is None:
            return {}
        placed[task.id] = lower = position
    return placed


def _positions_around_sent(
    tasks: Sequence[Task], local_id: str, sent: Task, base: Sequence[BaseTask]
) -> dict[str, str]:
    """The new positions that keep the tasks still to send above and below the task `local_id`
    on their side of the position Google answered for it."""
    return {
        **_positions_before_sent(tasks, local_id, sent, base),
        **_positions_after_sent(tasks, local_id, sent, base),
    }


def with_inserted_task(store: Store, list_id: str, local_id: str, made: Task) -> Store:
    """The store with the task Google made for a task added here in the place of that task.

    In the task list of that id the task of the id `local_id`, made on this machine and with no
    entry in the base, becomes `made`, as Google answered the insert, its id, its position and its
    times included, and takes its place in the tuple; its entry, the entry of `made`, ends the
    base; every task that named `local_id` as its parent names the id of `made`, so a subtask added
    under it is then sent under the parent Google made. The tasks added or moved here that follow
    it among its siblings, one after the other, and would sort before it take positions after that
    of `made` and before that of the next sibling (`_positions_after_sent`), and those still to
    send above it that would sort after it take positions before that of `made`
    (`_positions_before_sent`), so a push that stops here is drawn and run again in the order the
    tasks were put. Every other task, entry and task list stays as it was. A task list that is not
    there or holds no base, a task it does not hold, a task with an entry, and an answer whose id
    is that of another task of the list give the store as it is, the very same object.
    """
    index = next((i for i, s in enumerate(store.lists) if s.task_list.id == list_id), None)
    if index is None:
        return store
    stored = store.lists[index]
    ids = {task.id for task in stored.tasks}
    if stored.base is None or local_id not in ids or local_id in {e.id for e in stored.base}:
        return store
    if made.id != local_id and made.id in ids:
        return store
    placed = _positions_around_sent(stored.tasks, local_id, made, stored.base)
    tasks = tuple(
        made
        if task.id == local_id
        else replace(task, parent=made.id)
        if task.parent == local_id
        else replace(task, position=placed[task.id])
        if task.id in placed
        else task
        for task in stored.tasks
    )
    changed = replace(stored, tasks=tasks, base=(*stored.base, *based_tasks((made,))))
    return replace(store, lists=(*store.lists[:index], changed, *store.lists[index + 1 :]))


def with_moved_task(store: Store, list_id: str, moved: Task) -> Store:
    """The store with the parent and the position Google answered to the move of a task taken.

    In the task list of that id the task of the id of `moved` takes its parent, its position and
    its updated time, and its entry in the base takes its parent and its position, so the store
    holds no change of that task in them; its title, its notes, its due date and its status, which
    a patch not yet sent may hold, stay as they are in the task and in its entry. The tasks added
    or moved here that follow it among its siblings, one after the other, and would sort before it
    take positions after that of `moved` and before that of the next sibling
    (`_positions_after_sent`), and those still to send above it that would sort after it take
    positions before that of `moved` (`_positions_before_sent`), so a push that stops here is
    drawn and run again in the order the tasks were put. Every other task, entry and task list
    stays as it was. A task list that is not there or holds no base, a task the list does not hold
    and a task with no entry give the store as it is, the very same object.
    """
    index = next((i for i, s in enumerate(store.lists) if s.task_list.id == list_id), None)
    if index is None:
        return store
    stored = store.lists[index]
    if stored.base is None:
        return store
    if moved.id not in {entry.id for entry in stored.base}:
        return store
    if moved.id not in {task.id for task in stored.tasks}:
        return store
    placed = _positions_around_sent(stored.tasks, moved.id, moved, stored.base)
    changed = replace(
        stored,
        tasks=tuple(
            replace(task, parent=moved.parent, position=moved.position, updated=moved.updated)
            if task.id == moved.id
            else replace(task, position=placed[task.id])
            if task.id in placed
            else task
            for task in stored.tasks
        ),
        base=tuple(
            replace(entry, parent=moved.parent, position=moved.position)
            if entry.id == moved.id
            else entry
            for entry in stored.base
        ),
    )
    return replace(store, lists=(*store.lists[:index], changed, *store.lists[index + 1 :]))


def _at_its_entry(task: Task, entry: BaseTask | None) -> Task:
    """The task at the position of its entry, when it has one and the same parent."""
    if entry is None or task.parent != entry.parent:
        return task
    return replace(task, position=entry.position)


def _with_kept_positions(stored: StoredList) -> StoredList:
    """The task list with each task at the position its entry holds, as `with_kept_positions`."""
    if stored.base is None:
        return stored
    entries = {entry.id: entry for entry in stored.base}
    return replace(
        stored, tasks=tuple(_at_its_entry(task, entries.get(task.id)) for task in stored.tasks)
    )


def with_kept_positions(store: Store) -> Store:
    """The store with each task that keeps its place at Google at the position its entry holds.

    A task under the parent its entry holds, whose position differs from its entry, was kept in
    place by a push: it only exchanged its position here with a task that was moved, and Google
    still holds it where its entry says, so the position of the entry is the one it takes. A task
    with no entry, a task under another parent than its entry and a task list with no base stay as
    they were, and so does the store, the very same object, when no task is such.
    """
    lists = tuple(_with_kept_positions(stored) for stored in store.lists)
    return store if lists == store.lists else replace(store, lists=lists)


def with_deleted_task(store: Store, list_id: str, task_id: str) -> Store:
    """The store with the entry of a task deleted at Google gone from the base of its task list.

    The task is not in the task list, since it was deleted here; with its entry gone the store
    holds no change of it. Every task, every other entry and every other task list stays as it
    was. A task list that is not there or holds no base, an id the base holds no entry of, and a
    task the task list still holds give the store as it is, the very same object.
    """
    index = next((i for i, s in enumerate(store.lists) if s.task_list.id == list_id), None)
    if index is None:
        return store
    stored = store.lists[index]
    if stored.base is None or task_id not in {entry.id for entry in stored.base}:
        return store
    if task_id in {task.id for task in stored.tasks}:
        return store
    changed = replace(stored, base=tuple(entry for entry in stored.base if entry.id != task_id))
    return replace(store, lists=(*store.lists[:index], changed, *store.lists[index + 1 :]))


def with_inserted_list(store: Store, local_id: str, made: TaskList) -> Store:
    """The store with the task list Google made for a task list made here in the place of it.

    The task list of the id `local_id`, made on this machine, becomes `made`, as Google answered
    the insert, its id, its title and its updated time included, and keeps its place in the order
    of the store and its tasks; its base stays empty and its base title is the title of `made`, so
    it is no longer made here and each of its tasks, which have no entry, is a task added to it.
    Every other task list and the task lists removed stay as they were. A task list that is not
    there or was not made here, and an answer whose id is that of another task list, held or
    removed, give the store as it is, the very same object.
    """
    index = next((i for i, s in enumerate(store.lists) if s.task_list.id == local_id), None)
    if index is None or not list_is_made_here(store.lists[index]):
        return store
    others = {s.task_list.id for s in store.lists} | {gone.id for gone in store.removed}
    if made.id != local_id and made.id in others:
        return store
    changed = replace(store.lists[index], task_list=made, base_title=made.title)
    return replace(store, lists=(*store.lists[:index], changed, *store.lists[index + 1 :]))


def with_sent_list(store: Store, sent: TaskList) -> Store:
    """The store with the task list Google answered to the patch of its title in its place.

    The task list of the id of `sent` takes its title and its updated time, and its base title
    becomes that title, so the store holds no change of the title even where Google keeps another
    text than the one sent. Its tasks, its base and every other task list stay as they were. A task
    list that is not there and one that holds no base title, as one made here, give the store as
    it is, the very same object.
    """
    index = next((i for i, s in enumerate(store.lists) if s.task_list.id == sent.id), None)
    if index is None or store.lists[index].base_title is None:
        return store
    changed = replace(store.lists[index], task_list=sent, base_title=sent.title)
    return replace(store, lists=(*store.lists[:index], changed, *store.lists[index + 1 :]))


def with_deleted_list(store: Store, list_id: str) -> Store:
    """The store with a task list removed here, and deleted at Google, no longer kept as removed.

    With it gone from the task lists removed the store holds no change of it nor of its tasks.
    The task lists held and every other one removed stay as they were. An id no task list removed
    holds gives the store as it is, the very same object.
    """
    if not any(gone.id == list_id for gone in store.removed):
        return store
    return replace(store, removed=tuple(gone for gone in store.removed if gone.id != list_id))


def store_to_text(store: Store) -> str:
    """The indented JSON of the store, format 1, ending in a newline; one store, one text.

    A task list that holds a base writes it as the key base after its tasks, and a base title as
    the key base_title after it, null for one made on this machine; one with none writes no such
    key. The task lists removed here are the key removed, written only when there are some, each
    with its id, its number of tasks, its title, the titles of its tasks and, where one is held,
    its base under the key base.
    """
    document: dict[str, object] = {
        "format": _FORMAT,
        "lists": [
            {
                **task_list_to_json(stored.task_list),
                "tasks": [task_to_json(t) for t in stored.tasks],
                **(
                    {}
                    if stored.base is None
                    else {"base": [base_task_to_json(entry) for entry in stored.base]}
                ),
                **(
                    {}
                    if stored.base is None and stored.base_title is None
                    else {"base_title": stored.base_title}
                ),
            }
            for stored in store.lists
        ],
        **(
            {}
            if not store.removed
            else {
                "removed": [
                    {
                        "id": gone.id,
                        "tasks": gone.task_count,
                        "title": gone.title,
                        "task_titles": list(gone.task_titles),
                        **(
                            {}
                            if gone.base is None
                            else {"base": [base_task_to_json(entry) for entry in gone.base]}
                        ),
                    }
                    for gone in store.removed
                ]
            }
        ),
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def _base_from_json(raw: dict[str, object], tasks: Sequence[Task]) -> tuple[BaseTask, ...] | None:
    """The base of a stored list's JSON, None when it has no base key.

    An entry with no title, no notes or no due date takes that of the task of its id in `tasks`.
    Raises StoreError for a base that is no list; an entry it refuses raises TaskError.
    """
    if "base" not in raw:
        return None
    base = raw["base"]
    if not isinstance(base, list):
        raise StoreError("a list of the store has a base that is no list")
    held = {task.id: task for task in tasks}
    return tuple(base_task_from_json(item, held) for item in base)


def _base_title_from_json(raw: dict[str, object], title: str) -> str | None:
    """The base title of a stored list's JSON.

    A list that has a base and no key base_title, as a store wrote it before the title was kept,
    takes its title as it stands, since none could be changed on this machine then; a list with
    neither has none, and so has one that holds the key as null, a task list made on this machine.
    Raises StoreError for a base title that is no text and no null.
    """
    if "base_title" in raw:
        base_title = raw["base_title"]
        if base_title is None:
            return None
        if not isinstance(base_title, str):
            raise StoreError("a list of the store has a base title that is no text")
        return base_title
    return title if "base" in raw else None


def _stored_list_from_json(raw: object) -> StoredList:
    """Build a stored list from its JSON; raises StoreError, TaskListError or TaskError."""
    if not isinstance(raw, dict):
        raise StoreError("a list of the store is no object")
    tasks = raw.get("tasks")
    if not isinstance(tasks, list):
        raise StoreError("a list of the store has no tasks")
    stored_tasks = tuple(task_from_json(item) for item in tasks)
    task_list = task_list_from_json(raw)
    return StoredList(
        task_list,
        stored_tasks,
        _base_from_json(raw, stored_tasks),
        _base_title_from_json(raw, task_list.title),
    )


def _removed_from_json(raw: object) -> tuple[RemovedList, ...]:
    """The task lists removed here of a store's JSON; none for no key removed.

    Raises StoreError for a key that is no list, an entry that is no object, has no id or holds
    a number of tasks that is no whole number from 0 up, a title that is no text, task titles
    that are no list of texts or a base that is no list; an entry of a base it refuses raises
    TaskError. An entry with no title and no task titles, as a store wrote it before they were
    kept, reads an empty title and none, and one with no base reads none.
    """
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise StoreError("the store holds removed task lists that are no list")
    removed: list[RemovedList] = []
    for item in raw:
        if not isinstance(item, dict):
            raise StoreError("a removed task list of the store is no object")
        identity, tasks = item.get("id"), item.get("tasks")
        if not isinstance(identity, str) or not identity:
            raise StoreError("a removed task list of the store has no id")
        if not isinstance(tasks, int) or isinstance(tasks, bool) or tasks < 0:
            raise StoreError("a removed task list of the store has tasks that are no count")
        title, titles = item.get("title", ""), item.get("task_titles", [])
        if not isinstance(title, str):
            raise StoreError("a removed task list of the store has a title that is no text")
        if not isinstance(titles, list) or not all(isinstance(each, str) for each in titles):
            raise StoreError("a removed task list of the store has task titles that are no texts")
        base = _base_from_json(item, ())
        removed.append(RemovedList(identity, tasks, title, tuple(titles), base))
    return tuple(removed)


def store_from_text(text: str) -> Store:
    """Read a store from its text.

    Raises StoreError on text that is no JSON, a format other than 1, no lists, a list with no
    tasks, or any list or task its smart constructor refuses, so a store is never half read.
    """
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as error:
        raise StoreError("the store is not JSON") from error
    if not isinstance(raw, dict) or raw.get("format") != _FORMAT:
        raise StoreError(f"the store is not of the format {_FORMAT}")
    lists = raw.get("lists")
    if not isinstance(lists, list):
        raise StoreError("the store holds no lists")
    try:
        return Store(
            tuple(_stored_list_from_json(item) for item in lists),
            _removed_from_json(raw.get("removed")),
        )
    except (TaskListError, TaskError) as error:
        raise StoreError(f"the store holds a list or a task that is refused: {error}") from error


# Writes the text of a store at a path, all or nothing; raises StoreError for text that is
# no store and OSError for a file it cannot write.
WriteStoreText = Callable[[Path, str], None]


# Saves the whole store; raises StoreError for a store that is no store and OSError for a file it
# cannot write.
SaveStore = Callable[[Store], None]


def load_store(path: Path, *, read_text: ReadText) -> Store:
    """Load the store at `path`: the empty store for a missing file.

    Raises StoreError with the cause NOT_A_STORE for a file that holds no store, FOLDER when a
    folder is at `path`, NOT_TEXT when the file holds bytes that are no UTF-8 text, NOT_READABLE
    when the read is denied, and CANNOT_OPEN for any other OSError of the read; the causes of a
    read carry `path`.
    """
    try:
        text = read_text(path)
    except FileNotFoundError:
        return Store()
    except IsADirectoryError as error:
        raise StoreError(f"a folder is at {path}", StoreFault.FOLDER, path) from error
    except PermissionError as error:
        raise StoreError(
            f"the file may not be read: {path}", StoreFault.NOT_READABLE, path
        ) from error
    except UnicodeDecodeError as error:
        raise StoreError(
            f"the file holds bytes that are no text: {error}", StoreFault.NOT_TEXT, path
        ) from error
    except OSError as error:
        raise StoreError(
            f"the file cannot be opened: {error}", StoreFault.CANNOT_OPEN, path
        ) from error
    return store_from_text(text)


def save_store(path: Path, store: Store, *, write_text: WriteStoreText) -> None:
    """Save the whole store at `path` as its text."""
    write_text(path, store_to_text(store))


def store_file_exists(path: Path) -> bool:
    """Whether anything is at `path`: a file, a folder or a broken link; it reads nothing.

    Only a path with nothing at it gives False. A path that cannot be looked at, as one under a
    folder that may not be searched or under a file, gives True, so that the load names the cause.
    """
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    except OSError:
        pass
    return True


def _stage(staged: Path, text: str) -> None:
    """Write the text at `staged`, created private, flushed and synced; read it back as a store."""
    staged.unlink(missing_ok=True)
    fd = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        os.fchmod(handle.fileno(), 0o600)
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    store_from_text(read_text_file(staged))


def _remove_staged(staged: Path) -> None:
    """Remove the staged file where one is; an error of the removal is not raised, so the error
    of the write that failed is the one its caller gets.
    """
    with suppress(OSError):
        staged.unlink(missing_ok=True)


def write_store_text(path: Path, text: str) -> None:
    """Write the text at `path` with the mode 0600, all or nothing.

    The text goes to a sibling file, is read back and validated as a store, and only then
    replaces `path` in one move. On any failure the staged file is removed where it can be, and
    the error of the failed write is raised again, StoreError for text that is no store and
    OSError otherwise; the file at `path` is then as it was.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = path.with_name(path.name + ".tmp")
    try:
        _stage(staged, text)
        staged.replace(path)
    except BaseException:
        _remove_staged(staged)
        raise
