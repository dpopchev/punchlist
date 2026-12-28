"""The criterion of S-0048: punch status lists what changed on this machine since the last pull.

The real command runs in a subprocess with HOME and every path inside tmp_path over an invented
store; the only address it can reach is the loopback one of the test, which records each path it
is asked. No test reaches Google or opens a browser.
"""

import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from punchlist.demo import demo_store
from punchlist.store import (
    Store,
    StoredList,
    store_to_text,
    with_added_list,
    with_added_task,
    with_removed_task,
    with_retitled_task,
    with_toggled_task,
)
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.functional

_CHANGES = (
    "+ Echo (Errands)\n"
    "~ Alpha now (Errands)\n"
    "~ Bravo (Errands)\n"
    "- Charlie (Errands)\n"
    "+ Fresh (task list)\n"
)
_NO_CHANGE = "No change since the last pull.\n"
_NEVER_PULLED = "Nothing to compare with: no pull is recorded in this store.\n"


def _task(id: str, title: str, position: str) -> Task:
    """An invented open task."""
    return Task(id, title, "", TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, ())


def _pulled_store() -> Store:
    """Two task lists as a pull leaves them: each holds the base of its tasks."""
    errands = (_task("a", "Alpha", "10"), _task("b", "Bravo", "20"), _task("c", "Charlie", "30"))
    later = (_task("e", "Delta", "10"),)
    return Store(
        (
            StoredList(TaskList("l1", "Errands", ""), errands, based_tasks(errands), "Errands"),
            StoredList(TaskList("l2", "Later", ""), later, based_tasks(later), "Later"),
        )
    )


def _changed_store() -> Store:
    """The pulled store after a task added, a task deleted, a title edited, a task marked done and
    a task list added, each made the way the view makes it."""
    store = with_retitled_task(_pulled_store(), 0, 0, "Alpha now")
    store = with_toggled_task(store, 0, 1)
    store = with_removed_task(store, 0, 1)
    store = with_added_task(store, 0, 0, title="Echo", task_id="local-echo", below=True)
    return with_added_list(store, 0, title="Fresh", list_id="local-fresh", below=True)


@dataclass
class _Server:
    """A loopback server that answers nothing and records each path asked."""

    paths: list[str] = field(default_factory=list)
    port: int = 0


def _handler(server: _Server) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            server.paths.append(self.path.split("?")[0])
            self.send_response(404)
            self.end_headers()

        def do_POST(self) -> None:
            self.do_GET()

        def log_message(self, format: str, *args: object) -> None:
            return

    return Handler


@dataclass
class _Run:
    server: _Server
    store_path: Path
    before: str
    result: subprocess.CompletedProcess[str]

    @property
    def left_the_store_as_it_was(self) -> bool:
        """Whether the command ran with the status 0 and no byte of the store file is changed."""
        after = self.store_path.read_text(encoding="utf-8")
        return self.result.returncode == 0 and after == self.before

    @property
    def sent_no_request(self) -> bool:
        """Whether the command ran with the status 0 and the server was asked nothing."""
        return self.result.returncode == 0 and self.server.paths == []


def _status(server: _Server, folder: Path, store: Store, *, with_token: bool) -> _Run:
    """Run `punch status` over the store, with a token and a client file stored or with none."""
    client = folder / "config" / "client.json"
    token = folder / "state" / "token.json"
    path = folder / "state" / "store.json"
    path.parent.mkdir()
    base = f"http://127.0.0.1:{server.port}"
    if with_token:
        client.parent.mkdir()
        client.write_text(json.dumps({"installed": {"client_id": "id-1"}}), encoding="utf-8")
        token.write_text(token_to_text(Token("access-1", "refresh-1", time.time() + 3600)))
    before = store_to_text(store)
    path.write_text(before, encoding="utf-8")
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(client),
        "PUNCHLIST_TOKEN_PATH": str(token),
        "PUNCHLIST_STORE_PATH": str(path),
        "PUNCHLIST_TASKS_API_URL": f"{base}/tasks/v1",
    }
    result = subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main(['status'])"],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return _Run(server, path, before, result)


def _serving() -> Iterator[_Server]:
    server = _Server()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _handler(server))
    server.port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


class TestAStoreWithChanges:
    @pytest.fixture(params=[True, False], ids=["with a token", "with no token"])
    def ran(self, request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[_Run]:
        for server in _serving():
            yield _status(server, tmp_path, _changed_store(), with_token=request.param)

    def test_it_prints_one_line_per_change_marked_with_its_title_and_task_list(
        self, ran: _Run
    ) -> None:
        assert ran.result.stdout == _CHANGES

    def test_the_exit_status_is_zero(self, ran: _Run) -> None:
        assert ran.result.returncode == 0

    def test_no_byte_of_the_store_file_is_changed(self, ran: _Run) -> None:
        assert ran.left_the_store_as_it_was

    def test_the_server_saw_no_request(self, ran: _Run) -> None:
        assert ran.sent_no_request


class TestAStoreWithNoChange:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for server in _serving():
            yield _status(server, tmp_path, _pulled_store(), with_token=True)

    def test_it_prints_one_line_that_says_so(self, ran: _Run) -> None:
        assert ran.result.stdout == _NO_CHANGE

    def test_the_exit_status_is_zero(self, ran: _Run) -> None:
        assert ran.result.returncode == 0

    def test_no_byte_of_the_store_file_is_changed(self, ran: _Run) -> None:
        assert ran.left_the_store_as_it_was


_README = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")


class TestTheReadmeHoldsTheSectionOnTheStatus:
    def test_its_heading(self) -> None:
        assert "\n## The status of the changes made here\n" in _README

    def test_a_line_of_an_added_task(self) -> None:
        assert "\n+ Echo (Errands)\n" in _README

    def test_a_line_of_a_changed_task(self) -> None:
        assert "\n~ Alpha now (Errands)\n" in _README

    def test_a_line_of_a_deleted_task(self) -> None:
        assert "\n- Charlie (Errands)\n" in _README

    def test_the_line_of_a_store_with_no_change(self) -> None:
        assert _NO_CHANGE.strip() in " ".join(_README.split())

    def test_the_line_of_a_store_never_pulled(self) -> None:
        assert _NEVER_PULLED.strip() in " ".join(_README.split())


class TestAStoreNeverPulled:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for server in _serving():
            yield _status(server, tmp_path, demo_store(), with_token=False)

    def test_it_prints_one_line_that_says_there_is_nothing_to_compare_with(self, ran: _Run) -> None:
        assert ran.result.stdout == _NEVER_PULLED

    def test_the_exit_status_is_zero(self, ran: _Run) -> None:
        assert ran.result.returncode == 0

    def test_no_byte_of_the_store_file_is_changed(self, ran: _Run) -> None:
        assert ran.left_the_store_as_it_was
