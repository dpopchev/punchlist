"""Tests for read_account -- the whole store read from Google, page by page, over fakes."""

from urllib.parse import parse_qs, urlsplit

import pytest

from punchlist.http_json import HttpError
from punchlist.pull import PageError, read_account
from punchlist.store import Store
from punchlist.task import TaskError

pytestmark = pytest.mark.view

_API = "http://api.example/tasks/v1"
_LISTS_PATH = "/tasks/v1/users/@me/lists"


class Google:
    """A fake get_json over invented pages, keyed by path and page token; it records requests."""

    def __init__(self, pages: dict[tuple[str, str | None], dict[str, object]]) -> None:
        self.pages = pages
        self.requests: list[tuple[str, str]] = []

    def get_json(self, url: str, bearer: str) -> dict[str, object]:
        self.requests.append((url, bearer))
        parts = urlsplit(url)
        token = parse_qs(parts.query).get("pageToken", [None])[0]
        try:
            return self.pages[(parts.path, token)]
        except KeyError:
            raise HttpError(404, f"no page for {parts.path} {token}") from None

    def read(self) -> Store:
        return read_account(api_url=_API, access_token="bearer-1", get_json=self.get_json)

    def queries(self, path: str) -> list[dict[str, list[str]]]:
        return [
            parse_qs(urlsplit(url).query) for url, _ in self.requests if urlsplit(url).path == path
        ]


def _list(identity: str, title: str) -> dict[str, object]:
    return {"id": identity, "title": title, "updated": "u"}


def _task(identity: str) -> dict[str, object]:
    return {"id": identity, "title": f"task {identity}", "status": "needsAction"}


def _two_lists_two_pages() -> Google:
    return Google(
        {
            (_LISTS_PATH, None): {"items": [_list("l1", "Home")], "nextPageToken": "lp2"},
            (_LISTS_PATH, "lp2"): {"items": [_list("l2", "Work")]},
            ("/tasks/v1/lists/l1/tasks", None): {"items": [_task("a")], "nextPageToken": "tp2"},
            ("/tasks/v1/lists/l1/tasks", "tp2"): {"items": [_task("b")]},
            ("/tasks/v1/lists/l2/tasks", None): {},
        }
    )


def test_two_pages_of_lists_give_both_lists_in_order() -> None:
    store = _two_lists_two_pages().read()
    assert [stored.task_list.id for stored in store.lists] == ["l1", "l2"]


def test_two_pages_of_tasks_give_both_tasks_in_order() -> None:
    store = _two_lists_two_pages().read()
    assert [task.id for task in store.lists[0].tasks] == ["a", "b"]


def test_a_list_with_no_task_holds_none() -> None:
    store = _two_lists_two_pages().read()
    assert store.lists[1].tasks == ()


def test_an_account_with_no_list_gives_the_empty_store() -> None:
    assert Google({(_LISTS_PATH, None): {}}).read() == Store()


def test_every_request_carries_the_bearer() -> None:
    google = _two_lists_two_pages()
    google.read()
    assert {bearer for _, bearer in google.requests} == {"bearer-1"}


def test_the_lists_are_asked_a_thousand_at_a_time() -> None:
    google = _two_lists_two_pages()
    google.read()
    assert google.queries(_LISTS_PATH)[0]["maxResults"] == ["1000"]


def test_the_tasks_are_asked_a_hundred_at_a_time() -> None:
    google = _two_lists_two_pages()
    google.read()
    assert google.queries("/tasks/v1/lists/l1/tasks")[0]["maxResults"] == ["100"]


def test_the_completed_tasks_are_asked_for() -> None:
    google = _two_lists_two_pages()
    google.read()
    assert google.queries("/tasks/v1/lists/l1/tasks")[0]["showCompleted"] == ["true"]


def test_the_hidden_tasks_are_asked_for() -> None:
    google = _two_lists_two_pages()
    google.read()
    assert google.queries("/tasks/v1/lists/l1/tasks")[0]["showHidden"] == ["true"]


def test_the_deleted_tasks_are_not_asked_for() -> None:
    google = _two_lists_two_pages()
    google.read()
    assert "showDeleted" not in google.queries("/tasks/v1/lists/l1/tasks")[0]


def test_the_id_of_a_list_is_escaped_in_the_address() -> None:
    google = Google(
        {
            (_LISTS_PATH, None): {"items": [_list("a/b c", "Odd")]},
            ("/tasks/v1/lists/a%2Fb%20c/tasks", None): {},
        }
    )
    assert google.read().lists[0].task_list.id == "a/b c"


def test_a_failed_request_is_raised() -> None:
    with pytest.raises(HttpError):
        Google({}).read()


def test_a_failed_request_for_the_tasks_of_a_list_is_raised() -> None:
    google = Google({(_LISTS_PATH, None): {"items": [_list("l1", "Home")]}})
    with pytest.raises(HttpError):
        google.read()


def test_a_bad_item_is_raised() -> None:
    google = Google(
        {
            (_LISTS_PATH, None): {"items": [_list("l1", "Home")]},
            ("/tasks/v1/lists/l1/tasks", None): {"items": [{"title": "no id"}]},
        }
    )
    with pytest.raises(TaskError):
        google.read()


def test_a_tasks_page_with_no_items_key_holds_no_task() -> None:
    google = Google(
        {
            (_LISTS_PATH, None): {"items": [_list("l1", "Home")]},
            ("/tasks/v1/lists/l1/tasks", None): {},
        }
    )
    assert google.read().lists[0].tasks == ()


def test_lists_page_items_is_no_list_raises_page_error() -> None:
    google = Google({(_LISTS_PATH, None): {"items": "not a list"}})
    with pytest.raises(PageError):
        google.read()


def test_tasks_page_items_is_no_list_raises_page_error() -> None:
    google = Google(
        {
            (_LISTS_PATH, None): {"items": [_list("l1", "Home")]},
            ("/tasks/v1/lists/l1/tasks", None): {"items": "not a list"},
        }
    )
    with pytest.raises(PageError):
        google.read()
