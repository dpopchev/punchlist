"""The criterion of B-0027: a failed pull tells its cause with an HTTP status only where Google sent
one. The real command runs in a folder of its own against a server on the loopback that answers as
given, or against an address nothing listens on; the token and the client file are invented, and
the token is not expired, so no renewal is sent.
"""

import json
import os
import socket
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest

pytestmark = pytest.mark.functional

_INTRO = "The task lists and tasks could not be read: "
_OUTRO = ". The store is as it was.\n"
_NOT_JSON = "the answer is not JSON"
_NOT_OBJECT = "the answer is not a JSON object"


class _Answer(BaseHTTPRequestHandler):
    status = 200
    body = b""

    def _answer(self) -> None:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length:
            self.rfile.read(length)
        self.send_response(self.status)
        self.send_header("Content-Length", str(len(self.body)))
        self.end_headers()
        self.wfile.write(self.body)

    def do_GET(self) -> None:
        self._answer()

    def do_POST(self) -> None:
        self._answer()

    def log_message(self, format: str, *args: object) -> None:
        pass


@contextmanager
def _server(status: int, body: bytes) -> Iterator[str]:
    """A server on the loopback answering the status and the body given, its API address."""
    handler = type("Handler", (_Answer,), {"status": status, "body": body})
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/tasks/v1"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


def _nothing_listens() -> str:
    """The API address of a port that was free a moment ago and has no listener now."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    return f"http://127.0.0.1:{port}/tasks/v1"


def _pull(folder: Path, api_url: str) -> subprocess.CompletedProcess[str]:
    """Run the real pull in the folder with the invented files and the address given."""
    token = folder / "token.json"
    client = folder / "client.json"
    token.write_text(
        json.dumps(
            {
                "access_token": "tok-invented",
                "refresh_token": "ref-invented",
                "expires_at": 4102444800.0,
            }
        ),
        encoding="utf-8",
    )
    client.write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": "id-invented",
                    "client_secret": "secret-invented",
                    "auth_uri": "http://127.0.0.1:9/auth",
                    "token_uri": "http://127.0.0.1:9/token",
                }
            }
        ),
        encoding="utf-8",
    )
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "XDG_CONFIG_HOME": str(folder / "xdg"),
        "XDG_STATE_HOME": str(folder / "xdgstate"),
        "XDG_DATA_HOME": str(folder / "xdgdata"),
        "PUNCHLIST_CLIENT_PATH": str(client),
        "PUNCHLIST_TOKEN_PATH": str(token),
        "PUNCHLIST_STORE_PATH": str(folder / "store.json"),
        "PUNCHLIST_TASKS_API_URL": api_url,
    }
    return subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main(['pull'])"],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


@pytest.fixture
def unreachable(tmp_path: Path) -> subprocess.CompletedProcess[str]:
    return _pull(tmp_path, _nothing_listens())


@pytest.fixture
def text_answer(tmp_path: Path) -> Iterator[subprocess.CompletedProcess[str]]:
    with _server(200, b"<html>") as api_url:
        yield _pull(tmp_path, api_url)


@pytest.fixture
def list_answer(tmp_path: Path) -> Iterator[subprocess.CompletedProcess[str]]:
    with _server(200, b"[]") as api_url:
        yield _pull(tmp_path, api_url)


@pytest.fixture
def server_error(tmp_path: Path) -> Iterator[subprocess.CompletedProcess[str]]:
    with _server(500, b"boom") as api_url:
        yield _pull(tmp_path, api_url)


@pytest.mark.xfail(strict=True, reason="B-0027: the cause of this failure has HTTP 0")
def test_unreachable_cause_holds_no_http_status(
    unreachable: subprocess.CompletedProcess[str],
) -> None:
    assert "HTTP 0" not in unreachable.stdout


@pytest.mark.xfail(strict=True, reason="B-0027: the cause of this failure has HTTP 0")
def test_unreachable_cause_is_the_reason_of_the_system(
    unreachable: subprocess.CompletedProcess[str],
) -> None:
    assert unreachable.stdout.startswith(_INTRO + "[Errno ")


def test_unreachable_pull_exits_with_status_one(
    unreachable: subprocess.CompletedProcess[str],
) -> None:
    assert unreachable.returncode == 1


@pytest.mark.xfail(strict=True, reason="B-0027: the cause of this failure has HTTP 200")
def test_text_answer_cause_holds_no_http_status(
    text_answer: subprocess.CompletedProcess[str],
) -> None:
    assert "HTTP 200" not in text_answer.stdout


@pytest.mark.xfail(strict=True, reason="B-0027: the cause of this failure has HTTP 200")
def test_text_answer_cause_is_the_words_of_the_answer(
    text_answer: subprocess.CompletedProcess[str],
) -> None:
    assert text_answer.stdout == _INTRO + _NOT_JSON + _OUTRO


def test_text_answer_pull_exits_with_status_one(
    text_answer: subprocess.CompletedProcess[str],
) -> None:
    assert text_answer.returncode == 1


@pytest.mark.xfail(strict=True, reason="B-0027: the cause of this failure has HTTP 0")
def test_list_answer_cause_holds_no_http_status(
    list_answer: subprocess.CompletedProcess[str],
) -> None:
    assert "HTTP 0" not in list_answer.stdout


@pytest.mark.xfail(strict=True, reason="B-0027: the cause of this failure has HTTP 0")
def test_list_answer_cause_is_the_words_of_the_answer(
    list_answer: subprocess.CompletedProcess[str],
) -> None:
    assert list_answer.stdout == _INTRO + _NOT_OBJECT + _OUTRO


def test_list_answer_pull_exits_with_status_one(
    list_answer: subprocess.CompletedProcess[str],
) -> None:
    assert list_answer.returncode == 1


def test_server_error_cause_keeps_its_http_status(
    server_error: subprocess.CompletedProcess[str],
) -> None:
    assert server_error.stdout == _INTRO + "HTTP 500: boom" + _OUTRO
