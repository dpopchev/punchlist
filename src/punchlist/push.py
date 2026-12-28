"""The push of punchlist -- the changes made on this machine since the last pull, held against
what Google lists now, shown as `punch status` shows them, and sent to Google.

A push is refused, with nothing sent, while Google holds a change the last pull did not bring, as
git refuses a push that is no fast-forward. Its plan is a reading of the store against its base,
with no effect: it sends the title, the notes, the due date and the status of a task changed here,
one task at a time, and refuses before it sends anything a store that holds a change of a kind it
cannot send yet. After each task sent the store takes the task as Google answered it and is saved,
so a push that stops midway keeps what was sent as sent and a push run again sends the rest.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from urllib.parse import quote

from punchlist.client import ClientError, parse_client
from punchlist.console import Out
from punchlist.http_json import GetJson, HttpError, PostForm, SendJson, WriteMethod
from punchlist.overview import unread_store_line
from punchlist.pull import PageError, read_account
from punchlist.status import NO_CHANGE, change_line, status_lines
from punchlist.store import (
    Change,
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
    with_sent_task,
)
from punchlist.task import BaseTask, Mark, Task, TaskError, task_from_json, task_patch_json
from punchlist.task_list import TaskListError
from punchlist.text_file import ReadText
from punchlist.token import (
    REFUSAL_CAUSES,
    Now,
    RemoveToken,
    RenewalError,
    RenewalRefusedError,
    TokenError,
    WriteToken,
    token_from_text,
    valid_token,
)

NO_LOGIN = "No login is stored. Run punch login first."
NEVER_PULLED = (
    "Nothing pushed: no pull is recorded in this store to compare with. Run punch pull first."
)


class UnsentKind(StrEnum):
    """The kinds of a change made here that this version cannot send, each as the push names it."""

    TASK_ADDED = "a task added"
    TASK_DELETED = "a task deleted"
    TASK_MOVED = "a task moved"
    TASK_NESTED = "a task made a subtask or a top-level task again"
    LIST_ADDED = "a task list added"
    LIST_RENAMED = "a task list renamed"
    LIST_DELETED = "a task list deleted"


@dataclass(frozen=True)
class PatchTask:
    """The sending of the title, the notes, the due date or the status of one task changed here:
    the id and the title of its task list, the task as the store holds it and its base entry."""

    list_id: str
    list_title: str
    task: Task
    entry: BaseTask


# The operations a push sends, one request each; the patch of a task alone so far.
Operation = PatchTask


@dataclass(frozen=True)
class PushPlan:
    """What a push of the store sends, in order, and the kinds of change it cannot send yet,
    each once, in the order of `UnsentKind`."""

    operations: tuple[Operation, ...]
    unsent: tuple[UnsentKind, ...]


def _planned_tasks(
    stored: StoredList, base: tuple[BaseTask, ...]
) -> tuple[list[Operation], set[UnsentKind]]:
    """The patches of the tasks of a task list that holds a base, and the kinds it cannot send.

    A task with no entry is added; an entry with no task is deleted; a task under another parent
    than its entry is nested, one at another position moved, whatever else of it changed; one that
    differs from its entry in its title, its notes, its due date or its status alone is a patch.
    """
    entries = {entry.id: entry for entry in base}
    ids = {task.id for task in stored.tasks}
    operations: list[Operation] = []
    kinds: set[UnsentKind] = set()
    for task in stored.tasks:
        entry = entries.get(task.id)
        if entry is None:
            kinds.add(UnsentKind.TASK_ADDED)
        elif task.parent != entry.parent:
            kinds.add(UnsentKind.TASK_NESTED)
        elif task.position != entry.position:
            kinds.add(UnsentKind.TASK_MOVED)
        elif task_patch_json(task, entry):
            operations.append(PatchTask(stored.task_list.id, stored.task_list.title, task, entry))
    if any(entry.id not in ids for entry in base):
        kinds.add(UnsentKind.TASK_DELETED)
    return operations, kinds


def push_plan(store: Store) -> PushPlan:
    """The plan of a push of the store: a reading of its changes against its base, with no effect.

    The patches come in the order `punch status` lists the changes: by task list, in the order of
    the store, and in each in the order of the tuple. A task list with no base holds none; one
    made here is a kind not built yet, and so is one renamed and one removed here, with each kind
    of change of a task `_planned_tasks` cannot send. A store with no change gives no operation
    and no kind, and so does a store never pulled.
    """
    operations: list[Operation] = []
    kinds: set[UnsentKind] = {UnsentKind.LIST_DELETED} if store.removed else set()
    for stored in store.lists:
        if stored.base is None:
            continue
        if list_is_made_here(stored):
            kinds.add(UnsentKind.LIST_ADDED)
        if list_is_renamed(stored):
            kinds.add(UnsentKind.LIST_RENAMED)
        planned, unsent = _planned_tasks(stored, stored.base)
        operations.extend(planned)
        kinds |= unsent
    return PushPlan(tuple(operations), tuple(kind for kind in UnsentKind if kind in kinds))


def operation_line(operation: Operation) -> str:
    """The line `punch status` prints for the change the operation sends."""
    return change_line(Change(Mark.CHANGED, operation.task.title, operation.list_title))


def unsent_refusal(plan: PushPlan) -> str | None:
    """The one line that refuses a push whose plan holds a kind not built yet, None when none.

    It names each kind, the last after `and`.
    """
    if not plan.unsent:
        return None
    words = [kind.value for kind in plan.unsent]
    named = words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"
    return f"Nothing pushed: sending {named} is not built yet."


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


def task_url(api_url: str, list_id: str, task_id: str) -> str:
    """The address of one task of a task list."""
    return f"{api_url}/lists/{quote(list_id, safe='')}/tasks/{quote(task_id, safe='')}"


def _answered_task(operation: Operation, *, api_url: str, bearer: str, send: SendJson) -> Task:
    """Send the patch of the operation; return the task Google answered.

    Raises HttpError for a request that failed, and TaskError for an answer that holds no task
    or another task than the one sent.
    """
    answer = send(
        WriteMethod.PATCH,
        task_url(api_url, operation.list_id, operation.task.id),
        bearer,
        task_patch_json(operation.task, operation.entry),
    )
    answered = task_from_json(dict(answer))
    if answered.id != operation.task.id:
        raise TaskError("the answer is of another task")
    return answered


def _sent_plan(
    store: Store, *, api_url: str, bearer: str, send: SendJson, save: SaveStore, out: Out
) -> int:
    """Send the plan of the store one operation at a time: return 0 once all are sent, else 1.

    The first operation is sent, the task Google answers takes its place in the store and in its
    base (`with_sent_task`), the store is saved and the plan read again, until none is left; then
    the line `sent_line`. A request that fails and an answer that holds no task or another task
    stop the push with the line `stopped_line`, and a store that cannot be saved with the line
    `unsaved_line`.
    """
    plan = push_plan(store)
    sent = 0
    while plan.operations:
        operation = plan.operations[0]
        try:
            answered = _answered_task(operation, api_url=api_url, bearer=bearer, send=send)
        except HttpError as error:
            out(stopped_line(sent, plan.operations, str(error)))
            return 1
        except TaskError as error:
            cause = f"the answer of Google could not be read: {error}"
            out(stopped_line(sent, plan.operations, cause))
            return 1
        store = with_sent_task(store, operation.list_id, answered)
        try:
            save(store)
        except (OSError, StoreError) as error:
            out(unsaved_line(sent, plan.operations, str(error)))
            return 1
        sent += 1
        plan = push_plan(store)
    out(sent_line(sent))
    return 0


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
) -> int:
    """Push the changes of the store to Google: return the exit status, 0 when all are sent.

    It reads the login, the client file and the store, in that order, and stops at the first that
    is missing or cannot be read with its one line and the status 1. A store that holds no pull
    gives the line `NEVER_PULLED` and the status 1, and one with no change the line of
    `punch status` and the status 0; neither reaches an address. Else the token is renewed when
    it has expired, as the pull renews it, and the task lists and tasks of Google are read; a
    read that fails gives one line and the status 1, and so does a Google that holds a change
    not yet pulled, the line of `push_refusal`. Else it prints the lines of `punch status`; a dry
    run ends there with the status 0, sending and saving nothing. A push whose plan holds a kind
    of change not built yet ends with the line of `unsent_refusal` and the status 1, sending
    nothing; else each operation is sent with the access part of the token and the store saved
    after each (`_sent_plan`). Nothing of the token, the client secret or a task but the lines of
    the changes and the causes is given to `out`.
    """
    try:
        stored = token_from_text(read_text(token_path))
    except FileNotFoundError, TokenError:
        out(NO_LOGIN)
        return 1
    try:
        client = parse_client(read_text(client_path))
    except FileNotFoundError, ClientError:
        out(
            f"The client file is missing or unusable: {client_path}. "
            "Run punch login to see how to make one."
        )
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
    try:
        token = valid_token(
            client,
            stored,
            token_path=token_path,
            post_form=post_form,
            write_token=write_token,
            remove_token=remove_token,
            now=now,
        )
    except RenewalRefusedError:
        out("The login is needed again: Google refused to renew it. Run punch login.")
        for cause in REFUSAL_CAUSES:
            out(cause)
        return 1
    except RenewalError as error:
        out(f"The renewal of the login failed: {error}")
        return 1
    try:
        read = read_account(api_url=api_url, access_token=token.access_token, get_json=get_json)
    except HttpError as error:
        out(f"Nothing pushed: the task lists and tasks of Google could not be read: {error}.")
        return 1
    except (TaskListError, TaskError, PageError) as error:
        out(f"Nothing pushed: the answer of Google could not be read: {error}.")
        return 1
    refusal = push_refusal(store, read)
    if refusal is not None:
        out(refusal)
        return 1
    for line in status_lines(store):
        out(line)
    if dry_run:
        return 0
    unsent = unsent_refusal(push_plan(store))
    if unsent is not None:
        out(unsent)
        return 1
    return _sent_plan(
        store, api_url=api_url, bearer=token.access_token, send=send_json, save=save, out=out
    )
