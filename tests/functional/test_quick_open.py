"""gx hands the address to the browser program and the view goes on at once.

No browser is opened. The variable BROWSER names a script of the test that records the address it
is given, a stand-in of xdg-open stands first on the search path, and no display is set. The script
does not end until the test lets it, so what is seen while it runs was not waited for; it gives up
by itself after ten seconds. No test measures a time.
"""

import json
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from piped_view import run_view

from punchlist.store import Store, StoredList, store_to_text, write_store_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.functional

_ADDRESS = "https://example.invalid/q"
_SCRIPT = """#!/bin/sh
printf '%s\\n' "$1" >> '{folder}/given'
turns=0
while [ ! -e '{folder}/release' ] && [ "$turns" -lt 200 ]; do
    sleep 0.05
    turns=$((turns + 1))
done
: > '{folder}/ended'
"""
_PUNCH = """
import json, sys
def refuse(event, arguments):
    if event == "subprocess.Popen":
        with open(sys.argv[1], "a", encoding="utf-8") as asked:
            asked.write(json.dumps(list(arguments[1])) + "\\n")
        raise OSError("the test starts no program")
sys.addaudithook(refuse)
from punchlist.cli import main
main([])
"""


@dataclass
class _Machine:
    """A folder with a store of one task whose notes hold the address, and the browser script."""

    folder: Path

    @property
    def browser(self) -> Path:
        return self.folder / "bin" / "browser"

    @property
    def environment(self) -> dict[str, str]:
        return {
            "PATH": f"{self.folder / 'bin'}:/usr/bin:/bin",
            "BROWSER": str(self.browser),
            "HOME": str(self.folder),
            "PUNCHLIST_CLIENT_PATH": str(self.folder / "config" / "client.json"),
            "PUNCHLIST_TOKEN_PATH": str(self.folder / "state" / "token.json"),
            "PUNCHLIST_STORE_PATH": str(self.folder / "state" / "store.json"),
        }

    def given(self) -> list[str]:
        """The addresses the script was given, waited for until there is one."""
        file = self.folder / "given"
        for _ in range(400):
            if file.exists() and file.read_text(encoding="utf-8").endswith("\n"):
                return file.read_text(encoding="utf-8").splitlines()
            time.sleep(0.05)
        return []

    def script_ended(self) -> bool:
        return (self.folder / "ended").exists()


@pytest.fixture
def machine(tmp_path: Path) -> Iterator[_Machine]:
    task = Task(
        "a", "Alpha", _ADDRESS, TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ()
    )
    store = Store((StoredList(TaskList("l1", "Trips", ""), (task,)),))
    write_store_text(tmp_path / "state" / "store.json", store_to_text(store))
    (tmp_path / "bin").mkdir()
    for name in ("browser", "xdg-open"):
        script = tmp_path / "bin" / name
        script.write_text(_SCRIPT.format(folder=tmp_path), encoding="utf-8")
        script.chmod(0o755)
    yield _Machine(tmp_path)
    (tmp_path / "release").touch()


def _gx(machine: _Machine) -> tuple[list[bool], int]:
    """Press l and gx, wait for the line that names the address, then press q."""
    steps = [("Alpha", "lgx"), (f"Opened {_ADDRESS}", "q")]
    return run_view(machine.folder, steps, machine.environment)


@pytest.mark.xfail(strict=True, reason="the view waits for the browser program to end")
def test_the_row_says_opened_and_q_ends_punch_while_the_browser_program_runs(
    machine: _Machine,
) -> None:
    seen, status = _gx(machine)
    assert (seen, status, machine.script_ended()) == ([True, True], 0, False)


def test_gx_gives_the_browser_program_the_address_once(machine: _Machine) -> None:
    _gx(machine)
    assert machine.given() == [_ADDRESS]


@pytest.mark.xfail(strict=True, reason="a process that searches for browsers is started first")
def test_gx_starts_the_program_the_variable_names_itself(machine: _Machine) -> None:
    asked = machine.folder / "asked"
    subprocess.run(
        [sys.executable, "-c", _PUNCH, str(asked)],
        cwd=machine.folder,
        env=machine.environment,
        input="lgxq",
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    lines = asked.read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0]) == [str(machine.browser), _ADDRESS]


def _handed_over(machine: _Machine) -> int:
    """Run the program of the module over the address: its exit status."""
    return subprocess.run(
        [sys.executable, "-P", "-m", "punchlist.browser", _ADDRESS],
        cwd=machine.folder,
        env=machine.environment,
        capture_output=True,
        timeout=60,
        check=False,
    ).returncode


def test_the_program_of_the_module_ends_with_0(machine: _Machine) -> None:
    assert _handed_over(machine) == 0


@pytest.mark.xfail(strict=True, reason="the program of the module waits for the browser program")
def test_the_program_of_the_module_ends_while_the_browser_program_runs(
    machine: _Machine,
) -> None:
    _handed_over(machine)
    assert not machine.script_ended()
