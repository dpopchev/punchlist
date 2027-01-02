"""The pull of punchlist -- the task lists and tasks of the account, read from Google to a store.

The order of the task lists is the user's: a pull keeps it and takes nothing of it from Google.
A pull keeps the changes made on this machine since the last pull and takes the changes of Google
for every task and task list not changed here; with nothing new at Google it stores nothing. A task
or a task list changed on both sides is shown with the version of this machine and that of Google
and keeps the pull from storing anything, unless a side is given, whose version is then kept for
each. A pull that stores nothing for a conflict has what Google lists kept beside the store, for
the view to show; every other one that read Google drops it. Asked to go on the pull replaces the
store, which then holds no change made here. A store that holds a change and no pull to merge it
against is refused before Google is read.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import NotRequired, TypedDict, Unpack, assert_never
from urllib.parse import quote, urlencode

from punchlist.conflict import conflict_lines
from punchlist.console import Out
from punchlist.demo import demo_store
from punchlist.http_json import GetJson, HttpError, PostForm
from punchlist.reading import KeepReading, load_reading, reading_not_kept, reading_path
from punchlist.side import Side, settled_store
from punchlist.store import (
    Store,
    StoredList,
    StoreError,
    WriteStoreText,
    list_is_made_here,
    load_store,
    local_change_count,
    merged_store,
    pulled_store,
    save_store,
    unpulled_change_count,
)
from punchlist.sync import Synced, unpulled_line
from punchlist.task import Task, TaskError, task_from_json
from punchlist.task_list import TaskList, TaskListError, task_list_from_json
from punchlist.text_file import ReadText
from punchlist.token import (
    NO_LOGIN,
    Now,
    RemoveToken,
    WriteToken,
    read_stored_login,
    renewed_token,
)

_LISTS_PAGE_SIZE = 1000  # the most Google gives a page of task lists
_TASKS_PAGE_SIZE = 100  # the most Google gives a page of tasks


class PageError(ValueError):
    """A page of the account answers an items key that is no list."""


def lists_url(api_url: str, page_token: str | None) -> str:
    """The address of one page of the task lists of the account."""
    query = {"maxResults": str(_LISTS_PAGE_SIZE)}
    if page_token is not None:
        query["pageToken"] = page_token
    return f"{api_url}/users/@me/lists?{urlencode(query)}"


def tasks_url(api_url: str, list_id: str, page_token: str | None) -> str:
    """The address of one page of the tasks of a task list, the completed and hidden included.

    showDeleted is not sent, so deleted tasks are not asked for.
    """
    query = {
        "maxResults": str(_TASKS_PAGE_SIZE),
        "showCompleted": "true",
        "showHidden": "true",
    }
    if page_token is not None:
        query["pageToken"] = page_token
    return f"{api_url}/lists/{quote(list_id, safe='')}/tasks?{urlencode(query)}"


def _items(
    first_url: Callable[[str | None], str], bearer: str, get_json: GetJson
) -> Iterator[object]:
    """Every item of every page, following nextPageToken; raises what get_json raises.

    An absent items key is an empty page; raises PageError when the items key is no list.
    """
    token: str | None = None
    while True:
        page = get_json(first_url(token), bearer)
        items = page.get("items", [])
        if not isinstance(items, list):
            raise PageError("the page has an items key that is no list")
        yield from items
        following = page.get("nextPageToken")
        if not isinstance(following, str) or not following:
            return
        token = following


def _tasks(api_url: str, list_id: str, bearer: str, get_json: GetJson) -> tuple[Task, ...]:
    """The tasks of a task list, in the order Google gives them."""
    return tuple(
        task_from_json(item)
        for item in _items(lambda token: tasks_url(api_url, list_id, token), bearer, get_json)
    )


def read_account(*, api_url: str, access_token: str, get_json: GetJson) -> Store:
    """Read every task list of the account and every task of each; write nothing.

    Raises HttpError when a request fails, PageError when a page is no list of items,
    TaskListError or TaskError when an item is refused, so the caller holds all or nothing.
    """
    task_lists: list[TaskList] = [
        task_list_from_json(item)
        for item in _items(lambda token: lists_url(api_url, token), access_token, get_json)
    ]
    return Store(
        tuple(
            StoredList(task_list, _tasks(api_url, task_list.id, access_token, get_json))
            for task_list in task_lists
        )
    )


def _held_store(store_path: Path, read_text: ReadText) -> Store:
    """The store held at the path, for the order of its task lists; empty when it cannot be read.

    A store that cannot be read holds no order to keep, and the pull is the way to write it again.
    """
    try:
        return load_store(store_path, read_text=read_text)
    except StoreError:
        return Store()


def _changes(count: int) -> str:
    """The count with its word, `1 change` or `N changes`."""
    return "1 change" if count == 1 else f"{count} changes"


def _counted(count: int, one: str, many: str) -> str:
    """The count with its word, `1 <one>` or `N <many>`."""
    return f"1 {one}" if count == 1 else f"{count} {many}"


def _holds_a_pull(store: Store) -> bool:
    """Whether the store holds a task list a pull wrote or one removed here, so there is a base to
    merge the changes of both sides against."""
    return bool(store.removed) or any(
        stored.base is not None and not list_is_made_here(stored) for stored in store.lists
    )


def _differing_tasks(was: tuple[Task, ...], now: tuple[Task, ...]) -> int:
    """How many tasks differ: one for each id on one side alone, and one for each id on both whose
    tasks are not the same."""
    before = {task.id: task for task in was}
    after = {task.id: task for task in now}
    return len(before.keys() ^ after.keys()) + sum(
        1 for key in before.keys() & after.keys() if before[key] != after[key]
    )


def _never_pulled_changes(held: Store) -> int:
    """How many changes a store that holds no pull has.

    One that holds a task list of the demo of a first run is counted against that demo: a task list
    added counts one and each of its tasks one more, a task list whose title differs counts one,
    each task that differs counts one, and a task list of the demo that is gone counts one and one
    for each of its tasks. Any other has no demo to compare with, so it counts what
    `local_change_count` counts.
    """
    demo = {stored.task_list.id: stored for stored in demo_store().lists}
    listed = {stored.task_list.id: stored for stored in held.lists}
    if demo.keys().isdisjoint(listed):
        return local_change_count(held)
    count = sum(1 + len(was.tasks) for key, was in demo.items() if key not in listed)
    for key, stored in listed.items():
        was = demo.get(key)
        if was is None:
            count += 1 + len(stored.tasks)
            continue
        renamed = int(was.task_list.title != stored.task_list.title)
        count += renamed + _differing_tasks(was.tasks, stored.tasks)
    return count


def pull_refusal(held: Store, *, force: bool) -> str | None:
    """The one line that refuses the pull before any request, None when it may go on.

    The pull is refused when the held store holds no pull to merge its changes against -- no task
    list a pull wrote and none removed -- it holds a change made on this machine, counted by
    `_never_pulled_changes`, and it is not asked to go on; the line says how many changes would be
    replaced and how to pull anyway. A store that holds a pull is merged (`pull_outcome`), and a
    store never pulled with no change is replaced, so neither is refused here.
    """
    if force or _holds_a_pull(held):
        return None
    count = _never_pulled_changes(held)
    if count == 0:
        return None
    return (
        f"Nothing pulled: {_changes(count)} made on this machine would be replaced, and the store "
        "holds no pull to merge against. Run punch pull --force to pull anyway."
    )


def stored_line(store: Store) -> str:
    """The line of a pull that stored the store: how many task lists and tasks it holds, and how
    many changes made on this machine it kept, where it kept some."""
    kept = local_change_count(store)
    keeping = f", keeping {_changes(kept)} made on this machine" if kept else ""
    lists = _counted(store.list_count, "task list", "task lists")
    tasks = _counted(store.task_count, "task", "tasks")
    return f"Stored {lists} and {tasks}{keeping}."


def unchanged_line(held: Store) -> str:
    """The line of a pull that found nothing new at Google and stored nothing, with how many
    changes made on this machine the store keeps."""
    count = local_change_count(held)
    verb = "is" if count == 1 else "are"
    return (
        f"Nothing new at Google since the last pull; {_changes(count)} made on this machine "
        f"{verb} kept."
    )


def conflict_line(count: int) -> str:
    """The line of a pull that stored nothing since `count` tasks or task lists were changed both
    here and at Google; it names the ways on, the view for one at a time and the two options."""
    things = "1 task or task list was" if count == 1 else f"{count} tasks or task lists were"
    return (
        f"Nothing pulled: {things} changed both on this machine and at Google since the last "
        "pull. Run punch and press c to choose for each, punch pull --mine to keep the version of "
        "this machine for all, or punch pull --theirs to take the version of Google for all."
    )


def side_line(side: Side, count: int) -> str:
    """The line of a pull that settled `count` conflicts with the version of the side."""
    things = "1 task or task list" if count == 1 else f"{count} tasks or task lists"
    match side:
        case Side.HERE:
            verb = "Kept"
        case Side.GOOGLE:
            verb = "Took"
        case _:
            assert_never(side)
    return f"{verb} the version of {side.value} for {things} changed on both sides."


def unkept_line(kept: Store | None, cause: str) -> str:
    """The line of a run that could not keep what Google lists for the view, `kept`, or for None
    could not remove what an earlier pull kept."""
    verb = "removed" if kept is None else "written"
    return f"The version of Google kept for the view could not be {verb}: {cause}."


@dataclass(frozen=True)
class PullOutcome:
    """What a pull does once Google is read: the store it saves, None for none, its last line, its
    exit status and the lines before that line, which show the conflicts and say which side was
    kept, none for a pull that met none."""

    store: Store | None
    line: str
    status: int
    shown: tuple[str, ...] = ()


def pull_outcome(held: Store, read: Store, *, force: bool, side: Side | None = None) -> PullOutcome:
    """What a pull of the held store does with what Google lists now, `read`; it does nothing.

    Asked to go on, or over a store that holds no change made on this machine, the store is
    replaced (`pulled_store`), as a store never pulled and the demo are. Else the two sides are
    merged (`merged_store`). With no conflict and no change at Google that the last pull did not
    bring, by the count the push refuses by (`unpulled_change_count`), nothing is stored and the
    line says so with the status 0; else the store saved is the merge, which keeps the changes
    made here and takes those of Google, and the line counts the changes it kept. A conflict is
    looked for even with nothing new at Google, since a store an earlier punch wrote can hold two
    levels of subtasks. A task or a task list changed on both sides is shown with the version of
    this machine and that of Google (`conflict_lines`): with no side given nothing is stored and
    the line says how many, one each, with the status 1; with a side each is settled with its
    version (`settled_store`), one line says how many, and the merge is saved with the status 0.
    """
    if force or not local_change_count(held):
        store = pulled_store(held, read)
        return PullOutcome(store, stored_line(store), 0)
    merged = merged_store(held, read)
    if not merged.conflicts:
        if unpulled_change_count(held, read) == 0:
            return PullOutcome(None, unchanged_line(held), 0)
        return PullOutcome(merged.store, stored_line(merged.store), 0)
    if side is None:
        shown = tuple(conflict_lines(held, read, merged.conflicts))
        return PullOutcome(None, conflict_line(len(merged.conflicts)), 1, shown)
    settled = settled_store(held, read, side)
    shown = (
        *conflict_lines(held, read, settled.conflicts),
        side_line(side, len(settled.conflicts)),
    )
    return PullOutcome(settled.store, stored_line(settled.store), 0, shown)


# The row of a pull from the view that stored nothing since the store file changed under it.
_CHANGED_MEANWHILE = "The store was changed by another punch meanwhile, nothing pulled: gl again."


# The row of a pull from the view with no usable client file, whose path would fill the row.
_NO_CLIENT_ROW = "The client file is missing or unusable. Run punch login to make one."


def _never_pulled_row(count: int) -> str:
    """The row of the view for a pull `pull_refusal` refuses, with the count of its line; q comes
    first in it, since a view left open would save its own store over the one pulled."""
    changes = _changes(count)
    return f"Nothing pulled, {changes} here would be lost: q, then punch pull --force."


def _unchanged_row(held: Store) -> str:
    """The row of the view for a pull that found nothing new at Google, with the count of the line
    of `unchanged_line`."""
    count = local_change_count(held)
    verb = "is" if count == 1 else "are"
    return f"Nothing new at Google; {_changes(count)} made on this machine {verb} kept."


class PullEffects(TypedDict):
    """The paths, the address and the effects of a pull, the same for the command and the view."""

    client_path: Path
    token_path: Path
    store_path: Path
    api_url: str
    read_text: ReadText
    post_form: PostForm
    get_json: GetJson
    write_token: WriteToken
    remove_token: RemoveToken
    write_text: WriteStoreText
    now: Now
    keep_reading: NotRequired[KeepReading]


@dataclass(frozen=True)
class _BothSides:
    """The store held as a pull began and what Google lists."""

    held: Store
    read: Store


@dataclass(frozen=True)
class _PullEnd:
    """The end of a pull: the lines the command prints and its exit status, and what the view is
    told."""

    lines: tuple[str, ...]
    status: int
    synced: Synced


def _stopped(line: str, row: str) -> _PullEnd:
    """The end of a pull that stored nothing: the line of the command and the row of the view."""
    return _PullEnd((line,), 1, Synced(row))


def _read_sides(effects: PullEffects, *, force: bool) -> _BothSides | _PullEnd:
    """Read the login, the store and Google, renewing the token when it has expired, and store
    nothing; the end of the pull where one of them stops it."""
    lines: list[str] = []
    login = read_stored_login(
        token_path=effects["token_path"],
        client_path=effects["client_path"],
        read_text=effects["read_text"],
        out=lines.append,
    )
    if login is None:
        row = NO_LOGIN if lines == [NO_LOGIN] else _NO_CLIENT_ROW
        return _PullEnd(tuple(lines), 1, Synced(row))
    held = _held_store(effects["store_path"], effects["read_text"])
    refusal = pull_refusal(held, force=force)
    if refusal is not None:
        return _stopped(refusal, _never_pulled_row(_never_pulled_changes(held)))
    token = renewed_token(
        login,
        token_path=effects["token_path"],
        post_form=effects["post_form"],
        write_token=effects["write_token"],
        remove_token=effects["remove_token"],
        now=effects["now"],
        out=lines.append,
    )
    if token is None:
        return _PullEnd(tuple(lines), 1, Synced(lines[0]))
    try:
        read = read_account(
            api_url=effects["api_url"],
            access_token=token.access_token,
            get_json=effects["get_json"],
        )
    except HttpError as error:
        line = f"The task lists and tasks could not be read: {error}. The store is as it was."
        return _stopped(line, unpulled_line(error))
    except (TaskListError, TaskError, PageError) as error:
        line = f"The answer of Google could not be read: {error}. The store is as it was."
        return _stopped(line, unpulled_line(error))
    return _BothSides(held, read)


def _stored_pull(
    sides: _BothSides, effects: PullEffects, *, force: bool, side: Side | None
) -> _PullEnd:
    """Store what `pull_outcome` gives for the two sides, the reading kept or dropped before."""
    held, read = sides.held, sides.read
    outcome = pull_outcome(held, read, force=force, side=side)
    kept = read if outcome.store is None and outcome.shown else None
    unkept: tuple[str, ...] = ()
    try:
        effects.get("keep_reading", reading_not_kept)(kept)
    except (OSError, StoreError) as error:
        unkept = (unkept_line(kept, str(error)),)
    if outcome.store is not None:
        try:
            save_store(effects["store_path"], outcome.store, write_text=effects["write_text"])
        except (OSError, StoreError) as error:
            line = f"The store could not be written: {error}. The store is as it was."
            return _PullEnd((line, *unkept), 1, Synced(unpulled_line(error)))
        synced = Synced(" ".join((outcome.line, *unkept)), outcome.store)
    elif kept is not None:
        synced = Synced("Nothing pulled.", held, kept)
    else:
        synced = Synced(" ".join((_unchanged_row(held), *unkept)), held)
    return _PullEnd((*outcome.shown, outcome.line, *unkept), outcome.status, synced)


def pull_in_view(**effects: Unpack[PullEffects]) -> Synced:
    """Pull the account into the store as `punch pull` does, for the view: its end, no line printed.

    The rules are those of `run` with no option. The row is the line of the command where that fits
    a terminal 80 columns wide, and a shorter one with the same facts, the first of them first,
    where it does not. A pull that meets a conflict says only that nothing was pulled: the view
    adds how many wait, as it counts them. The store is read again once Google has answered: one
    that cannot be read is left as it is, since the view holds what it was, and one another punch
    changed meanwhile is given to the view with nothing stored, so no change made there is lost.
    """
    sides = _read_sides(effects, force=False)
    match sides:
        case _PullEnd(synced=synced):
            return synced
        case _BothSides():
            try:
                now = load_store(effects["store_path"], read_text=effects["read_text"])
            except StoreError as error:
                return Synced(unpulled_line(error))
            if now != sides.held:
                beside = reading_path(effects["store_path"])
                reading = load_reading(beside, read_text=effects["read_text"])
                return Synced(_CHANGED_MEANWHILE, now, reading)
            return _stored_pull(sides, effects, force=False, side=None).synced
        case _:
            assert_never(sides)


def run(
    *, out: Out, force: bool = False, side: Side | None = None, **effects: Unpack[PullEffects]
) -> int:
    """Pull the account into the store: return the exit status, 0 when stored or when Google holds
    nothing new, 1 otherwise.

    Everything is read before anything is written, so a failure leaves the store as it was.
    The task lists the store held keep their places, one new at Google goes last and one deleted
    there is gone. A held store that holds a change made on this machine and no pull to merge it
    against is not replaced unless `force` is given: the line of `pull_refusal` is printed, no
    request is sent and the status is 1; it is decided after the login and the client file are
    read and before any renewal. Else the token is renewed when it has expired, Google is read,
    the store is saved only where `pull_outcome` gives one -- replaced or merged -- and its line is
    printed and its status returned; where Google holds nothing new, or a task or task list was
    changed on both sides and no `side` is given, the store is left as it was. With a side each
    task and task list changed on both sides is stored with the version of that side. The lines
    that show each conflict, with what the two versions of the task or task list hold, are printed
    before that line, whether a side is given or not. A pull that stores nothing for a conflict
    gives what Google lists to `keep_reading`, which keeps it beside the store for the view, and
    every other pull that read Google has the one kept before dropped, ahead of the save, so no
    reading outlives the store it was read against; where that fails the rest is done as before,
    one more line says so last and the status is as it was. Nothing of the token or the client
    secret is given to `out`, and nothing of a task but in the lines that show a conflict.
    """
    sides = _read_sides(effects, force=force)
    match sides:
        case _PullEnd():
            end = sides
        case _BothSides():
            end = _stored_pull(sides, effects, force=force, side=side)
        case _:
            assert_never(sides)
    for line in end.lines:
        out(line)
    return end.status
