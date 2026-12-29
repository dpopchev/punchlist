"""The option --force of punch pull: its parser, and the real command against a local server.

The command runs in a subprocess with HOME and every path inside tmp_path; the only address it
can reach is the loopback one of the test. No test reaches Google or opens a browser.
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

from punchlist.cli import build_parser
from punchlist.store import Store, StoredList, store_to_text, with_toggled_task
from punchlist.task import Task, TaskStatus, based_tasks
from punchlist.task_list import TaskList
from punchlist.token import Token, token_to_text

_ANSWERS: dict[str, dict[str, object]] = {
    "/tasks/v1/users/@me/lists": {"items": [{"id": "l1", "title": "Home"}]},
    "/tasks/v1/lists/l1/tasks": {"items": [{"id": "t1", "title": "one", "position": "1"}]},
}
_LINE = "Nothing new at Google since the last pull; 1 change made on this machine is kept.\n"


@pytest.mark.command
class TestTheOptionOfTheParser:
    def test_the_option_is_off_when_not_given(self) -> None:
        assert build_parser(False).parse_args(["pull"]).force is False

    def test_the_option_is_on_when_given(self) -> None:
        assert build_parser(False).parse_args(["pull", "--force"]).force is True

    def test_the_option_on_the_login_is_a_usage_error(self) -> None:
        with pytest.raises(SystemExit) as stopped:
            build_parser(False).parse_args(["login", "--force"])
        assert stopped.value.code == 2

    def test_the_option_on_the_logout_is_a_usage_error(self) -> None:
        with pytest.raises(SystemExit) as stopped:
            build_parser(False).parse_args(["logout", "--force"])
        assert stopped.value.code == 2

    def test_the_option_with_no_command_is_a_usage_error(self) -> None:
        with pytest.raises(SystemExit) as stopped:
            build_parser(False).parse_args(["--force"])
        assert stopped.value.code == 2


@dataclass
class _Server:
    """A loopback server that answers the invented pages and records each path asked."""

    paths: list[str] = field(default_factory=list)
    port: int = 0


def _handler(server: _Server) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path = self.path.split("?")[0]
            server.paths.append(path)
            answer = _ANSWERS.get(path)
            if answer is None:
                self.send_response(404)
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


@dataclass
class _Run:
    server: _Server
    store_path: Path
    before: str
    result: subprocess.CompletedProcess[str]


def _changed_store_text() -> str:
    """The text of a store that holds a base and one task marked done since it."""
    task = Task("t1", "one", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())
    pulled = Store((StoredList(TaskList("l1", "Home", ""), (task,), based_tasks((task,))),))
    return store_to_text(with_toggled_task(pulled, 0, 0))


def _pull(server: _Server, folder: Path, arguments: list[str]) -> _Run:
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
    before = _changed_store_text()
    store.write_text(before, encoding="utf-8")
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(client),
        "PUNCHLIST_TOKEN_PATH": str(token),
        "PUNCHLIST_STORE_PATH": str(store),
        "PUNCHLIST_TASKS_API_URL": f"{base}/tasks/v1",
    }
    result = subprocess.run(
        [sys.executable, "-c", f"from punchlist.cli import main; main({['pull', *arguments]!r})"],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return _Run(server, store, before, result)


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


@pytest.mark.edge
class TestTheRealCommandOverAChangeWithNothingNewAtGoogle:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for server in _serving():
            yield _pull(server, tmp_path, [])

    def test_it_prints_the_one_line(self, ran: _Run) -> None:
        assert ran.result.stdout == _LINE

    def test_the_exit_status_is_zero(self, ran: _Run) -> None:
        assert ran.result.returncode == 0

    def test_the_server_saw_the_two_reads(self, ran: _Run) -> None:
        assert ran.server.paths == ["/tasks/v1/users/@me/lists", "/tasks/v1/lists/l1/tasks"]

    def test_the_file_is_as_it_was(self, ran: _Run) -> None:
        assert ran.store_path.read_text(encoding="utf-8") == ran.before


@pytest.mark.edge
class TestTheRealCommandAskedToGoOn:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for server in _serving():
            yield _pull(server, tmp_path, ["--force"])

    def test_the_exit_status_is_zero(self, ran: _Run) -> None:
        assert ran.result.returncode == 0

    def test_the_file_is_replaced(self, ran: _Run) -> None:
        assert ran.store_path.read_text(encoding="utf-8") != ran.before
