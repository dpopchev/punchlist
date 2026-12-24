"""The task lists of an account -- the TaskList type and a view over the lists endpoint."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass


class TaskListError(ValueError):
    """An item of the lists answer does not hold a task list."""


@dataclass(frozen=True)
class TaskList:
    """A named list of tasks: its id, its title and its updated time, as Google gives them."""

    id: str
    title: str
    updated: str


def _text_or_empty(raw: Mapping[str, object], key: str) -> str:
    """The text at `key`, empty when absent; raises TaskListError when it is no text."""
    value = raw.get(key, "")
    if not isinstance(value, str):
        raise TaskListError(f"the task list has a {key} that is no text")
    return value


def task_list_from_json(raw: object) -> TaskList:
    """Build the task list from one item of the lists answer; the other keys are dropped.

    Raises TaskListError for a value that is no object, an item with no id, or a title or
    updated that is no text. An absent title or updated becomes empty text.
    """
    if not isinstance(raw, dict):
        raise TaskListError("the task list is no object")
    identity = raw.get("id")
    if not isinstance(identity, str) or not identity:
        raise TaskListError("the task list has no id")
    return TaskList(identity, _text_or_empty(raw, "title"), _text_or_empty(raw, "updated"))


def task_list_to_json(task_list: TaskList) -> dict[str, str]:
    """The keys of Google for the task list."""
    return {"id": task_list.id, "title": task_list.title, "updated": task_list.updated}


# Returns one page of the lists answer for a page token, None for the first page.
GetPage = Callable[[str | None], Mapping[str, object]]


def list_titles(get_page: GetPage) -> list[str]:
    """The title of every task list, in order, following `nextPageToken` to the last page."""
    titles: list[str] = []
    token: str | None = None
    while True:
        page = get_page(token)
        items = page.get("items")
        if isinstance(items, list):
            titles.extend(
                str(item["title"]) for item in items if isinstance(item, dict) and "title" in item
            )
        following = page.get("nextPageToken")
        if not isinstance(following, str) or not following:
            return titles
        token = following
