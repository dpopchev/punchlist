"""The criterion of S-0022: punch pull refuses to replace a change made here unless it is asked.

Through the run of the pull, never main(); every effect is a fake over invented data, so no test
reaches Google, opens a browser or binds a port. A change is made the way the view makes it, with
the functions of the store, and saved as text, so a store a pull wrote is the one changed.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from punchlist.demo import demo_store
from punchlist.http_json import HttpError
from punchlist.pull import run
from punchlist.store import (
    Store,
    StoredList,
    load_store,
    moved_down_store,
    store_to_text,
    with_moved_down_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.functional

_UNTIL_S0022 = pytest.mark.xfail(
    strict=True, reason="S-0022: punch pull refuses to replace a change made on this machine"
)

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
_LISTS = "/tasks/v1/users/@me/lists"
_TASKS = "/tasks/v1/lists/{}/tasks"
_ONE = (
    "Nothing pulled: 1 change made on this machine since the last pull would be replaced. "
    "Run punch pull --force to pull anyway."
)
_TWO = (
    "Nothing pulled: 2 changes made on this machine since the last pull would be replaced. "
    "Run punch pull --force to pull anyway."
)
_STORED = "Stored 2 task lists and 5 tasks."
# The rows of the first task list: Alpha, Bravo done, Charlie, Charlie sub.
_ALPHA, _BRAVO, _CHARLIE = 0, 1, 2
_PAGES: dict[str, dict[str, object]] = {
    _LISTS: {"items": [{"id": "l1", "title": "Errands"}, {"id": "l2", "title": "Later"}]},
    _TASKS.format("l1"): {
        "items": [
            {"id": "a", "title": "Alpha", "position": "10"},
            {
                "id": "b",
                "title": "Bravo done",
                "position": "20",
                "status": "completed",
                "completed": "2026-01-02T10:00:00.000Z",
            },
            {"id": "c", "title": "Charlie", "position": "30"},
            {"id": "c1", "title": "Charlie sub", "position": "10", "parent": "c"},
        ]
    },
    _TASKS.format("l2"): {"items": [{"id": "e", "title": "Echo", "position": "1"}]},
}


@dataclass
class _Machine:
    """One machine: its files, each request Google was sent, each status of a pull."""

    files: dict[Path, str] = field(
        default_factory=lambda: {
            _CLIENT_PATH: _CLIENT_TEXT,
            _TOKEN_PATH: token_to_text(Token("access-1", "refresh-1", _NOW + 60)),
        }
    )
    lines: list[str] = field(default_factory=list)
    requests: list[str] = field(default_factory=list)
    statuses: list[int] = field(default_factory=list)
    before: str = ""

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
        """Run the pull; the lines are those of this pull alone, its status is kept."""

        def post_form(url: str, data: Mapping[str, str]) -> dict[str, object]:
            raise AssertionError("no renewal is expected")

        self.lines = []
        arguments: dict[str, Any] = {"force": True} if force else {}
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
                **arguments,
            )
        )

    @property
    def store(self) -> Store:
        return load_store(_STORE_PATH, read_text=self.read_text)

    @property
    def text(self) -> str:
        return self.files[_STORE_PATH]

    def change(self, changed: Store) -> None:
        """Save the store as the view does after a key."""
        self.files[_STORE_PATH] = store_to_text(changed)

    def toggle(self, row: int) -> None:
        self.change(with_toggled_task(self.store, 0, row))

    def move_down(self, row: int) -> None:
        self.change(with_moved_down_task(self.store, 0, row))

    def status_of(self, id: str) -> TaskStatus:
        return next(t.status for t in self.store.lists[0].tasks if t.id == id)


def _pulled() -> _Machine:
    """A machine that pulled once."""
    machine = _Machine()
    machine.pull()
    return machine


def _task(id: str, done: bool) -> Task:
    """An invented task of a store written before this Story."""
    status = TaskStatus.COMPLETED if done else TaskStatus.NEEDS_ACTION
    return Task(id, id, "", status, None, None, "", None, "1", False, ())


class TestAPullAfterAMarkedTaskIsRefused:
    @pytest.fixture
    def machine(self) -> _Machine:
        machine = _pulled()
        machine.toggle(_ALPHA)
        machine.requests.clear()
        machine.before = machine.text
        machine.pull()
        return machine

    @_UNTIL_S0022
    def test_it_prints_one_line_with_the_count_and_the_option(self, machine: _Machine) -> None:
        assert machine.lines == [_ONE]

    @_UNTIL_S0022
    def test_the_status_is_one(self, machine: _Machine) -> None:
        assert machine.statuses[-1] == 1

    @_UNTIL_S0022
    def test_no_request_is_sent(self, machine: _Machine) -> None:
        assert machine.requests == []

    @_UNTIL_S0022
    def test_no_file_is_changed(self, machine: _Machine) -> None:
        assert machine.text == machine.before


class TestAPullAfterATaskMadeOpenAgainIsRefused:
    @_UNTIL_S0022
    def test_the_line_counts_one_change(self) -> None:
        machine = _pulled()
        machine.toggle(_BRAVO)
        machine.pull()
        assert machine.lines == [_ONE]


class TestAPullAfterTwoMarkedTasksIsRefused:
    @_UNTIL_S0022
    def test_the_line_counts_two_changes(self) -> None:
        machine = _pulled()
        machine.toggle(_ALPHA)
        machine.toggle(_CHARLIE)
        machine.pull()
        assert machine.lines == [_TWO]


class TestAPullAfterAMovedTaskIsRefused:
    @_UNTIL_S0022
    def test_the_two_tasks_that_exchanged_positions_are_counted(self) -> None:
        machine = _pulled()
        machine.move_down(_ALPHA)
        machine.pull()
        assert machine.lines == [_TWO]


class TestAPullAskedToPullAnyway:
    @pytest.fixture
    def machine(self) -> _Machine:
        machine = _pulled()
        machine.toggle(_ALPHA)
        machine.pull()
        machine.before = machine.text
        machine.pull(force=True)
        return machine

    @_UNTIL_S0022
    def test_it_is_the_pull_after_the_refusal_that_exits_zero(self, machine: _Machine) -> None:
        assert machine.statuses == [0, 1, 0]

    @_UNTIL_S0022
    def test_it_replaces_the_store(self, machine: _Machine) -> None:
        assert machine.text != machine.before

    @_UNTIL_S0022
    def test_only_the_two_pulls_that_were_not_refused_asked_google(self, machine: _Machine) -> None:
        assert len(machine.requests) == 6

    @_UNTIL_S0022
    def test_the_store_then_holds_no_change_made_on_this_machine(self, machine: _Machine) -> None:
        machine.pull()
        assert machine.statuses == [0, 1, 0, 0]


class TestAPullWithNoChangeMadeOnThisMachine:
    """Held from the first Task: it pulls as it does today."""

    @pytest.fixture
    def machine(self) -> _Machine:
        machine = _pulled()
        machine.pull()
        return machine

    def test_the_status_is_zero(self, machine: _Machine) -> None:
        assert machine.statuses == [0, 0]

    def test_the_counts_line_is_given(self, machine: _Machine) -> None:
        assert machine.lines == [_STORED]


class TestAPullAfterXTwiceOnATask:
    def test_it_pulls(self) -> None:
        machine = _pulled()
        machine.toggle(_ALPHA)
        machine.toggle(_ALPHA)
        machine.pull()
        assert machine.statuses == [0, 0]


class TestAPullAfterAMoveAndTheMoveBack:
    def test_it_pulls(self) -> None:
        machine = _pulled()
        machine.move_down(_ALPHA)
        machine.move_down(_ALPHA)
        machine.pull()
        assert machine.statuses[-1] == 0


class TestAPullAfterATaskListIsMoved:
    @pytest.fixture
    def machine(self) -> _Machine:
        machine = _pulled()
        machine.change(moved_down_store(machine.store, 0))
        machine.pull()
        return machine

    def test_it_pulls(self, machine: _Machine) -> None:
        assert machine.statuses == [0, 0]

    def test_the_task_list_keeps_its_place(self, machine: _Machine) -> None:
        assert [s.task_list.id for s in machine.store.lists] == ["l2", "l1"]


class TestAPullOverAStoreWrittenBeforeThisStory:
    """A store with a task marked done and no memory of the last pull holds no change."""

    @pytest.fixture
    def machine(self) -> _Machine:
        machine = _Machine()
        old = Store((StoredList(TaskList("l1", "Errands", ""), (_task("a", done=True),)),))
        machine.files[_STORE_PATH] = store_to_text(old)
        machine.pull()
        return machine

    def test_it_pulls(self, machine: _Machine) -> None:
        assert machine.statuses == [0]

    def test_it_replaces_the_store_by_the_account(self, machine: _Machine) -> None:
        assert machine.status_of("a") is TaskStatus.NEEDS_ACTION


class TestAPullOverTheDemo:
    @pytest.fixture
    def machine(self) -> _Machine:
        machine = _Machine()
        machine.files[_STORE_PATH] = store_to_text(demo_store())
        machine.pull()
        return machine

    def test_it_pulls(self, machine: _Machine) -> None:
        assert machine.statuses == [0]

    def test_it_replaces_the_demo_by_the_account(self, machine: _Machine) -> None:
        assert [s.task_list.id for s in machine.store.lists] == ["l1", "l2"]
