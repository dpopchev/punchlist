"""The push of punchlist -- the changes made on this machine since the last pull, held against
what Google lists now, shown as `punch status` shows them, and sent to Google.

A push is refused, with nothing sent, while Google holds a change the last pull did not bring, as
git refuses a push that is no fast-forward. Its plan is a reading of the store against its base,
with no effect: task list by task list, it makes at Google each task list made here or sends the
title of each task list renamed here, then makes each task added here, moves each task moved here
or made a subtask or a top-level task again, a subtask leaving its task before the move that makes
that task a subtask, sends the title, the notes, the due date and the
status of each task changed here, and deletes each task deleted here, save that a subtask deleted
here is deleted right before the move that makes its task a subtask, so that the task holds no
subtask when it is made one; last it deletes each task list deleted here, one request at a time.
It refuses before it sends anything a move Google refuses and the deletion of the default task
list of Google. After each request the store takes what Google answered and is saved, so a push
that stops midway keeps what was sent as sent and a push run again sends the rest.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import assert_never
from urllib.parse import quote, urlencode

from punchlist.console import Out
from punchlist.http_json import GetJson, HttpError, PostForm, SendJson, WriteMethod
from punchlist.overview import unread_store_line
from punchlist.pull import PageError, read_account, unkept_line
from punchlist.reading import KeepReading, reading_not_kept
from punchlist.status import NO_CHANGE, change_line, status_lines
from punchlist.store import (
    Change,
    RemovedList,
    SaveStore,
    Store,
    StoredList,
    StoreError,
    list_is_made_here,
    list_is_renamed,
    load_store,
    local_changes,
    never_pulled,
    unpulled_change_count,
    with_deleted_list,
    with_deleted_task,
    with_inserted_list,
    with_inserted_task,
    with_kept_positions,
    with_moved_task,
    with_sent_list,
    with_sent_task,
)
from punchlist.task import (
    BaseTask,
    Mark,
    Task,
    TaskError,
    TaskStatus,
    task_from_json,
    task_insert_json,
    task_patch_json,
)
from punchlist.task_list import TaskList, TaskListError, task_list_from_json
from punchlist.text_file import ReadText
from punchlist.token import (
    Now,
    RemoveToken,
    WriteToken,
    read_stored_login,
    renewed_token,
)

NEVER_PULLED = (
    "Nothing pushed: no pull is recorded in this store to compare with. Run punch pull first."
)


@dataclass(frozen=True)
class InsertList:
    """The making at Google of one task list made here: the task list as the store holds it, with
    the id made on this machine, which the tasks added to it are planned under until
    `with_given_list_id` gives them the id Google made."""

    task_list: TaskList


@dataclass(frozen=True)
class PatchList:
    """The sending of the title of one task list renamed here: its id, its title here and the
    title the last pull brought."""

    list_id: str
    list_title: str
    base_title: str


@dataclass(frozen=True)
class DeleteList:
    """The deletion at Google of one task list removed here, as the store remembers it."""

    removed: RemovedList


@dataclass(frozen=True)
class PatchTask:
    """The sending of the title, the notes, the due date or the status of one task changed here:
    the id and the title of its task list, the task as the store holds it and its base entry."""

    list_id: str
    list_title: str
    task: Task
    entry: BaseTask


@dataclass(frozen=True)
class InsertTask:
    """The making at Google of one task added here: the id and the title of its task list, the
    task as the store holds it, with the id made on this machine and the parent it names, and the
    id of the sibling just before it under that parent, None for the first place.

    The parent and the previous sibling are the ids the store holds, a task added here under a
    task added here naming the id made on this machine, until `with_given_id` gives each the id
    Google made for it.
    """

    list_id: str
    list_title: str
    task: Task
    previous: str | None


@dataclass(frozen=True)
class MoveTask:
    """The move at Google of one task moved here or made a subtask or a top-level task again: the
    id and the title of its task list, the task as the store holds it with the parent it has
    here, its base entry, and the id of the sibling just before it under that parent, None for the
    first place.

    The parent and the previous sibling are the ids the store holds, as for an insert, so a task
    made a subtask of a task added here names the id made on this machine until `with_given_id`
    gives it the id Google made.
    """

    list_id: str
    list_title: str
    task: Task
    entry: BaseTask
    previous: str | None


@dataclass(frozen=True)
class DeleteTask:
    """The deletion at Google of one task deleted here: the id and the title of its task list and
    the entry the base holds of it."""

    list_id: str
    list_title: str
    entry: BaseTask


# The operations a push sends, one request each.
Operation = InsertList | PatchList | DeleteList | PatchTask | InsertTask | MoveTask | DeleteTask


@dataclass(frozen=True)
class PushPlan:
    """What a push of the store sends, in order, and the moves Google refuses, each as the change
    `punch status` lists: a task both completed and hidden by Google that was moved or made a
    subtask here."""

    operations: tuple[Operation, ...]
    refused: tuple[Change, ...] = ()


def _depth(task: Task, tasks: dict[str, Task]) -> int:
    """How many tasks stand above the task by the parent each names, among those given."""
    depth = 0
    while task.parent in tasks and depth < len(tasks):
        task = tasks[task.parent]
        depth += 1
    return depth


def _previous_sibling(task: Task, tasks: Sequence[Task]) -> str | None:
    """The id of the shown sibling of the task, under its parent, whose position sorts just
    before its own, None when there is none: where Google places a task made after it.

    A hidden task is passed: it is drawn nowhere, so the place that follows the one before it is
    the place the view shows.
    """
    before = [
        each
        for each in tasks
        if each.parent == task.parent
        and each.id != task.id
        and not each.hidden
        and (each.position, each.id) < (task.position, task.id)
    ]
    return max(before, key=lambda each: (each.position, each.id)).id if before else None


def _kept_in_place(order: Sequence[tuple[int, bool]]) -> set[int]:
    """The indexes of the tasks that stay where Google holds them, so the fewest are moved.

    `order` holds the siblings of one parent that were not moved to it, in the order they have
    here, each as its rank in the order of the base and whether its position is unchanged. The
    kept ones are the longest run whose ranks rise, which stay in the order they have at Google
    while every other sibling is moved; of runs as long, the one that keeps the most tasks whose
    position is unchanged, so the moved ones are those the user moved, and of those the one that
    keeps the earlier siblings, so of two tasks that exchanged places the one now below is moved.
    """
    weight = len(order) + 1
    best: list[tuple[int, int]] = [(0, -1)] * (len(order) + 1)  # a Fenwick tree over the ranks
    scores: list[int] = []
    came_from: list[int] = []
    for index, (rank, unchanged) in enumerate(order):
        below = (0, -1)
        at = rank
        while at > 0:
            below = max(below, best[at], key=lambda each: (each[0], -each[1]))
            at -= at & -at
        scores.append(below[0] + weight + int(unchanged))
        came_from.append(below[1])
        at = rank + 1
        while at <= len(order):
            best[at] = max(best[at], (scores[index], index), key=lambda each: (each[0], -each[1]))
            at += at & -at
    if not order:
        return set()
    last = max(range(len(order)), key=lambda index: (scores[index], -index))
    kept: set[int] = set()
    while last != -1:
        kept.add(last)
        last = came_from[last]
    return kept


def _moved(stored: StoredList, entries: dict[str, BaseTask]) -> tuple[set[str], list[Change]]:
    """The ids of the tasks that go to Google as a move, and the moves Google refuses.

    A task under another parent than its entry is moved; of the tasks that stay under a parent,
    those not kept in place by `_kept_in_place` are, so a move of one task here is one request and
    a task exchanged with another is one too. A task both completed and hidden whose parent or
    position changed is refused, whatever else is planned, as the change `punch status` lists.
    """
    moved: set[str] = set()
    refused: list[Change] = []
    staying: dict[str | None, list[Task]] = {}
    for task in stored.tasks:
        entry = entries.get(task.id)
        if entry is None:
            continue
        forced = task.parent != entry.parent or (task.hidden and task.position != entry.position)
        if forced and task.hidden and task.status is TaskStatus.COMPLETED:
            refused.append(Change(Mark.CHANGED, task.title, stored.task_list.title))
        elif forced:
            moved.add(task.id)
        elif not task.hidden:
            staying.setdefault(task.parent, []).append(task)
    for siblings in staying.values():
        by_base = sorted(siblings, key=lambda task: (entries[task.id].position, task.id))
        ranks = {task.id: rank for rank, task in enumerate(by_base)}
        here = sorted(siblings, key=lambda task: (task.position, task.id))
        kept = _kept_in_place(
            [(ranks[task.id], task.position == entries[task.id].position) for task in here]
        )
        moved |= {task.id for index, task in enumerate(here) if index not in kept}
    return moved, refused


def _placements(
    stored: StoredList, entries: dict[str, BaseTask]
) -> tuple[list[Operation], list[Change]]:
    """The insert of each task of the task list with no entry and the move of each task `_moved`
    gives, in the order they must be sent, and the moves Google refuses.

    A task goes after the task it names as its parent, so the tasks come by how many tasks stand
    above them, and in each level by position, save where `_in_sending_order` puts a move off.
    """
    held = {task.id: task for task in stored.tasks}
    moved, refused = _moved(stored, entries)
    placed = [task for task in stored.tasks if task.id not in entries or task.id in moved]
    placed.sort(key=lambda task: (_depth(task, held), task.position, task.id))
    list_id, list_title = stored.task_list.id, stored.task_list.title
    return [
        InsertTask(list_id, list_title, task, previous)
        if task.id not in entries
        else MoveTask(list_id, list_title, task, entries[task.id], previous)
        for task, previous in _in_sending_order(placed, stored.tasks, entries)
    ], refused


def _in_sending_order(
    placed: Sequence[Task], tasks: Sequence[Task], entries: Mapping[str, BaseTask]
) -> list[tuple[Task, str | None]]:
    """The tasks to insert or move in the order to send them, each with the id of the sibling it
    is sent after; `placed` holds them by level and position, `tasks` the whole task list.

    A move that makes a task a subtask waits for the moves of the subtasks Google holds under it,
    and each task waits for the sibling it follows here, so it comes as `placed` gives it wherever
    that order is one Google takes. Two tasks can wait for each other, as a task and its subtask
    made subtasks of one task, the task above: then the first that holds no subtask to wait for is
    sent after the nearest sibling above it that Google holds there by then, or first, and the
    siblings between come in before it when they are sent.
    """
    waiting = {task.id: task for task in placed}
    followed = {task.id: _previous_sibling(task, tasks) for task in placed}
    left: dict[str, list[str]] = {}
    for task in placed:
        entry = entries.get(task.id)
        if entry is not None and entry.parent is not None and entry.parent != task.parent:
            left.setdefault(entry.parent, []).append(task.id)
    ordered: list[tuple[Task, str | None]] = []
    while waiting:
        # Google keeps one level, so a subtask that leaves holds none and one task is always free.
        free = [
            task
            for task in waiting.values()
            if task.parent is None or not any(each in waiting for each in left.get(task.id, ()))
        ]
        task = next((each for each in free if followed[each.id] not in waiting), free[0])
        there = [each for each in tasks if each.id not in waiting]
        ordered.append((task, _previous_sibling(task, there)))
        del waiting[task.id]
    return ordered


def _subtasks_first(entry: BaseTask, below: dict[str | None, list[BaseTask]]) -> list[BaseTask]:
    """The entries below the entry, each after its own, then the entry itself."""
    return [each for child in below.get(entry.id, []) for each in _subtasks_first(child, below)] + [
        entry
    ]


def _deletes(stored: StoredList, base: tuple[BaseTask, ...]) -> list[Operation]:
    """The deletion of each entry of the base that has no task, in the order of the base, with
    the subtasks of a task right before it: Google deletes a task with its subtasks or not, which
    the reference does not tell, and a task is deleted whichever it does."""
    ids = {task.id for task in stored.tasks}
    gone = [entry for entry in base if entry.id not in ids]
    below: dict[str | None, list[BaseTask]] = {}
    for entry in gone:
        below.setdefault(entry.parent, []).append(entry)
    gone_ids = {entry.id for entry in gone}
    ordered = [
        each
        for entry in gone
        if entry.parent not in gone_ids
        for each in _subtasks_first(entry, below)
    ]
    return [DeleteTask(stored.task_list.id, stored.task_list.title, entry) for entry in ordered]


def _deleted_before_nesting(
    placed: Sequence[Operation], deletes: Sequence[Operation]
) -> list[Operation]:
    """The inserts and moves, with each delete of an entry under a task that one of them makes a
    subtask put right before that move, in the order of `deletes`.

    The task then holds no subtask when it is made one. A delete under a task that stays at the top
    level is not among them.
    """
    ordered: list[Operation] = []
    for operation in placed:
        if isinstance(operation, MoveTask) and operation.task.parent is not None:
            ordered.extend(
                each
                for each in deletes
                if isinstance(each, DeleteTask) and each.entry.parent == operation.task.id
            )
        ordered.append(operation)
    return ordered


def _planned_tasks(
    stored: StoredList, base: tuple[BaseTask, ...]
) -> tuple[list[Operation], list[Change]]:
    """The operations for the tasks of a task list that holds a base, and the moves Google refuses.

    A task with no entry is made and a task moved is moved (`_placements`); an entry with no task
    is deleted (`_deletes`); a task that differs from its entry in its title, its notes, its due
    date or its status is a patch, also when it is moved, its move sent first so the answer to the
    patch holds the parent and the position it has here. They come as `punch status` lists the
    changes of the task list, the moves among the inserts: the inserts and the moves, the patches
    in the order of the tuple, the deletes. The one exception is a subtask deleted here whose task
    is made a subtask here: its delete comes right before that move (`_deleted_before_nesting`).
    """
    entries = {entry.id: entry for entry in base}
    placed, refused = _placements(stored, entries)
    patches: list[Operation] = [
        PatchTask(stored.task_list.id, stored.task_list.title, task, entries[task.id])
        for task in stored.tasks
        if task.id in entries and task_patch_json(task, entries[task.id])
    ]
    deletes = _deletes(stored, base)
    ordered = _deleted_before_nesting(placed, deletes)
    return [*ordered, *patches, *(each for each in deletes if each not in ordered)], refused


def _own_operation(stored: StoredList) -> list[Operation]:
    """The operation of the task list itself: its insert when it was made here, the patch of its
    title when it was renamed here, else none."""
    if list_is_made_here(stored):
        return [InsertList(stored.task_list)]
    if list_is_renamed(stored) and stored.base_title is not None:
        return [PatchList(stored.task_list.id, stored.task_list.title, stored.base_title)]
    return []


def push_plan(store: Store) -> PushPlan:
    """The plan of a push of the store: a reading of its changes against its base, with no effect.

    The operations come task list by task list, in the order of the store, each with the operation
    of the task list itself first (`_own_operation`) and then those of its tasks as
    `_planned_tasks` gives them, the order of the added, changed and deleted lines of `punch
    status` save for the delete of a subtask whose task is made a subtask; a task list made here
    holds an empty base, so each of its tasks is an insert after the insert of the task list. The
    task lists removed here come last, one delete each in the order they were removed, so a push
    stopped midway has deleted no task list while anything else is left to send. A task list with
    no base holds none, and one made here and then removed left nothing to send. A store with no
    change gives no operation and no refused move, and so does a store never pulled.
    """
    operations: list[Operation] = []
    refused: list[Change] = []
    for stored in store.lists:
        if stored.base is None:
            continue
        operations.extend(_own_operation(stored))
        planned, held = _planned_tasks(stored, stored.base)
        operations.extend(planned)
        refused.extend(held)
    operations.extend(DeleteList(gone) for gone in store.removed)
    return PushPlan(tuple(operations), tuple(refused))


def operation_line(operation: Operation) -> str:
    """The line `punch status` prints for the change the operation sends: + for a task or a task
    list made, ~ for one patched or moved and - for one deleted."""
    match operation:
        case InsertList():
            return change_line(Change(Mark.ADDED, operation.task_list.title, None))
        case PatchList():
            return change_line(Change(Mark.CHANGED, operation.list_title, None))
        case DeleteList():
            return change_line(Change(Mark.DELETED, operation.removed.title, None))
        case PatchTask() | MoveTask():
            return change_line(Change(Mark.CHANGED, operation.task.title, operation.list_title))
        case InsertTask():
            return change_line(Change(Mark.ADDED, operation.task.title, operation.list_title))
        case DeleteTask():
            return change_line(Change(Mark.DELETED, operation.entry.title, operation.list_title))
        case _:
            assert_never(operation)


def with_given_id(
    operations: Sequence[Operation], local_id: str, made_id: str
) -> tuple[Operation, ...]:
    """The operations with each id `local_id`, made on this machine, as the id `made_id` Google
    made for that task: the parent and the previous sibling of an insert and of a move.

    The operations after an insert are given it, so a task added or moved under a task added here,
    and one added or moved just after it, are sent naming the task Google made.
    """
    return tuple(
        replace(
            operation,
            task=replace(
                operation.task,
                parent=made_id if operation.task.parent == local_id else operation.task.parent,
            ),
            previous=made_id if operation.previous == local_id else operation.previous,
        )
        if isinstance(operation, InsertTask | MoveTask)
        else operation
        for operation in operations
    )


def with_given_list_id(
    operations: Sequence[Operation], local_id: str, made_id: str
) -> tuple[Operation, ...]:
    """The operations of the tasks of the task list `local_id`, made on this machine, as naming
    the id `made_id` Google made for it, so its tasks are made in the task list Google made.

    The operations of every other task list, and those of the task lists themselves, are as they
    were.
    """
    return tuple(
        replace(operation, list_id=made_id)
        if isinstance(operation, PatchTask | InsertTask | MoveTask | DeleteTask)
        and operation.list_id == local_id
        else operation
        for operation in operations
    )


def default_list_refusal(store: Store, default_id: str) -> str | None:
    """The one line that refuses a push that would delete the default task list of Google, the
    task list of the id `default_id`, None when no task list removed here is it.

    Google keeps the default task list of a user and its reference says it cannot be deleted, so
    the push sends nothing rather than a delete whose answer the reference does not give. The line
    names the task list as `punch status` lists it without its mark.
    """
    gone = next((each for each in store.removed if each.id == default_id), None)
    if gone is None:
        return None
    named = change_line(Change(Mark.DELETED, gone.title, None)).removeprefix(f"{Mark.DELETED} ")
    return f"Nothing pushed: the default task list of Google cannot be deleted: {named}."


def refused_line(plan: PushPlan) -> str | None:
    """The one line that refuses a push whose plan holds a move Google refuses, None when none.

    It names each task, as `punch status` lists it without its mark, the last after `and`.
    """
    if not plan.refused:
        return None
    names = [f"{change.title} ({change.task_list})" for change in plan.refused]
    named = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return (
        "Nothing pushed: a task both completed and hidden by Google cannot be moved or made a "
        f"subtask: {named}."
    )


def _changes(count: int) -> str:
    """The count with its word, `1 change` or `N changes`; the one home of that wording."""
    return "1 change" if count == 1 else f"{count} changes"


def push_refusal(store: Store, read: Store) -> str | None:
    """The one line that refuses the push, None when it may go on.

    The push is refused while Google, as `read` gives it, holds a change the last pull did not
    bring (`unpulled_change_count`); the line says how many and to pull first.
    """
    count = unpulled_change_count(store, read)
    if count == 0:
        return None
    return f"Nothing pushed: Google holds {_changes(count)} not yet pulled. Run punch pull first."


def sent_line(count: int) -> str:
    """The line a push prints once it has sent every change."""
    return f"Sent {_changes(count)} to Google."


def stopped_line(sent: int, left: Sequence[Operation], cause: str) -> str:
    """The one line of a push stopped before Google took an operation: how many changes were sent
    and how many were not, the line of the first not sent and the cause; `left` holds at least
    that one, and a push run again sends them."""
    return (
        f"Push stopped: {_changes(sent)} sent, {len(left)} not sent, the first of them "
        f"{operation_line(left[0])}: {cause}. Run punch push again to send the rest."
    )


def unsaved_line(sent: int, left: Sequence[Operation], cause: str) -> str:
    """The one line of a push stopped because the store could not be saved after Google took the
    first operation of `left`: how many changes were sent, that one included, how many were not,
    the line of the change Google took and the cause.

    The store then holds the base of before that change, which Google no longer holds, so the
    next push asks for a pull first; the line says so in place of the word to push again.
    """
    return (
        f"Push stopped: {_changes(sent + 1)} sent, {len(left) - 1} not sent; Google took "
        f"{operation_line(left[0])}, but the store could not be written: {cause}. "
        "The next push will ask for a pull first."
    )


def lists_url(api_url: str) -> str:
    """The address of the task lists of the user, which the POST that makes a task list goes to."""
    return f"{api_url}/users/@me/lists"


def list_url(api_url: str, list_id: str) -> str:
    """The address of one task list of the user, which its PATCH and its DELETE go to."""
    return f"{lists_url(api_url)}/{quote(list_id, safe='')}"


def default_list_url(api_url: str) -> str:
    """The address of the default task list of the user, which a GET reads: `@default` names it
    in a request, as the reference of Google says."""
    return f"{lists_url(api_url)}/@default"


def task_url(api_url: str, list_id: str, task_id: str) -> str:
    """The address of one task of a task list."""
    return f"{api_url}/lists/{quote(list_id, safe='')}/tasks/{quote(task_id, safe='')}"


def _placed_at(address: str, operation: InsertTask | MoveTask) -> str:
    """The address with the query that names the parent and the sibling the task follows, each
    only where there is one: a move with neither goes to the first place at the top level."""
    query = {
        key: value
        for key, value in (("parent", operation.task.parent), ("previous", operation.previous))
        if value is not None
    }
    return f"{address}?{urlencode(query)}" if query else address


def insert_url(api_url: str, operation: InsertTask) -> str:
    """The address the POST that makes the task goes to: the tasks of its task list, with the
    query that names its parent and the sibling it follows, each only where there is one."""
    return _placed_at(f"{api_url}/lists/{quote(operation.list_id, safe='')}/tasks", operation)


def move_url(api_url: str, operation: MoveTask) -> str:
    """The address the POST that moves the task goes to: its move method, with the query that
    names its new parent and the sibling it follows, each only where there is one."""
    return _placed_at(task_url(api_url, operation.list_id, operation.task.id) + "/move", operation)


# The statuses of a DELETE that say the task is gone, as the push meant it to be.
_GONE = (404, 410)


def _answered_task(answer: Mapping[str, object]) -> Task:
    """The task Google answered; raises TaskError for an answer that holds no task."""
    return task_from_json(dict(answer))


def _deleted(send: SendJson, url: str, bearer: str) -> None:
    """Send the DELETE of the address; a status that says it is gone already (404 or 410) is a
    deletion. Raises HttpError for any other failure."""
    try:
        send(WriteMethod.DELETE, url, bearer, {})
    except HttpError as error:
        if error.status not in _GONE:
            raise


def _sent_list_operation(
    store: Store,
    operation: InsertList | PatchList | DeleteList,
    *,
    api_url: str,
    bearer: str,
    send: SendJson,
) -> tuple[Store, str | None]:
    """Send the operation of a task list; return the store that holds its answer and, for an
    insert, the id Google made for the task list, None for any other.

    An insert sends the title alone and takes the task list Google made in the place of the one
    made here (`with_inserted_list`); a patch sends the title alone and takes the task list Google
    answers (`with_sent_list`); a delete forgets the task list removed (`with_deleted_list`), and
    a task list Google says is gone already (404 or 410) is a task list deleted. Raises HttpError
    for a request that failed, and TaskListError for an answer that holds no task list, as one
    with no id, another task list than the one patched, or the id of a task list the store holds.
    """
    match operation:
        case InsertList():
            answer = send(
                WriteMethod.POST, lists_url(api_url), bearer, {"title": operation.task_list.title}
            )
            made = task_list_from_json(dict(answer))
            inserted = with_inserted_list(store, operation.task_list.id, made)
            if inserted is store:
                raise TaskListError("the answer is of a task list the store holds already")
            return inserted, made.id
        case PatchList():
            answer = send(
                WriteMethod.PATCH,
                list_url(api_url, operation.list_id),
                bearer,
                {"title": operation.list_title},
            )
            answered = task_list_from_json(dict(answer))
            if answered.id != operation.list_id:
                raise TaskListError("the answer is of another task list")
            return with_sent_list(store, answered), None
        case DeleteList():
            _deleted(send, list_url(api_url, operation.removed.id), bearer)
            return with_deleted_list(store, operation.removed.id), None
        case _:
            assert_never(operation)


def _sent_operation(
    store: Store, operation: Operation, *, api_url: str, bearer: str, send: SendJson
) -> tuple[Store, str | None]:
    """Send the operation; return the store that holds its answer and, for an insert, the id
    Google made for the task or the task list, None for any other.

    The operation of a task list is sent by `_sent_list_operation`. A patch takes the task Google
    answers in its place, in the store and in its base (`with_sent_task`); an insert takes the
    task Google made in the place of the task made here, with its entry (`with_inserted_task`); a
    move takes the parent and the position Google answers, in the task and in its entry
    (`with_moved_task`); a delete takes the entry of the task away (`with_deleted_task`), and a
    task Google says is gone already (404 or 410) is a task deleted. Raises HttpError for a
    request that failed, TaskError for an answer that holds no task, another task than the one
    patched or moved, or the id of a task the task list holds already, and TaskListError as
    `_sent_list_operation` raises it.
    """
    match operation:
        case InsertList() | PatchList() | DeleteList():
            return _sent_list_operation(store, operation, api_url=api_url, bearer=bearer, send=send)
        case PatchTask():
            answered = _answered_task(
                send(
                    WriteMethod.PATCH,
                    task_url(api_url, operation.list_id, operation.task.id),
                    bearer,
                    task_patch_json(operation.task, operation.entry),
                )
            )
            if answered.id != operation.task.id:
                raise TaskError("the answer is of another task")
            return with_sent_task(store, operation.list_id, answered), None
        case InsertTask():
            made = _answered_task(
                send(
                    WriteMethod.POST,
                    insert_url(api_url, operation),
                    bearer,
                    task_insert_json(operation.task),
                )
            )
            inserted = with_inserted_task(store, operation.list_id, operation.task.id, made)
            if inserted is store:
                raise TaskError("the answer is of a task the task list holds already")
            return inserted, made.id
        case MoveTask():
            answered = _answered_task(
                send(WriteMethod.POST, move_url(api_url, operation), bearer, {})
            )
            if answered.id != operation.task.id:
                raise TaskError("the answer is of another task")
            moved = with_moved_task(store, operation.list_id, answered)
            if moved is store:
                raise TaskError("the answer is of a task the task list does not hold as moved")
            return moved, None
        case DeleteTask():
            _deleted(send, task_url(api_url, operation.list_id, operation.entry.id), bearer)
            return with_deleted_task(store, operation.list_id, operation.entry.id), None
        case _:
            assert_never(operation)


def _settled_without_sending(store: Store, *, save: SaveStore, out: Out) -> int:
    """End a push whose plan holds no operation: the positions of the tasks kept in place take
    those of their entries (`with_kept_positions`), as when a task was made a subtask and a
    top-level task again, which leaves the order Google holds and a position that differs, the
    store is saved, and the line `sent_line` with 0 is printed; return 0, or 1 with one line
    that names the cause for a store that cannot be saved.
    """
    try:
        save(with_kept_positions(store))
    except (OSError, StoreError) as error:
        out(f"Push stopped: nothing to send, but the store could not be written: {error}.")
        return 1
    out(sent_line(0))
    return 0


def _sent_plan(
    store: Store, *, api_url: str, bearer: str, send: SendJson, save: SaveStore, out: Out
) -> int:
    """Send the plan of the store one operation at a time: return 0 once all are sent, else 1.

    The plan is read once. Each operation is sent in order, what Google answered takes its place
    in the store (`_sent_operation`), the store is saved, and the id Google made for a task added
    is given to the operations after it (`with_given_id`), so a subtask added under it and a task
    added or moved just after it name the task Google made; the id Google made for a task list
    made here is given to them too (`with_given_list_id`), so its tasks are made in the task list
    Google made. With the last operation the tasks kept in place, which only exchanged their
    position here with a task moved, take the position Google holds them at
    (`with_kept_positions`), so the store then holds no change; then the line `sent_line`. A
    request that fails and an answer that holds no task or task list, or another one, stop the
    push with the line `stopped_line`, and a store that cannot be saved with the line
    `unsaved_line`.
    """
    left = push_plan(store).operations
    if not left:
        return _settled_without_sending(store, save=save, out=out)
    sent = 0
    while left:
        operation = left[0]
        try:
            store, made_id = _sent_operation(
                store, operation, api_url=api_url, bearer=bearer, send=send
            )
        except HttpError as error:
            out(stopped_line(sent, left, str(error)))
            return 1
        except (TaskError, TaskListError) as error:
            out(stopped_line(sent, left, f"the answer of Google could not be read: {error}"))
            return 1
        if len(left) == 1:
            store = with_kept_positions(store)
        try:
            save(store)
        except (OSError, StoreError) as error:
            out(unsaved_line(sent, left, str(error)))
            return 1
        sent += 1
        left = left[1:]
        if isinstance(operation, InsertTask) and made_id is not None:
            left = with_given_id(left, operation.task.id, made_id)
        if isinstance(operation, InsertList) and made_id is not None:
            left = with_given_list_id(left, operation.task_list.id, made_id)
    out(sent_line(sent))
    return 0


def _default_list_id(api_url: str, bearer: str, get_json: GetJson) -> str:
    """The id of the default task list of the user, read from Google; raises HttpError for a read
    that failed and TaskListError for an answer that holds no task list."""
    return task_list_from_json(dict(get_json(default_list_url(api_url), bearer))).id


def _read_failure_line(error: Exception) -> str:
    """The one line of a push that sent nothing because a read of Google failed: HttpError for a
    request that failed, any other for an answer that cannot be read."""
    if isinstance(error, HttpError):
        return f"Nothing pushed: the task lists and tasks of Google could not be read: {error}."
    return f"Nothing pushed: the answer of Google could not be read: {error}."


def run(
    *,
    client_path: Path,
    token_path: Path,
    store_path: Path,
    api_url: str,
    read_text: ReadText,
    post_form: PostForm,
    get_json: GetJson,
    send_json: SendJson,
    write_token: WriteToken,
    remove_token: RemoveToken,
    save: SaveStore,
    now: Now,
    out: Out,
    dry_run: bool = False,
    keep_reading: KeepReading = reading_not_kept,
) -> int:
    """Push the changes of the store to Google: return the exit status, 0 when all are sent.

    It reads the login, the client file and the store, in that order, and stops at the first that
    is missing or cannot be read with its one line and the status 1. A store that holds no pull
    gives the line `NEVER_PULLED` and the status 1, and one with no change the line of
    `punch status` and the status 0; neither reaches an address. Else the token is renewed when
    it has expired, as the pull renews it, and the task lists and tasks of Google are read; a
    read that fails gives one line and the status 1, and so does a Google that holds a change
    not yet pulled, the line of `push_refusal`. Else it prints the lines of `punch status`; a dry
    run ends there with the status 0, sending and saving nothing. A push whose plan holds a move
    Google refuses ends with the line of `refused_line` and the status 1, sending nothing; a store
    that holds a task list removed here then has the default task list of Google read, and one of
    them being it ends with the line of `default_list_refusal` and the status 1, sending nothing,
    a read that fails ending as the reading of Google does. Else what a pull that met a conflict
    kept of Google for the view is dropped with `keep_reading`, since Google holds again just what
    the last pull stored; where it cannot be removed the push ends with one line and the status 1,
    sending nothing. Then each operation is sent with the access part of the token and the store
    saved after each (`_sent_plan`). Nothing of the token, the client secret or a task but the
    lines of the changes and the causes is given to `out`.
    """
    login = read_stored_login(
        token_path=token_path, client_path=client_path, read_text=read_text, out=out
    )
    if login is None:
        return 1
    try:
        store = load_store(store_path, read_text=read_text)
    except StoreError as error:
        out(unread_store_line(error))
        return 1
    if never_pulled(store):
        out(NEVER_PULLED)
        return 1
    if not local_changes(store):
        out(NO_CHANGE)
        return 0
    token = renewed_token(
        login,
        token_path=token_path,
        post_form=post_form,
        write_token=write_token,
        remove_token=remove_token,
        now=now,
        out=out,
    )
    if token is None:
        return 1
    try:
        read = read_account(api_url=api_url, access_token=token.access_token, get_json=get_json)
    except (HttpError, TaskListError, TaskError, PageError) as error:
        out(_read_failure_line(error))
        return 1
    refusal = push_refusal(store, read)
    if refusal is not None:
        out(refusal)
        return 1
    for line in status_lines(store):
        out(line)
    if dry_run:
        return 0
    refused = refused_line(push_plan(store))
    if refused is not None:
        out(refused)
        return 1
    if store.removed:
        try:
            default_id = _default_list_id(api_url, token.access_token, get_json)
        except (HttpError, TaskListError) as error:
            out(_read_failure_line(error))
            return 1
        default = default_list_refusal(store, default_id)
        if default is not None:
            out(default)
            return 1
    try:
        keep_reading(None)
    except OSError as error:
        out(f"Nothing pushed. {unkept_line(None, str(error))}")
        return 1
    return _sent_plan(
        store, api_url=api_url, bearer=token.access_token, send=send_json, save=save, out=out
    )
