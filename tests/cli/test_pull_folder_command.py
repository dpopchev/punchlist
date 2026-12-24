"""The real punch pull command finding its files under the config, state and data folders.

The command runs in a subprocess with HOME, XDG_CONFIG_HOME, XDG_STATE_HOME, XDG_DATA_HOME and
the working folder all inside tmp_path, and no variable for a path; invented data throughout. The
only address it can reach is the loopback one of the test: no test reaches Google or opens a
browser.
"""

import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from punchlist.store import load_store
from punchlist.text_file import read_text_file
from punchlist.token import Token, token_to_text

pytestmark = pytest.mark.edge

_ANSWERS: dict[str, dict[str, object]] = {
    "/tasks/v1/users/@me/lists": {"items": [{"id": "l1", "title": "Home"}]},
    "/tasks/v1/lists/l1/tasks": {"items": [{"id": "t1", "title": "one"}]},
}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        answer = _ANSWERS.get(self.path.split("?")[0])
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


@dataclass
class _Run:
    data: Path
    state: Path
    home: Path
    result: subprocess.CompletedProcess[str]


@pytest.fixture
def ran(tmp_path: Path) -> Iterator[_Run]:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    config, state, home = tmp_path / "config", tmp_path / "state", tmp_path / "home"
    data = tmp_path / "data"
    (config / "punchlist").mkdir(parents=True)
    (state / "punchlist").mkdir(parents=True)
    installed = {
        "client_id": "id-1",
        "client_secret": "secret-1",
        "auth_uri": f"{base}/auth",
        "token_uri": f"{base}/token",
    }
    (config / "punchlist" / "client.json").write_text(json.dumps({"installed": installed}))
    (state / "punchlist" / "token.json").write_text(
        token_to_text(Token("access-1", "refresh-1", time.time() + 3600))
    )
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(config),
        "XDG_STATE_HOME": str(state),
        "XDG_DATA_HOME": str(data),
        "PUNCHLIST_TASKS_API_URL": f"{base}/tasks/v1",
    }
    try:
        result = subprocess.run(
            [sys.executable, "-c", "from punchlist.cli import main; main(['pull'])"],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        yield _Run(data, state, home, result)
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


def test_the_exit_status_is_zero(ran: _Run) -> None:
    assert ran.result.returncode == 0


def test_the_store_under_the_data_folder_holds_the_tasks_of_the_server(ran: _Run) -> None:
    store = load_store(ran.data / "punchlist" / "store.json", read_text=read_text_file)
    assert [t.id for t in store.lists[0].tasks] == ["t1"]


def test_nothing_is_written_under_the_home_folder(ran: _Run) -> None:
    assert not (ran.home / ".local").exists()
