"""The real gtasks pull command against a local server on 127.0.0.1 with invented data.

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

from punchlist.store import load_store
from punchlist.text_file import read_text_file
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.edge

_ANSWERS: dict[str, dict[str, object]] = {
    "/tasks/v1/users/@me/lists": {"items": [{"id": "l1", "title": "Home"}]},
    "/tasks/v1/lists/l1/tasks": {"items": [{"id": "t1", "title": "one"}, {"id": "t2"}]},
}


@dataclass
class _Server:
    """A loopback server that answers the invented pages, or 500, and records each bearer."""

    failing: bool
    bearers: list[str] = field(default_factory=list)
    port: int = 0


def _handler(server: _Server) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            server.bearers.append(self.headers.get("Authorization", ""))
            answer = _ANSWERS.get(self.path.split("?")[0])
            if server.failing or answer is None:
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


def _serving(failing: bool) -> Iterator[_Server]:
    server = _Server(failing)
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
    store_path: Path
    result: subprocess.CompletedProcess[str]


def _pull(server: _Server, folder: Path) -> _Run:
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
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(client),
        "PUNCHLIST_TOKEN_PATH": str(token),
        "PUNCHLIST_STORE_PATH": str(store),
        "PUNCHLIST_TASKS_API_URL": f"{base}/tasks/v1",
    }
    result = subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main(['pull'])"],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return _Run(server, store, result)


class TestTheRealCommand:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for server in _serving(failing=False):
            yield _pull(server, tmp_path)

    def test_the_exit_status_is_zero(self, ran: _Run) -> None:
        assert ran.result.returncode == 0

    def test_the_counts_line_is_on_stdout(self, ran: _Run) -> None:
        assert ran.result.stdout == "Stored 1 task lists and 2 tasks.\n"

    def test_the_store_holds_the_tasks_of_the_server(self, ran: _Run) -> None:
        store = load_store(ran.store_path, read_text=read_text_file)
        assert [t.id for t in store.lists[0].tasks] == ["t1", "t2"]

    def test_the_server_received_the_bearer(self, ran: _Run) -> None:
        assert set(ran.server.bearers) == {"Bearer access-1"}


class TestTheRealCommandWhenTheServerAnswers500:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Iterator[_Run]:
        for server in _serving(failing=True):
            yield _pull(server, tmp_path)

    def test_the_exit_status_is_one(self, ran: _Run) -> None:
        assert ran.result.returncode == 1

    def test_no_store_file_exists(self, ran: _Run) -> None:
        assert not ran.store_path.exists()
