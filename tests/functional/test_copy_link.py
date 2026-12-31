"""The criterion of S-0065: g then y asks the terminal to copy the link of the selected task.

The real command runs in a subprocess over an invented store, its keys sent through a pipe, never
on a terminal. No clipboard is written: what the terminal is asked to copy is the escape sequence
OSC 52, read from the pipe the view draws to. Where what matters is all that was asked or started,
the keys and q are sent at once and everything drawn is read, and an audit hook of this test writes
down each program the process would start and starts none. Where what matters is the row under the
columns, q is sent once the row is drawn. The task list holds a task whose notes hold a long web
address, a task with two links, a task with no link and a task Google gave an address that is no
web address.
"""

import base64
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
from piped_view import run_view

from punchlist.store import Store, StoredList, store_to_text, write_store_text
from punchlist.task import Link, Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_NOT_YET = pytest.mark.xfail(strict=True, reason="S-0065 not wired")

_LONG = "https://example.invalid/" + "long/" * 60 + "end?q=1&r=%20#part"
_FIRST = "https://example.invalid/first"
_SECOND = "https://example.invalid/second"
_REFUSED = "file:///invented/file"
# The start of the line the row shows for the long address, which is cut at the end of the row.
_ASKED_LONG = "Asked the terminal to copy https://example.invalid/long/"
_ASKED_TEXT = re.compile(r"\x1b\]52;c;([A-Za-z0-9+/=]*)\a")
_PUNCH = """
import sys
def refuse(event, arguments):
    if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.spawn", "os.exec"):
        with open(sys.argv[1], "a", encoding="utf-8") as asked:
            asked.write(event + "\\n")
        raise OSError("the test starts no program")
sys.addaudithook(refuse)
from punchlist.cli import main
main([])
"""


def _task(id: str, title: str, position: str, notes: str = "", link: str = "") -> Task:
    """An invented open task, with the link Google gave it when one is named."""
    links = (Link("email", "", link),) if link else ()
    return Task(
        id, title, notes, TaskStatus.NEEDS_ACTION, None, None, "", None, position, False, links
    )


_TASKS = (
    _task("a", "Alpha", "1", notes=f"Read {_LONG} first."),
    _task("b", "Bravo", "2", notes=f"{_FIRST} then {_SECOND}"),
    _task("c", "Charlie", "3"),
    _task("d", "Delta", "4", link=_REFUSED),
)


@dataclass(frozen=True)
class _Seen:
    """What a run left: the texts the terminal was asked to copy, the programs it would have
    started and the store file before and after."""

    asked: tuple[str, ...]
    started: str
    before: str
    after: str


def _stored(folder: Path) -> Path:
    path = folder / "state" / "store.json"
    store = Store((StoredList(TaskList("l1", "Errands", ""), _TASKS),))
    write_store_text(path, store_to_text(store))
    return path


def _run(folder: Path, keys: str) -> _Seen:
    """Run `punch` over the store, send the keys and q, and return what was asked and started."""
    store = _stored(folder)
    before = store.read_text(encoding="utf-8")
    started = folder / "started"
    drawn = subprocess.run(
        [sys.executable, "-c", _PUNCH, str(started)],
        cwd=folder,
        env={
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(folder),
            "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
            "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
            "PUNCHLIST_STORE_PATH": str(store),
        },
        input=f"{keys}q".encode(),
        capture_output=True,
        timeout=60,
        check=True,
    ).stderr.decode("utf-8", errors="replace")
    return _Seen(
        tuple(base64.b64decode(text).decode() for text in _ASKED_TEXT.findall(drawn)),
        started.read_text(encoding="utf-8") if started.exists() else "",
        before,
        store.read_text(encoding="utf-8"),
    )


def _row_is_drawn(folder: Path, keys: str, line: str) -> tuple[list[bool], int]:
    """Run `punch` over the store, send the keys, wait for the line, then send q."""
    _stored(folder)
    return run_view(folder, [("Alpha", keys), (line, "q")])


@_NOT_YET
@pytest.mark.parametrize("keys", ["lgy", "llgy"], ids=["on the tasks", "on the detail"])
def test_the_terminal_is_asked_to_copy_all_of_a_long_address(tmp_path: Path, keys: str) -> None:
    assert _run(tmp_path, keys).asked == (_LONG,)


@_NOT_YET
@pytest.mark.parametrize(
    ("keys", "address"),
    [("ljgy", _FIRST), ("lj2gy", _SECOND)],
    ids=["no number", "a number"],
)
def test_of_several_links_the_one_of_the_number_is_asked_for(
    tmp_path: Path, keys: str, address: str
) -> None:
    assert _run(tmp_path, keys).asked == (address,)


@_NOT_YET
@pytest.mark.parametrize(
    ("keys", "line"),
    [
        ("lgy", _ASKED_LONG),
        ("ljjgy", "The task has no link."),
        ("lj3gy", "The task has 2 links, no link 3."),
        ("ljjjgy", f"Not copied, not http or https: {_REFUSED}"),
    ],
    ids=["asked", "no link", "past the links", "no web address"],
)
def test_the_row_says_what_was_done(tmp_path: Path, keys: str, line: str) -> None:
    assert _row_is_drawn(tmp_path, keys, line) == ([True, True], 0)


@pytest.mark.parametrize(
    "keys", ["ljjgy", "lj3gy", "ljjjgy"], ids=["no link", "past the links", "no web address"]
)
def test_nothing_is_asked_of_the_terminal(tmp_path: Path, keys: str) -> None:
    assert _run(tmp_path, keys).asked == ()


def test_the_store_is_left_as_it_was(tmp_path: Path) -> None:
    seen = _run(tmp_path, "lgy")
    assert seen.after == seen.before


def test_no_program_is_started(tmp_path: Path) -> None:
    assert _run(tmp_path, "lgy").started == ""
