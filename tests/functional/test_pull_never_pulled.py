"""The criterion of S-0041: punch pull refuses to replace a store never pulled that holds a change
made here, until the option force is given.

Through the run of the pull, never main(); every effect is a fake over invented data, so no test
reaches Google, opens a browser or binds a port. The store is the demo of a first run, changed with
the functions the view uses. The tests that fail on main carry the strict mark of an expected
failure; the mark is removed where the behavior lands.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from punchlist.demo import demo_store
from punchlist.http_json import HttpError
from punchlist.pull import run
from punchlist.store import (
    Store,
    load_store,
    store_to_text,
    with_added_list,
    with_added_task,
    with_removed_task,
    with_toggled_task,
)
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
_PAGES: dict[str, dict[str, object]] = {
    "/tasks/v1/users/@me/lists": {"items": [{"id": "acc-1", "title": "Errands"}]},
    "/tasks/v1/lists/acc-1/tasks": {
        "items": [{"id": "acc-task-1", "title": "Buy milk", "position": "10"}]
    },
}
_NOTHING_PULLED = "Nothing pulled:"
_FORCE = "Run punch pull --force to pull anyway."
_NOT_YET = pytest.mark.xfail(
    strict=True,
    reason="S-0041: a changed task of the demo is replaced, and no line names the missing pull",
)
_DEMO = demo_store()
_TASK_ADDED = with_added_task(_DEMO, 0, 0, title="Invented task", task_id="made-1", below=True)
_LIST_ADDED = with_added_list(_DEMO, 0, title="Invented list", list_id="made-list-1", below=True)
_TASK_DONE = with_toggled_task(_DEMO, 0, 0)
_TASK_DELETED = with_removed_task(_DEMO, 0, 0)


@dataclass
class _Machine:
    """One machine: its files, each request Google was sent, and the status and lines of a pull."""

    files: dict[Path, str] = field(default_factory=dict)
    lines: list[str] = field(default_factory=list)
    requests: list[str] = field(default_factory=list)
    statuses: list[int] = field(default_factory=list)

    def read_text(self, path: Path) -> str:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def get_json(self, url: str, bearer: str) -> Mapping[str, object]:
        self.requests.append(url)
        path = url.removeprefix("http://api.example").partition("?")[0]
        if path not in _PAGES:
            raise HttpError(404, "no such page")
        return _PAGES[path]

    def write_text(self, path: Path, text: str) -> None:
        self.files[path] = text

    def remove_text(self, path: Path) -> None:
        self.files.pop(path, None)

    def pull(self, *, force: bool = False) -> None:
        """Run the pull with the held store the machine has; the lines are those of this pull."""

        def post_form(url: str, data: Mapping[str, str]) -> dict[str, object]:
            raise AssertionError("no renewal is expected")

        self.lines = []
        self.statuses.append(
            run(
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
                force=force,
            )
        )

    @property
    def store(self) -> Store:
        return load_store(_STORE_PATH, read_text=self.read_text)


def _machine_holding(store: Store) -> _Machine:
    """A machine with a login, a client file and the store given as the held store."""
    return _Machine(
        files={
            _CLIENT_PATH: _CLIENT_TEXT,
            _TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", _NOW + 60)),
            _STORE_PATH: store_to_text(store),
        }
    )


@_NOT_YET
def test_a_task_added_to_the_demo_is_refused() -> None:
    machine = _machine_holding(_TASK_ADDED)
    machine.pull()
    assert machine.statuses == [1]


@_NOT_YET
def test_a_task_marked_done_in_the_demo_is_refused() -> None:
    machine = _machine_holding(_TASK_DONE)
    machine.pull()
    assert machine.statuses == [1]


@_NOT_YET
def test_a_task_deleted_in_the_demo_is_refused() -> None:
    machine = _machine_holding(_TASK_DELETED)
    machine.pull()
    assert machine.statuses == [1]


def test_a_task_list_added_to_the_demo_is_refused() -> None:
    machine = _machine_holding(_LIST_ADDED)
    machine.pull()
    assert machine.statuses == [1]


def test_the_refusal_stores_nothing() -> None:
    machine = _machine_holding(_LIST_ADDED)
    machine.pull()
    assert machine.files[_STORE_PATH] == store_to_text(_LIST_ADDED)


def test_the_refusal_sends_no_request() -> None:
    machine = _machine_holding(_LIST_ADDED)
    machine.pull()
    assert machine.requests == []


def test_the_refusal_is_one_line() -> None:
    machine = _machine_holding(_LIST_ADDED)
    machine.pull()
    assert len(machine.lines) == 1


def test_the_refusal_names_the_option_force() -> None:
    machine = _machine_holding(_LIST_ADDED)
    machine.pull()
    assert machine.lines[0].endswith(_FORCE)


@_NOT_YET
def test_the_refusal_says_the_store_holds_no_pull_to_merge_against() -> None:
    machine = _machine_holding(_LIST_ADDED)
    machine.pull()
    assert "no pull to merge" in machine.lines[0]


def test_the_refusal_counts_the_one_task_list() -> None:
    machine = _machine_holding(_LIST_ADDED)
    machine.pull()
    assert machine.lines[0].startswith(f"{_NOTHING_PULLED} 1 change made on this machine")


def test_an_untouched_demo_is_replaced_with_no_question() -> None:
    machine = _machine_holding(_DEMO)
    machine.pull()
    assert machine.statuses == [0]


def test_the_untouched_demo_gives_no_refusal_line() -> None:
    machine = _machine_holding(_DEMO)
    machine.pull()
    assert not any(line.startswith(_NOTHING_PULLED) for line in machine.lines)


def test_an_empty_store_is_replaced_with_no_question() -> None:
    machine = _machine_holding(Store())
    machine.pull()
    assert machine.statuses == [0]


@pytest.mark.parametrize(
    "changed",
    [_TASK_ADDED, _TASK_DONE, _TASK_DELETED, _LIST_ADDED],
    ids=["task-added", "task-done", "task-deleted", "list-added"],
)
def test_force_replaces_a_changed_demo_by_the_account(changed: Store) -> None:
    machine = _machine_holding(changed)
    machine.pull(force=True)
    assert [stored.task_list.id for stored in machine.store.lists] == ["acc-1"]
