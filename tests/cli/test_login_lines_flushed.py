"""The login gives its consent link while it waits, also with stdout a pipe.

The real command runs in a subprocess from a folder of tmp_path, with a client file invented
under the config folder of that folder, its auth_uri and token_uri on 127.0.0.1, and no token;
no request reaches Google and no browser opens. The subprocess is ended in a finally.
"""

import json
import os
import queue
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import IO

import pytest

pytestmark = pytest.mark.edge

_LOGIN_LINE = "Open this URL in a browser to log in:"
_AUTH_URI = "http://127.0.0.1:9/auth"
_TOKEN_URI = "http://127.0.0.1:9/token"
# Seconds from the start of the interpreter within which both lines must have arrived.
_LINES_DEADLINE = 30.0
# Seconds the login waits for the consent, far longer than the test allows.
_WAIT_SECONDS = "120"


@dataclass
class _Outcome:
    """The first two lines of stdout, and whether the login still waited once both arrived."""

    first: str
    second: str
    waiting: bool


def _environment(folder: Path) -> dict[str, str]:
    """The environment of the command, built from scratch: no variable of the developer."""
    return {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "XDG_CONFIG_HOME": str(folder / "config"),
        "XDG_STATE_HOME": str(folder / "state"),
        "PUNCHLIST_LOGIN_WAIT_SECONDS": _WAIT_SECONDS,
    }


def _client_text() -> str:
    """An invented Desktop app client whose endpoints are on 127.0.0.1."""
    installed = {
        "client_id": "id-1",
        "client_secret": "secret-1",
        "auth_uri": _AUTH_URI,
        "token_uri": _TOKEN_URI,
    }
    return json.dumps({"installed": installed})


def _put_lines(stream: IO[str], lines: queue.Queue[str]) -> None:
    """Put each line of the stream on the queue without its newline, until the stream ends."""
    for line in iter(stream.readline, ""):
        lines.put(line.rstrip("\n"))


def _collect(lines: queue.Queue[str], process: subprocess.Popen[str], started: float) -> _Outcome:
    """Take the first two lines before the deadline; whether the login still runs then."""
    read: list[str] = []
    while len(read) < 2:
        remaining = started + _LINES_DEADLINE - time.monotonic()
        try:
            read.append(lines.get(timeout=max(remaining, 0.0)))
        except queue.Empty:
            break
    first, second = ([*read, "", ""])[:2]
    waiting = len(read) == 2 and process.poll() is None
    return _Outcome(first, second, waiting)


@pytest.fixture(scope="module")
def outcome(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Outcome]:
    """Run the login once; the process is ended in the finally, by its own handle."""
    folder = tmp_path_factory.mktemp("login")
    client = folder / "config" / "punchlist" / "client.json"
    client.parent.mkdir(parents=True)
    client.write_text(_client_text(), encoding="utf-8")
    command = [sys.executable, "-c", "from punchlist.cli import main; main(['login'])"]
    with (folder / "stderr.txt").open("w", encoding="utf-8") as errors:
        started = time.monotonic()
        with subprocess.Popen(
            command,
            cwd=folder,
            env=_environment(folder),
            stdout=subprocess.PIPE,
            stderr=errors,
            text=True,
        ) as process:
            lines: queue.Queue[str] = queue.Queue()
            reader = threading.Thread(target=_put_lines, args=(process.stdout, lines), daemon=True)
            try:
                reader.start()
                yield _collect(lines, process, started)
            finally:
                process.kill()
                reader.join(timeout=5)


class TestTheLoginLinesOnAPipe:
    def test_the_first_line_is_the_login_line(self, outcome: _Outcome) -> None:
        assert outcome.first == _LOGIN_LINE

    def test_the_second_line_starts_with_the_consent_link(self, outcome: _Outcome) -> None:
        assert outcome.second.startswith(_AUTH_URI)

    def test_the_login_still_waits_when_both_lines_arrived(self, outcome: _Outcome) -> None:
        assert outcome.waiting
