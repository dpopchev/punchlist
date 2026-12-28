"""The real punch push command against a local server on 127.0.0.1 with invented data.

The command runs in a subprocess with HOME and every path inside tmp_path; the only address it
can reach is the loopback one of the test, which answers a read with the invented pages and a
PATCH of the one task with that task changed by the body. No test reaches Google or opens a
browser.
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

from punchlist.store import Store, StoredList, pulled_store, store_to_text, with_toggled_task
from punchlist.task import Task, TaskStatus, task_to_json
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.edge

_TASK = Task("t1", "one", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())
_ANSWERS: dict[str, dict[str, object]] = {
    "/tasks/v1/users/@me/lists": {"items": [{"id": "l1", "title": "Home"}]},
    "/tasks/v1/lists/l1/tasks": {"items": [task_to_json(_TASK)]},
}
_STORE = with_toggled_task(
    pulled_store(Store(), Store((StoredList(TaskList("l1", "Home", ""), (_TASK,)),))), 0, 0
)


_TASK_PATH = "/tasks/v1/lists/l1/tasks/t1"


@dataclass
class _Server:
    """A loopback server that answers the invented pages to a read and the task changed by the
    body to a PATCH of its address; it records each request and the body of each PATCH."""

    requests: list[tuple[str, str]] = field(default_factory=list)
    bearers: list[str] = field(default_factory=list)
    bodies: list[object] = field(default_factory=list)
    port: int = 0


def _handler(server: _Server) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            server.requests.append((self.command, self.path.split("?")[0]))
            server.bearers.append(self.headers.get("Authorization", ""))
            self._send(_ANSWERS.get(self.path.split("?")[0]))

        def do_PATCH(self) -> None:
            server.requests.append((self.command, self.path.split("?")[0]))
            server.bearers.append(self.headers.get("Authorization", ""))
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length))
            server.bodies.append(body)
            if self.path != _TASK_PATH or not isinstance(body, dict):
                self._send(None)
                return
            self._send({**task_to_json(_TASK), **body, "completed": "2026-12-28T12:00:00.000Z"})

        def _send(self, answer: dict[str, object] | None) -> None:
            if answer is None:
                self.send_response(500)
                self.end_headers()
                return
            body = json.dumps(answer).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    return Handler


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


@dataclass
class _Run:
    server: _Server
    result: subprocess.CompletedProcess[str]


def _push(server: _Server, folder: Path, *arguments: str) -> _Run:
    client = folder / "config" / "client.json"
    token = folder / "state" / "token.json"
    store = folder / "state" / "store.json"
    client.parent.mkdir()
    token.parent.mkdir()
    base = f"http://127.0.0.1:{server.port}"
    client.write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": "id-1",
                    "client_secret": "secret-1",
                    "auth_uri": f"{base}/auth",
                    "token_uri": f"{base}/token",
                }
            }
        ),
        encoding="utf-8",
    )
    token.write_text(token_to_text(Token("access-1", "refresh-1", time.time() + 3600)))
    store.write_text(store_to_text(_STORE), encoding="utf-8")
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(client),
        "PUNCHLIST_TOKEN_PATH": str(token),
        "PUNCHLIST_STORE_PATH": str(store),
        "PUNCHLIST_TASKS_API_URL": f"{base}/tasks/v1",
    }
    result = subprocess.run(
        [sys.executable, "-c", f"from punchlist.cli import main; main({['push', *arguments]!r})"],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return _Run(server, result)


class TestTheRealDryRun:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for server in _serving():
            yield _push(server, tmp_path, "--dry-run")

    def test_the_exit_status_is_zero(self, ran: _Run) -> None:
        assert ran.result.returncode == 0

    def test_the_line_of_the_change_is_on_stdout(self, ran: _Run) -> None:
        assert ran.result.stdout == "~ one (Home)\n"

    def test_the_server_received_the_bearer(self, ran: _Run) -> None:
        assert set(ran.server.bearers) == {"Bearer access-1"}

    def test_the_server_was_asked_the_task_lists_and_the_tasks(self, ran: _Run) -> None:
        assert ran.server.requests == [
            ("GET", "/tasks/v1/users/@me/lists"),
            ("GET", "/tasks/v1/lists/l1/tasks"),
        ]


@pytest.fixture(scope="class")
def pushed(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Run]:
    """One real push against the server, run once for the class."""
    for server in _serving():
        yield _push(server, tmp_path_factory.mktemp("push"))


class TestTheRealPush:
    def test_the_exit_status_is_zero(self, pushed: _Run) -> None:
        assert pushed.result.returncode == 0

    def test_the_last_line_says_how_many_changes_were_sent(self, pushed: _Run) -> None:
        assert pushed.result.stdout.splitlines()[-1] == "Sent 1 change to Google."

    def test_the_server_was_sent_a_patch_of_the_task(self, pushed: _Run) -> None:
        assert pushed.server.requests[-1] == ("PATCH", _TASK_PATH)

    def test_the_patch_carries_the_status_as_json(self, pushed: _Run) -> None:
        assert pushed.server.bodies == [{"status": "completed"}]

    def test_the_patch_carries_the_bearer(self, pushed: _Run) -> None:
        assert pushed.server.bearers[-1] == "Bearer access-1"
