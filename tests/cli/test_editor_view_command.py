"""The real punch command gives the view the editor the variable EDITOR names, run by i on notes.

The command runs in a subprocess with HOME, the working folder and every path inside tmp_path;
it has no address to reach and opens no browser. Textual reads its keys from the piped stdin.
The variable EDITOR names a shell script of this test, never an editor of the machine: the script
writes a marker file and saves a text into the file it is given. The keys l, l, j and i open the
notes of the one task, and the store file then holds the text the script saved.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from punchlist.store import Store, StoredList, load_store, store_to_text, write_store_text
from punchlist.task import Task, TaskStatus
from punchlist.task_list import TaskList
from punchlist.text_file import read_text_file

pytestmark = pytest.mark.edge

_SAVED = "Notes the script saved"


def _store_path(folder: Path) -> Path:
    """The store file of the run."""
    return folder / "state" / "store.json"


def _marker(folder: Path) -> Path:
    """The file the script writes when it runs."""
    return folder / "editor" / "ran"


def _editor(folder: Path) -> Path:
    """A shell script of this test: it writes the marker and saves _SAVED into the given file."""
    script = folder / "editor" / "save.sh"
    script.parent.mkdir(parents=True)
    script.write_text(
        f"#!/bin/sh\nprintf '%s\\n' '{_SAVED}' > \"$1\"\n: > '{_marker(folder)}'\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return script


def _punch(folder: Path, keys: str, editor: Path) -> subprocess.CompletedProcess[str]:
    """Run punch with no argument over the store of the folder, EDITOR set to the script, and
    press the keys."""
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(_store_path(folder)),
        "EDITOR": str(editor),
    }
    return subprocess.run(
        [sys.executable, "-c", "from punchlist.cli import main; main([])"],
        cwd=folder,
        env=env,
        input=keys,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _held(folder: Path) -> None:
    """Write a store of one task list holding one invented task with no notes."""
    task = Task("a", "Alpha", "", TaskStatus.NEEDS_ACTION, None, None, "", None, "1", False, ())
    store = Store((StoredList(TaskList("l1", "Trips", ""), (task,)),))
    write_store_text(_store_path(folder), store_to_text(store))


class TestWithEditorInTheVariable:
    @pytest.fixture
    def ran(self, tmp_path: Path) -> Path:
        _held(tmp_path)
        _punch(tmp_path, "lljiqq", _editor(tmp_path))
        return tmp_path

    def test_the_script_named_by_the_variable_is_run(self, ran: Path) -> None:
        assert _marker(ran).exists()

    def test_the_notes_the_script_saved_are_the_notes_of_the_task(self, ran: Path) -> None:
        store = load_store(_store_path(ran), read_text=read_text_file)
        assert store.lists[0].tasks[0].notes == _SAVED
