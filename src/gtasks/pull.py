"""The pull of gtasks -- the task lists and tasks of the account, read from Google into a store."""

from collections.abc import Callable, Iterator, Mapping
from urllib.parse import quote, urlencode

from gtasks.store import Store, StoredList
from gtasks.task import Task, task_from_json
from gtasks.task_list import TaskList, task_list_from_json

_LISTS_PAGE_SIZE = 1000  # the most Google gives a page of task lists
_TASKS_PAGE_SIZE = 100  # the most Google gives a page of tasks

# Gets a URL with a bearer and returns the JSON of the answer; raises HttpError.
GetJson = Callable[[str, str], Mapping[str, object]]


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
    """Every item of every page, following nextPageToken; raises what get_json raises."""
    token: str | None = None
    while True:
        page = get_json(first_url(token), bearer)
        items = page.get("items", [])
        if isinstance(items, list):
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

    Raises HttpError when a request fails, TaskListError or TaskError when an item is refused,
    so the caller holds all or nothing.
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
