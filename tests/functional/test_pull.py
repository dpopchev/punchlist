"""The criterion of S-0006: gtasks pull stores the task lists and tasks of the account.

Through the run of the pull, never main(); every effect is a fake over invented data, so no
test reaches Google, opens a browser or binds a port.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from punchlist.http_json import HttpError
from punchlist.pull import run
from punchlist.store import Store, load_store, store_to_text
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.functional

_CLIENT_PATH = Path("/fake/config/client.json")
_TOKEN_PATH = Path("/fake/state/token.json")
_STORE_PATH = Path("/fake/state/store.json")
_API = "http://api.example/tasks/v1"
_NOW = 1000.0
_CLIENT_TEXT = json.dumps(
    {
        "installed": {
            "client_id": "id-1",
            "client_secret": "secret-1",
            "auth_uri": "https://accounts.example/auth",
            "token_uri": "https://oauth.example/token",
        }
    }
)
_OLD_STORE = store_to_text(Store())
_LISTS = "/tasks/v1/users/@me/lists"


def _lists_page(*ids: str, next_token: str | None = None) -> dict[str, object]:
    page: dict[str, object] = {"items": [{"id": i, "title": f"list {i}"} for i in ids]}
    if next_token is not None:
        page["nextPageToken"] = next_token
    return page


def _tasks_page(*tasks: dict[str, object], next_token: str | None = None) -> dict[str, object]:
    page: dict[str, object] = {"items": list(tasks)}
    if next_token is not None:
        page["nextPageToken"] = next_token
    return page


@dataclass
class _Machine:
    """One machine: its files, the pages Google gives by path and token, and what was written."""

    files: dict[Path, str] = field(default_factory=dict)
    pages: dict[tuple[str, str | None], dict[str, object] | HttpError] = field(default_factory=dict)
    lines: list[str] = field(default_factory=list)
    status: int = -1

    def read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def get_json(self, url: str, bearer: str) -> dict[str, object]:
        path, _, query = url.removeprefix("http://api.example").partition("?")
        token = next((p[len("pageToken=") :] for p in query.split("&") if "pageToken" in p), None)
        answer = self.pages.get((path, token))
        if answer is None:
            raise HttpError(404, "no such page")
        if isinstance(answer, HttpError):
            raise answer
        return answer

    def write_text(self, path: Path, text: str) -> None:
        self.files[path] = text

    def remove_text(self, path: Path) -> None:
        self.files.pop(path, None)

    def pull(self) -> int:
        def post_form(url: str, data: Mapping[str, str]) -> dict[str, object]:
            raise AssertionError("no renewal is expected")

        return run(
            client_path=_CLIENT_PATH,
            token_path=_TOKEN_PATH,
            store_path=_STORE_PATH,
            api_url=_API,
            read_text=self.read_text,
            post_form=post_form,
            get_json=self.get_json,
            write_token=self.write_text,
            remove_token=self.remove_text,
            write_text=self.write_text,
            now=lambda: _NOW,
            out=self.lines.append,
        )


def _connected(old_store: str | None = _OLD_STORE) -> _Machine:
    machine = _Machine(
        files={
            _CLIENT_PATH: _CLIENT_TEXT,
            _TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", _NOW + 60)),
        }
    )
    if old_store is not None:
        machine.files[_STORE_PATH] = old_store
    return machine


class TestPullStoresTheAccount:
    @pytest.fixture
    def machine(self) -> _Machine:
        machine = _connected()
        tasks = "/tasks/v1/lists/{}/tasks"
        machine.pages = {
            (_LISTS, None): _lists_page("l1", next_token="p2"),
            (_LISTS, "p2"): _lists_page("l2"),
            (tasks.format("l1"), None): _tasks_page(
                {"id": "t1", "title": "open"},
                {"id": "t2", "title": "done", "status": "completed", "hidden": True},
                next_token="q2",
            ),
            (tasks.format("l1"), "q2"): _tasks_page({"id": "t3", "title": "sub", "parent": "t1"}),
            (tasks.format("l2"), None): _tasks_page(),
        }
        machine.status = machine.pull()
        return machine

    def _stored(self, machine: _Machine) -> Store:
        return load_store(_STORE_PATH, read_text=machine.read_text)

    def test_the_status_is_zero(self, machine: _Machine) -> None:
        assert machine.status == 0

    def test_the_counts_line_is_given(self, machine: _Machine) -> None:
        assert machine.lines == ["Stored 2 task lists and 3 tasks."]

    def test_both_pages_of_lists_are_stored(self, machine: _Machine) -> None:
        assert [s.task_list.id for s in self._stored(machine).lists] == ["l1", "l2"]

    def test_both_pages_of_tasks_are_stored(self, machine: _Machine) -> None:
        assert [t.id for t in self._stored(machine).lists[0].tasks] == ["t1", "t2", "t3"]

    def test_the_completed_task_is_stored(self, machine: _Machine) -> None:
        assert self._stored(machine).lists[0].tasks[1].status == "completed"

    def test_the_hidden_task_is_stored(self, machine: _Machine) -> None:
        assert self._stored(machine).lists[0].tasks[1].hidden is True

    def test_the_subtask_is_stored_under_its_parent(self, machine: _Machine) -> None:
        assert self._stored(machine).lists[0].tasks[2].parent == "t1"


class TestPullWithNoStoredToken:
    @pytest.fixture
    def machine(self) -> _Machine:
        machine = _connected()
        del machine.files[_TOKEN_PATH]
        machine.status = machine.pull()
        return machine

    def test_the_line_says_to_log_in_first(self, machine: _Machine) -> None:
        assert machine.lines == ["No login is stored. Run gtasks login first."]

    def test_no_store_is_written(self, machine: _Machine) -> None:
        assert machine.files[_STORE_PATH] == _OLD_STORE

    def test_the_status_is_not_zero(self, machine: _Machine) -> None:
        assert machine.status != 0


def _failing(old_store: str | None, failing_at: str) -> _Machine:
    """A machine whose Google answers two lists and fails at the given place."""
    machine = _connected(old_store)
    tasks = "/tasks/v1/lists/{}/tasks"
    boom = HttpError(503, "unavailable")
    machine.pages = {
        (_LISTS, None): boom if failing_at == "lists" else _lists_page("l1", "l2"),
        (tasks.format("l1"), None): _tasks_page({"id": "t1"}),
        (tasks.format("l2"), None): boom if failing_at == "last" else _tasks_page({"id": "t2"}),
    }
    machine.status = machine.pull()
    return machine


class TestPullWhenGoogleFailsOnTheListOfTaskLists:
    @pytest.fixture
    def machine(self) -> _Machine:
        return _failing(_OLD_STORE, "lists")

    def test_the_store_is_as_it_was(self, machine: _Machine) -> None:
        assert machine.files[_STORE_PATH] == _OLD_STORE

    def test_the_status_is_not_zero(self, machine: _Machine) -> None:
        assert machine.status != 0


class TestPullWhenGoogleFailsOnTheLastTaskList:
    @pytest.fixture
    def machine(self) -> _Machine:
        return _failing(_OLD_STORE, "last")

    def test_the_store_is_as_it_was(self, machine: _Machine) -> None:
        assert machine.files[_STORE_PATH] == _OLD_STORE

    def test_the_status_is_not_zero(self, machine: _Machine) -> None:
        assert machine.status != 0


class TestPullWhenGoogleFailsWithNoStoreYet:
    @pytest.fixture
    def machine(self) -> _Machine:
        return _failing(None, "last")

    def test_no_store_exists(self, machine: _Machine) -> None:
        assert _STORE_PATH not in machine.files

    def test_the_status_is_not_zero(self, machine: _Machine) -> None:
        assert machine.status != 0
