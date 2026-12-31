"""The real punch command gives the view the browser of the system: gx starts the program that
takes the address. No browser is opened.

The command runs in a subprocess with HOME, the working folder and every path inside tmp_path, with
no display, and with no variable that names a browser unless the test sets one to a program that
does not exist. Before the command starts, that process is given an audit hook of this test: at
each program it would start, or address it would open, the hook writes the arguments to a file and
raises OSError, so nothing is started. The view takes it as a program that cannot be started.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from punchlist.store import Store, StoredList, store_to_text, write_store_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList

pytestmark = pytest.mark.edge

_ADDRESS = "https://example.invalid/wired"
_PUNCH = """
import json, sys
def refuse(event, arguments):
    if event in ("subprocess.Popen", "webbrowser.open"):
        program = list(arguments[1]) if event == "subprocess.Popen" else list(arguments)
        with open(sys.argv[1], "a", encoding="utf-8") as asked:
            asked.write(json.dumps(program) + "\\n")
        raise OSError("the test starts no program")
sys.addaudithook(refuse)
from punchlist.cli import main
main([])
"""


def _asked(folder: Path, variables: dict[str, str] | None = None) -> list[list[str]]:
    """Run punch over a store of one task whose notes hold the address, press l, g, x and q, and
    give the arguments of each program it asked to start."""
    task = Task(
        "a", "Alpha", _ADDRESS, TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ()
    )
    store = Store((StoredList(TaskList("l1", "Trips", ""), (task,)),))
    write_store_text(folder / "state" / "store.json", store_to_text(store))
    asked = folder / "asked"
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(folder / "state" / "store.json"),
        **(variables or {}),
    }
    subprocess.run(
        [sys.executable, "-c", _PUNCH, str(asked)],
        cwd=folder,
        env=env,
        input="lgxq",
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    lines = asked.read_text(encoding="utf-8").splitlines() if asked.exists() else []
    return [json.loads(line) for line in lines]


def test_gx_in_the_command_starts_the_program_of_the_variable_with_the_address(
    tmp_path: Path,
) -> None:
    asked = _asked(tmp_path, {"BROWSER": "/invented/browser"})
    assert asked[0] == ["/invented/browser", _ADDRESS]


def test_gx_in_the_command_leaves_to_the_standard_module_what_no_program_takes(
    tmp_path: Path,
) -> None:
    assert [program[1:] for program in _asked(tmp_path)] == [
        ["-P", "-m", "punchlist.browser", "--standard", _ADDRESS]
    ]
