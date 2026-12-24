"""The real punch command moves a task list with J and K and keeps the order in its store file.

The command runs in a subprocess with HOME, the working folder and every path inside tmp_path;
it has no address to reach and opens no browser. Textual reads its keys from the piped stdin.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from punchlist.store import Store, StoredList, load_store, store_to_text, write_store_text
from punchlist.task_list import TaskList
from punchlist.text_file import read_text_file

pytestmark = pytest.mark.edge


def _store_path(folder: Path) -> Path:
    """The store file of the run."""
    return folder / "state" / "store.json"


def _punch(folder: Path, keys: str) -> subprocess.CompletedProcess[str]:
    """Run punch with no argument over the store of the folder and press the keys."""
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(folder),
        "PUNCHLIST_CLIENT_PATH": str(folder / "config" / "client.json"),
        "PUNCHLIST_TOKEN_PATH": str(folder / "state" / "token.json"),
        "PUNCHLIST_STORE_PATH": str(_store_path(folder)),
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
    """Write a store of three task lists, Trips, Errands and Nothing, with no task."""
    store = Store(
        tuple(StoredList(TaskList(i, i, ""), ()) for i in ("Trips", "Errands", "Nothing"))
    )
    write_store_text(_store_path(folder), store_to_text(store))


def _titles(folder: Path) -> list[str]:
    """The titles of the task lists the store file holds, in its order."""
    store = load_store(_store_path(folder), read_text=read_text_file)
    return [stored.task_list.title for stored in store.lists]


class TestJThenQ:
    def test_the_store_file_holds_the_task_list_one_place_down(self, tmp_path: Path) -> None:
        _held(tmp_path)
        _punch(tmp_path, "Jq")
        assert _titles(tmp_path) == ["Errands", "Trips", "Nothing"]

    def test_the_exit_status_is_0(self, tmp_path: Path) -> None:
        _held(tmp_path)
        assert _punch(tmp_path, "Jq").returncode == 0


class TestJThenKThenQ:
    def test_the_store_file_holds_the_first_order_again(self, tmp_path: Path) -> None:
        _held(tmp_path)
        _punch(tmp_path, "JKq")
        assert _titles(tmp_path) == ["Trips", "Errands", "Nothing"]


class TestAnotherRunAfterJ:
    def test_the_view_draws_the_moved_order(self, tmp_path: Path) -> None:
        _held(tmp_path)
        _punch(tmp_path, "Jq")
        assert "> Errands" in _punch(tmp_path, "q").stderr


class TestKOnTheFirstTaskList:
    def test_the_store_file_is_kept_as_it_was(self, tmp_path: Path) -> None:
        _held(tmp_path)
        before = _store_path(tmp_path).stat().st_mtime_ns
        _punch(tmp_path, "Kq")
        assert _store_path(tmp_path).stat().st_mtime_ns == before
