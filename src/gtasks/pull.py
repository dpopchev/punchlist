"""The pull of gtasks -- the task lists and tasks of the account, read from Google into a store."""

from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from urllib.parse import quote, urlencode

from gtasks.client import ClientError, parse_client, setup_steps
from gtasks.http_json import HttpError
from gtasks.store import Store, StoredList, StoreError, WriteStoreText, save_store
from gtasks.task import Task, TaskError, task_from_json
from gtasks.task_list import TaskList, TaskListError, task_list_from_json
from gtasks.token import (
    REFUSAL_CAUSES,
    Now,
    PostForm,
    RemoveToken,
    RenewalError,
    RenewalRefusedError,
    TokenError,
    WriteToken,
    token_from_text,
    valid_token,
)

_LISTS_PAGE_SIZE = 1000  # the most Google gives a page of task lists
_TASKS_PAGE_SIZE = 100  # the most Google gives a page of tasks

# Gets a URL with a bearer and returns the JSON of the answer; raises HttpError.
GetJson = Callable[[str, str], Mapping[str, object]]
# Reads a path as text; raises FileNotFoundError when no file is there.
ReadText = Callable[[Path], str]
# Gives one line to the console.
Out = Callable[[str], object]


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


def run(
    *,
    client_path: Path,
    token_path: Path,
    store_path: Path,
    api_url: str,
    read_text: ReadText,
    post_form: PostForm,
    get_json: GetJson,
    write_token: WriteToken,
    remove_token: RemoveToken,
    write_text: WriteStoreText,
    now: Now,
    out: Out,
) -> int:
    """Pull the account into the store: return the exit status, 0 when stored, 1 otherwise.

    Everything is read before anything is written, so a failure leaves the store as it was.
    Nothing of the token, the client secret or a task is given to `out`.
    """
    try:
        stored = token_from_text(read_text(token_path))
    except FileNotFoundError, TokenError:
        out("No login is stored. Run gtasks login first.")
        return 1
    try:
        client = parse_client(read_text(client_path))
    except FileNotFoundError, ClientError:
        for line in setup_steps(client_path):
            out(line)
        return 1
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
        out("The login is needed again: Google refused to renew it. Run gtasks login.")
        for cause in REFUSAL_CAUSES:
            out(cause)
        return 1
    except RenewalError as error:
        out(f"The renewal of the login failed: {error}")
        return 1
    try:
        store = read_account(api_url=api_url, access_token=token.access_token, get_json=get_json)
    except HttpError as error:
        out(f"The task lists and tasks could not be read: {error}. The store is as it was.")
        return 1
    except (TaskListError, TaskError, PageError) as error:
        out(f"The answer of Google could not be read: {error}. The store is as it was.")
        return 1
    try:
        save_store(store_path, store, write_text=write_text)
    except (OSError, StoreError) as error:
        out(f"The store could not be written: {error}. The store is as it was.")
        return 1
    out(f"Stored {store.list_count} task lists and {store.task_count} tasks.")
    return 0
