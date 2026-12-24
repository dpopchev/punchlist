"""The pull of punchlist -- the task lists and tasks of the account, read from Google to a store.

The order of the task lists is the user's: a pull keeps it and takes nothing of it from Google.
"""

from collections.abc import Callable, Iterator
from pathlib import Path
from urllib.parse import quote, urlencode

from punchlist.client import ClientError, parse_client
from punchlist.console import Out
from punchlist.http_json import GetJson, HttpError, PostForm
from punchlist.store import (
    Store,
    StoredList,
    StoreError,
    WriteStoreText,
    load_store,
    pulled_store,
    save_store,
)
from punchlist.task import Task, TaskError, task_from_json
from punchlist.task_list import TaskList, TaskListError, task_list_from_json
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
    The task lists the store held keep their places, one new at Google goes last and one deleted
    there is gone.
    Nothing of the token, the client secret or a task is given to `out`.
    """
    try:
        stored = token_from_text(read_text(token_path))
    except FileNotFoundError, TokenError:
        out("No login is stored. Run punch login first.")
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
        out(f"The task lists and tasks could not be read: {error}. The store is as it was.")
        return 1
    except (TaskListError, TaskError, PageError) as error:
        out(f"The answer of Google could not be read: {error}. The store is as it was.")
        return 1
    store = pulled_store(_held_store(store_path, read_text), read)
    try:
        save_store(store_path, store, write_text=write_text)
    except (OSError, StoreError) as error:
        out(f"The store could not be written: {error}. The store is as it was.")
        return 1
    out(f"Stored {store.list_count} task lists and {store.task_count} tasks.")
    return 0
